# NIST-developed software is provided by NIST as a public service. You may use,
# copy, and distribute copies of the software in any medium, provided that you
# keep intact this entire notice. You may improve, modify, and create derivative
# works of the software or any portion of the software, and you may copy and
# distribute such modifications or works. Modified works should carry a notice
# stating that you changed the software and should note the date and nature of
# any such change. Please explicitly acknowledge the National Institute of
# Standards and Technology as the source of the software.
#
# NIST-developed software is expressly provided "AS IS." NIST MAKES NO WARRANTY
# OF ANY KIND, EXPRESS, IMPLIED, IN FACT, OR ARISING BY OPERATION OF LAW,
# INCLUDING, WITHOUT LIMITATION, THE IMPLIED WARRANTY OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE, NON-INFRINGEMENT, AND DATA ACCURACY. NIST
# NEITHER REPRESENTS NOR WARRANTS THAT THE OPERATION OF THE SOFTWARE WILL BE
# UNINTERRUPTED OR ERROR-FREE, OR THAT ANY DEFECTS WILL BE CORRECTED. NIST DOES
# NOT WARRANT OR MAKE ANY REPRESENTATIONS REGARDING THE USE OF THE SOFTWARE OR
# THE RESULTS THEREOF, INCLUDING BUT NOT LIMITED TO THE CORRECTNESS, ACCURACY,
# RELIABILITY, OR USEFULNESS OF THE SOFTWARE.
#
# You are solely responsible for determining the appropriateness of using and
# distributing the software and you assume all risks associated with its use,
# including but not limited to the risks and costs of program errors, compliance
# with applicable laws, damage to or loss of data, programs or equipment, and
# the unavailability or interruption of operation. This software is not intended
# to be used in any situation where a failure could cause risk of injury or
# damage to property. The software developed by NIST employees is not subject to
# copyright protection within the United States.

import http.server
import errno
import os
import socketserver
import urllib.parse
import mmap
import time
import random

# Number of UEs. Send the last N samples without a step size (this is used for multi-UE scenarios to ensure that the round-robin sampling is not affected by the step size).
send_last_n_samples_no_step = 6

script_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(script_dir)
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(parent_dir)))

# Outlier thresholds - aggressive catch-all
# Any value above this in columns 3-10 is an outlier
MAX_SANE_VALUE = 1000000  # 1 million max for any KPI metric

def filter_outliers(line_bytes):
    """Filter outlier values in a CSV line, clamping them to 0."""
    try:
        cells = line_bytes.rstrip(b'\r\n').split(b',')
        modified = False
        # Check columns 3-11 (all KPI metrics, skip timestamp/offset/UE_ID)
        for col_idx in range(3, min(12, len(cells))):
            try:
                val_str = cells[col_idx].decode('utf-8').strip()
                if val_str:
                    val = float(val_str)
                    if val < 0 or val > MAX_SANE_VALUE:
                        cells[col_idx] = b'0'
                        modified = True
            except (ValueError, IndexError, UnicodeDecodeError):
                pass
        if modified:
            return b','.join(cells) + b'\n'
        return line_bytes
    except Exception:
        return line_bytes

class SingleFileHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):

    # Perform a binary search to find the offset in the mmap file where the timestamp is greater than or equal to the target timestamp.
    def find_offset(self, mmap_file: mmap.mmap, header_end_offset: int, target_timestamp: int):
        low, high = header_end_offset, mmap_file.size()
        result_offset = mmap_file.size()

        while low < high:
            mid = (low + high) // 2
            mmap_file.seek(mid)
            # Move to the start of the next line if not at header
            if mid != header_end_offset:
                mmap_file.readline()
            current_position = mmap_file.tell()
            line = mmap_file.readline()
            if not line:
                high = mid
                continue
            try:
                timestamp = int(line.split(b',', 1)[0])
            except ValueError:
                high = mid
                continue

            if timestamp < target_timestamp:
                low = mmap_file.tell()
            else:
                result_offset = current_position
                high = mid
        # After binary search, perform a forward scan (limited number of lines)
        mmap_file.seek(result_offset)
        scan_limit = 10  # Adjust as needed
        for _ in range(scan_limit):
            pos = mmap_file.tell()
            line = mmap_file.readline()
            if not line:
                break
            try:
                ts = int(line.split(b',', 1)[0])
                if ts >= target_timestamp:
                    return pos
            except ValueError:
                continue
        # If no timestamp equal to or greater than the target was found, return the start of data (just after header)
        return header_end_offset

    def _safe_write(self, data: bytes):
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError, OSError) as e:
            if isinstance(e, OSError) and getattr(e, "errno", None) not in (errno.EPIPE, errno.ECONNRESET):
                raise
            self.close_connection = True

    def _safe_path(self, requested: str):
        base = os.path.realpath(os.path.join(parent_dir, 'logs'))
        candidate = os.path.realpath(os.path.join(base, requested))
        if not candidate.startswith(base + os.sep):
            return None
        if os.path.islink(candidate):
            return None
        if not os.path.isfile(candidate):
            return None
        return candidate

    def do_GET(self):
        start_time = time.perf_counter()
        
        # Parse the URL path and query string
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path).lstrip('/')
        query = urllib.parse.parse_qs(parsed.query)

        # Handle drift detection endpoints
        if path == 'drift_events' or path == 'drift_events.csv':
            drift_events_path = os.path.join(script_dir, 'drift_detection/logs/drift_events.csv')
            if os.path.exists(drift_events_path):
                self.path = drift_events_path
                return super().do_GET()
            else:
                # Return empty CSV with headers if file doesn't exist yet
                self.send_response(200)
                self.send_header('Content-type', 'text/csv')
                self.end_headers()
                self._safe_write(b'Timestamp,Drift_Type,RMSE,Threshold,UE_ID,PRB_DL,Throughput_DL\n')
                return

        if path == 'ric_actions' or path == 'ric_actions.csv':
            ric_actions_path = os.path.join(script_dir, 'drift_detection/logs/ric_actions.csv')
            if os.path.exists(ric_actions_path):
                self.send_response(200)
                self.send_header('Content-type', 'text/csv')
                self.end_headers()
                
                # Read and sanitize CSV (remove Parameters column which contains JSON with commas)
                try:
                    import csv
                    import io
                    
                    output = io.StringIO()
                    writer = csv.writer(output)
                    
                    with open(ric_actions_path, 'r') as f:
                        reader = csv.reader(f)
                        try:
                            header = next(reader)
                            # Find indices of columns we want to keep
                            keep_cols = ['Timestamp', 'Drift_Type', 'Action', 'Status', 'DryRun']
                            indices = []
                            valid_header = []
                            
                            for col in keep_cols:
                                if col in header:
                                    indices.append(header.index(col))
                                    valid_header.append(col)
                            
                            if valid_header:
                                writer.writerow(valid_header)
                                for row in reader:
                                    if len(row) == len(header):
                                        sanitized_row = [row[i] for i in indices]
                                        writer.writerow(sanitized_row)
                        except StopIteration:
                            pass # Empty file
                    
                    self._safe_write(output.getvalue().encode())
                except Exception as e:
                    print(f"Error sanitizing CSV: {e}")
                    # Fallback to raw file serving
                    with open(ric_actions_path, 'rb') as f:
                        self._safe_write(f.read())
                return
            else:
                # Return empty CSV with headers if file doesn't exist yet
                self.send_response(200)
                self.send_header('Content-type', 'text/csv')
                self.end_headers()
                self._safe_write(b'Timestamp,Drift_Type,Action,Status,DryRun\n')
                return

        # Default to KPI_Metrics.csv if no file is specified
        if path == '' or path == 'kpi':
            path = 'KPI_Metrics.csv'

        if path.endswith('.csv'):
            csv_path = self._safe_path(path)
            if csv_path is None:
                return self.send_error(404, "Not found")

            def parse_int_param(param):
                value = query.get(param, [None])[0]
                try:
                    return int(value)
                except (TypeError, ValueError):
                    return None

            from_timestamp = parse_int_param('from')
            to_timestamp = parse_int_param('to')
            approx_num_samples_param = parse_int_param('approx_num_samples')
            filter_param = query.get('filter', [None])[0]
            filter_columns = filter_param.split(',') if filter_param else None

            if approx_num_samples_param and approx_num_samples_param < 1: approx_num_samples_param = None

            if approx_num_samples_param and not to_timestamp:
                self.send_error(400, "Bad Request: 'num_samples' requires 'to' parameter")
                return

            # REMOVED: fallback to super().do_GET() which bypassed outlier filtering
            # All CSV requests now go through our filtered path

            # Open and mmap the file for efficient access
            with open(csv_path, 'rb') as f:
                mmap_file = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
                header_end = mmap_file.find(b'\n') + 1
                start = header_end if from_timestamp is None else self.find_offset(mmap_file, header_end, from_timestamp)
                print(f"Start position for mmap: {start}")

                # If the start position is beyond the file size, return the header
                if start >= mmap_file.size():
                    header = mmap_file[:header_end]
                    self.send_response(200)
                    self.send_header('Content-Type', 'text/csv')
                    self.send_header('Content-Length', str(len(header)))
                    self.end_headers()
                    self._safe_write(header)
                    mmap_file.close()
                    return

                mmap_file.seek(start)

                # Always send the header row
                buffer = bytearray()
                prev_timestamp = None
                timestamp_period_estimation = None
                step_size_float = 1

                if filter_columns:
                    # Read the header and filter columns
                    header = mmap_file[:header_end]
                    header_line = header.decode().rstrip('\n').split(',')
                    column_indices = [header_line.index(col) for col in filter_columns if col in header_line]
                    filtered_header = [header_line[i] for i in column_indices]
                    filtered_bytes = (','.join(filtered_header) + '\n').encode()
                    buffer.extend(filtered_bytes)

                    mmap_file.seek(start)
                    line_count = 0
                    while True:
                        line = mmap_file.readline()
                        if not line:
                            break
                        timestamp = int(line.split(b',', 1)[0]) if line.split(b',', 1)[0].isdigit() else None

                        # Calculate the timestamp period using the first two timestamps
                        if timestamp_period_estimation is None and prev_timestamp is not None and timestamp is not None and to_timestamp is not None and approx_num_samples_param:
                            period = abs(timestamp - prev_timestamp)
                            if (period * int(approx_num_samples_param)) > 0:
                                timestamp_period_estimation = period
                                step_size_float = max(1, (to_timestamp - prev_timestamp) / (timestamp_period_estimation * int(approx_num_samples_param)))
                        if send_last_n_samples_no_step is not None:
                            # Send the last N samples at the end of the file regardless of the step size (multi-ue)
                            if timestamp_period_estimation is not None and to_timestamp is not None and timestamp is not None and abs(to_timestamp - timestamp) / timestamp_period_estimation < send_last_n_samples_no_step:
                                step_size_float = 1

                        if step_size_float == 1:
                            filtered_line_bytes = filter_outliers(line)
                            cells = filtered_line_bytes.rstrip(b'\r\n').split(b',')
                            filtered_line = b','.join(cells[i] for i in column_indices) + b'\n'
                            buffer.extend(filtered_line)
                        else:
                            # Probabilistically round the step size to avoid bias when step_size_float is not an integer
                            prob_step_lower = int(step_size_float)
                            prob_step_upper = prob_step_lower + 1
                            prob_step_prob_upper = step_size_float - prob_step_lower
                            prob_step_size = prob_step_upper if random.random() < prob_step_prob_upper else prob_step_lower
                            if line_count % prob_step_size == 0:
                                filtered_line_bytes = filter_outliers(line)
                                cells = filtered_line_bytes.rstrip(b'\r\n').split(b',')
                                filtered_line = b','.join(cells[i] for i in column_indices) + b'\n'
                                buffer.extend(filtered_line)
                        line_count += 1
                        prev_timestamp = timestamp

                        if to_timestamp is not None and timestamp is not None and timestamp > to_timestamp:
                            break
                else:
                    # If no filtering is applied, send the entire file content
                    header = mmap_file[:header_end]
                    buffer.extend(header)
                    # Read lines until the end of the file or until the to_timestamp is reached
                    line_count = 0
                    while True:
                        line = mmap_file.readline()
                        if not line:
                            break
                        timestamp = int(line.split(b',', 1)[0]) if line.split(b',', 1)[0].isdigit() else None

                        # Calculate the timestamp period using the first two timestamps
                        if timestamp_period_estimation is None and prev_timestamp is not None and timestamp is not None and to_timestamp is not None and approx_num_samples_param:
                            period = abs(timestamp - prev_timestamp)
                            if (period * int(approx_num_samples_param)) > 0:
                                timestamp_period_estimation = period
                                step_size_float = max(1, (to_timestamp - prev_timestamp) / (timestamp_period_estimation * int(approx_num_samples_param)))
                        if send_last_n_samples_no_step is not None:
                            # Send the last N samples at the end of the file regardless of the step size (multi-ue)
                            if timestamp_period_estimation is not None and to_timestamp is not None and timestamp is not None and abs(to_timestamp - timestamp) / timestamp_period_estimation < send_last_n_samples_no_step:
                                step_size_float = 1

                        if step_size_float == 1:
                            buffer.extend(filter_outliers(line))
                        else:
                            # Probabilistically round the step size to avoid bias when step_size_float is not an integer
                            prob_step_lower = int(step_size_float)
                            prob_step_upper = prob_step_lower + 1
                            prob_step_prob_upper = step_size_float - prob_step_lower
                            prob_step_size = prob_step_upper if random.random() < prob_step_prob_upper else prob_step_lower
                            if line_count % prob_step_size == 0:
                                buffer.extend(filter_outliers(line))
                        line_count += 1
                        prev_timestamp = timestamp

                        if to_timestamp is not None and timestamp is not None and timestamp > to_timestamp:
                            break
                
                mmap_file.close()

            data = bytes(buffer)
            # Set the response headers
            self.send_response(200)
            self.send_header('Content-Type', 'text/csv')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self._safe_write(data)
            
            elapsed = (time.perf_counter() - start_time) * 1000
            #print(f"{elapsed:.2f} ms")
            return

        # Get a list of the files in the logs directory
        elif path == 'files':
            logs_dir = os.path.realpath(os.path.join(parent_dir, 'logs'))
            try:
                entries = []
                for name in os.listdir(logs_dir):
                    full = os.path.join(logs_dir, name)
                    if os.path.islink(full):
                        continue
                    if not os.path.isfile(full):
                        continue
                    real = os.path.realpath(full)
                    if not real.startswith(logs_dir + os.sep):
                        continue
                    entries.append(name)
                entries.sort()
                files_list = '\n'.join(entries)

                data = files_list.encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'text/plain')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self._safe_write(data)
            except Exception as e:
                self.send_error(500, f'Error reading logs directory: {e}')
            elapsed = (time.perf_counter() - start_time) * 1000
            #print(f"{elapsed:.2f} ms")
            return

        # NIST.svg handling stays the same
        elif path == 'NIST.svg':
            self.path = os.path.join(base_dir, 'Images', 'NIST_Dark.svg')
        else:
            self.send_error(404, f'File not found: {self.path}')
            return

        if not os.path.isfile(self.path):
            self.send_error(404, f'File not found: {self.path}')
            raise Exception(f"File not found: {self.path}")

        #print(f"Serving file: {os.path.basename(self.path)}")
        result = super().do_GET()
        elapsed = (time.perf_counter() - start_time) * 1000
        #print(f"{elapsed:.2f} ms")
        return result

    # Override to serve files from the correct directory
    def translate_path(self, path):
        return os.path.abspath(self.path)
    
    # Override to add headers to prevent caching of the files
    def end_headers(self):
        # self.send_header('Cache-Control', 'no-store, must-revalidate')
        # self.send_header('Pragma', 'no-cache')
        # self.send_header('Expires', '0')

        self.send_header('Cache-Control', 'no-store, must-revalidate')
        self.send_header('Pragma', 'no-cache')
        self.send_header('Expires', '0')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        return super().end_headers()

PORT = 3030

class MyTCPServer(socketserver.TCPServer):
    allow_reuse_address = True

with MyTCPServer(('', PORT), SingleFileHTTPRequestHandler) as httpd:
    print('Serving the following routes:')
    print(f'    http://localhost:{PORT}/files')
    print(f'    http://localhost:{PORT}/KPI_Metrics.csv?from=<start_ms>&to=<end_ms>&approx_num_samples=<number_of_rows>&filter=<column1,column2,...>')
    print(f'    http://localhost:{PORT}/drift_events')
    print(f'    http://localhost:{PORT}/ric_actions')
    print(f'    http://localhost:{PORT}/KPI_Metrics.csv...')
    print(f'    http://localhost:{PORT}/NIST.svg...')
    httpd.serve_forever()