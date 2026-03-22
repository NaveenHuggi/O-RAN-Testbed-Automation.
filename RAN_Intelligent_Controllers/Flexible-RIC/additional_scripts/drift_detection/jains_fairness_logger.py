#!/usr/bin/env python3
"""
Jain's Fairness Index (JFI) Logger for O-RAN Testbed

Calculates and logs fairness metrics for UE resource allocation:
- Throughput fairness (DL/UL)
- PRB allocation fairness (DL/UL)

JFI = (Σx_i)² / (n × Σx_i²)
where x_i is the resource for UE i, n is number of UEs

JFI = 1.0: Perfect fairness
JFI = 1/n: Worst case (one UE monopolizes)

Author: O-RAN Drift Detection System
Date: 2025-12-26
"""

import pandas as pd
import numpy as np
import time
import logging
import sys
from pathlib import Path
from datetime import datetime
import signal

class JainsFairnessLogger:
    """Calculate and log Jain's Fairness Index for UE resource allocation"""
    
    def __init__(self, kpi_csv_path='../../logs/KPI_Metrics.csv', 
                 output_csv='logs/jains_fairness_index.csv',
                 polling_interval=10.0):  # Changed to 10 seconds
        """
        Initialize JFI logger
        
        Args:
            kpi_csv_path: Path to KPI metrics CSV
            output_csv: Path to output fairness log
            polling_interval: Seconds between calculations (default: 10s)
        """
        self.kpi_csv_path = kpi_csv_path
        self.output_csv = output_csv
        self.polling_interval = polling_interval
        self.last_processed_index = 0
        self.running = True
        
        # Setup logging
        self.setup_logging()
        
        # Initialize output CSV
        self.init_output_csv()
        
    def setup_logging(self):
        """Configure logging with no buffering"""
        # Force unbuffered output
        logging.basicConfig(
            level=logging.INFO,
            format='[%(levelname)s] %(asctime)s - %(message)s',
            handlers=[
                logging.StreamHandler(sys.stdout),
                logging.FileHandler('logs/jfi_logger.log')
            ],
            force=True  # Override any existing config
        )
        self.logger = logging.getLogger('JFI_Logger')
        
        # Force flush after every log
        for handler in self.logger.handlers:
            handler.flush()
            if hasattr(handler, 'stream'):
                handler.stream.reconfigure(line_buffering=True)
    
    def init_output_csv(self):
        """Initialize output CSV with simplified per-UE headers"""
        Path(self.output_csv).parent.mkdir(parents=True, exist_ok=True)
        
        if not Path(self.output_csv).exists():
            headers = [
                'Time (UNIX ms)',
                'Timestamp',
                'UE_ID',
                'Throughput_DL_kbps',
                'Throughput_UL_kbps',
                'PRB_DL',
                'PRB_UL',
                'Overall_JFI',
                'Fairness_Status'
            ]
            
            with open(self.output_csv, 'w') as f:
                f.write(','.join(headers) + '\n')
            
            self.logger.info(f"✓ Initialized JFI log: {self.output_csv}")
            sys.stdout.flush()  # Force immediate output
    
    def calculate_jfi(self, values):
        """
        Calculate Jain's Fairness Index
        
        Args:
            values: List/array of resource allocations per UE
        
        Returns:
            float: JFI value (0 to 1)
        """
        # Filter out zero/negative values (inactive UEs)
        values = np.array([v for v in values if v > 0])
        
        if len(values) == 0:
            return 0.0
        
        if len(values) == 1:
            return 1.0  # Single UE is always "fair"
        
        n = len(values)
        sum_x = np.sum(values)
        sum_x_squared = np.sum(values ** 2)
        
        if sum_x_squared == 0:
            return 0.0
        
        jfi = (sum_x ** 2) / (n * sum_x_squared)
        return float(jfi)
    
    def classify_fairness(self, jfi, num_ues):
        """
        Classify fairness level based on JFI value
        
        Args:
            jfi: Jain's Fairness Index
            num_ues: Number of active UEs
        
        Returns:
            str: Fairness classification
        """
        if num_ues <= 1:
            return 'N/A (Single UE)'
        
        if jfi >= 0.95:
            return 'EXCELLENT'
        elif jfi >= 0.85:
            return 'GOOD'
        elif jfi >= 0.70:
            return 'FAIR'
        elif jfi >= 0.50:
            return 'POOR'
        else:
            return 'CRITICAL'
    
    def process_kpi_window(self, df_window):
        """
        Process KPI window and return per-UE metrics with overall fairness
        
        Args:
            df_window: DataFrame with KPI samples
        
        Returns:
            list: Per-UE metrics with overall JFI
        """
        # Get latest timestamp
        latest_time = df_window['Time (UNIX ms)'].max()
        df_latest = df_window[df_window['Time (UNIX ms)'] == latest_time]
        
        # Get active UEs
        active_ues = df_latest[
            (df_latest['DRB.UEThpDl (kbps)'] > 0) | 
            (df_latest['DRB.UEThpUl (kbps)'] > 0)
        ]
        
        if len(active_ues) == 0:
            return []
        
        # Calculate overall JFI across all UEs
        throughput_dl = active_ues['DRB.UEThpDl (kbps)'].values
        throughput_ul = active_ues['DRB.UEThpUl (kbps)'].values
        prb_dl = active_ues['RRU.PrbTotDl (PRBs)'].values
        prb_ul = active_ues['RRU.PrbTotUl (PRBs)'].values
        
        jfi_dl = self.calculate_jfi(throughput_dl)
        jfi_ul = self.calculate_jfi(throughput_ul)
        jfi_prb_dl = self.calculate_jfi(prb_dl)
        jfi_prb_ul = self.calculate_jfi(prb_ul)
        
        overall_jfi = np.mean([jfi_dl, jfi_ul, jfi_prb_dl, jfi_prb_ul])
        fairness_status = self.classify_fairness(overall_jfi, len(active_ues))
        
        timestamp = datetime.fromtimestamp(latest_time / 1000).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        
        # Build per-UE records
        ue_records = []
        for idx, row in active_ues.iterrows():
            ue_record = {
                'time_unix_ms': int(latest_time),
                'timestamp': timestamp,
                'ue_id': int(row['UE ID']),
                'throughput_dl': round(row['DRB.UEThpDl (kbps)'], 2),
                'throughput_ul': round(row['DRB.UEThpUl (kbps)'], 2),
                'prb_dl': round(row['RRU.PrbTotDl (PRBs)'], 2),
                'prb_ul': round(row['RRU.PrbTotUl (PRBs)'], 2),
                'overall_jfi': round(overall_jfi, 4),
                'fairness_status': fairness_status
            }
            ue_records.append(ue_record)
        
        return ue_records
    
    def log_fairness_metrics(self, ue_records):
        """Write per-UE fairness metrics to CSV"""
        if not ue_records:
            return
        
        # Write each UE as a separate row
        with open(self.output_csv, 'a') as f:
            for ue in ue_records:
                row = f"{ue['time_unix_ms']},{ue['timestamp']},{ue['ue_id']}," \
                      f"{ue['throughput_dl']},{ue['throughput_ul']}," \
                      f"{ue['prb_dl']},{ue['prb_ul']}," \
                      f"{ue['overall_jfi']},{ue['fairness_status']}\n"
                f.write(row)
            f.flush()  # Force immediate write
        
        # Simple per-UE fairness output
        print("\n" + "="*50)
        print(f"Fairness Report - {ue_records[0]['timestamp']}")
        print("="*50)
        for ue in ue_records:
            jfi = ue['overall_jfi']
            status = ue['fairness_status']
            print(f"UE {ue['ue_id']}: {jfi:.4f} ({status})")
        print("="*50 + "\n")
        sys.stdout.flush()
        
        # Also log summary to logger
        first_ue = ue_records[0]
        status = first_ue['fairness_status']
        jfi = first_ue['overall_jfi']
        num_ues = len(ue_records)
        
        if status in ['POOR', 'CRITICAL']:
            self.logger.warning(f"⚠️ {status}: {num_ues} UEs, JFI={jfi:.3f}")
        elif status == 'EXCELLENT':
            self.logger.info(f"✓ {status}: {num_ues} UEs, JFI={jfi:.3f}")
        else:
            self.logger.info(f"○ {status}: {num_ues} UEs, JFI={jfi:.3f}")
        
        # Force flush all handlers
        for handler in self.logger.handlers:
            handler.flush()
        sys.stdout.flush()
    
    def run(self):
        """Main monitoring loop"""
        self.logger.info("=" * 70)
        self.logger.info("JAIN'S FAIRNESS INDEX LOGGER STARTED")
        self.logger.info("=" * 70)
        self.logger.info(f"KPI Source: {self.kpi_csv_path}")
        self.logger.info(f"Output: {self.output_csv}")
        self.logger.info(f"Polling interval: {self.polling_interval}s")
        self.logger.info("=" * 70)
        
        while self.running:
            try:
                # Read KPI data
                df = pd.read_csv(self.kpi_csv_path)
                df.columns = df.columns.str.strip().str.rstrip(',')
                
                # Filter to offset=0 samples (if column exists)
                if 'Reporting Time Offset (ms)' in df.columns:
                    df = df[df['Reporting Time Offset (ms)'] == 0]
                
                # Process new data
                if len(df) > self.last_processed_index:
                    new_samples = df.iloc[self.last_processed_index:]
                    
                    # Process window - returns list of per-UE records
                    ue_records = self.process_kpi_window(new_samples)
                    
                    if ue_records:
                        self.log_fairness_metrics(ue_records)
                    
                    self.last_processed_index = len(df)
                    sys.stdout.flush()  # Force output after each batch
                
                time.sleep(self.polling_interval)
                
            except KeyboardInterrupt:
                self.logger.info("Shutdown requested")
                break
            except FileNotFoundError:
                self.logger.warning(f"KPI file not found: {self.kpi_csv_path}")
                time.sleep(self.polling_interval)
            except Exception as e:
                self.logger.error(f"Error processing KPIs: {e}")
                import traceback
                self.logger.error(traceback.format_exc())
                time.sleep(self.polling_interval)
        
        self.logger.info("Jain's Fairness Logger stopped")
    
    def stop(self):
        """Stop the logger"""
        self.running = False

def main():
    """Entry point"""
    logger = JainsFairnessLogger()
    
    # Handle graceful shutdown
    def signal_handler(sig, frame):
        print("\nShutdown signal received...")
        logger.stop()
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Run logger
    logger.run()

if __name__ == '__main__':
    main()
