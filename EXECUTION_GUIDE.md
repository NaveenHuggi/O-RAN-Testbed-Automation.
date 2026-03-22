# O-RAN Testbed - Comprehensive Execution Guide

## Quick Start

### Prerequisites
- All components built and compiled (gNB with E2 support, UE, FlexRIC)
- System requirements: ~8GB RAM, multi-core CPU

### Basic Workflow
```bash
# 1. Start the complete testbed
cd /home/open5gs/O-RAN-Testbed-Automation/OpenAirInterface_Testbed
./run_with_grafana_dashboard.sh

# 2. The script will start in sequence:
#    - 5G Core (Docker containers)
#    - FlexRIC (RIC platform)
#    - gNodeB (with E2 Agent)
#    - User Equipment (UE1)
#    - Grafana Dashboard
#    - xApp KPM Monitor

# 3. Wait for system to stabilize (~30 seconds)
# 4. Access Grafana at http://localhost:3000
#    - Username: admin
#    - Password: admin
```

---

## Detailed Component-by-Component Guide

### 1. Starting the Testbed

**Command:**
```bash
./run_with_grafana_dashboard.sh
```

**What Happens:**
- **5G Core**: 27 Docker containers start (AMF, SMF, UPF, etc.)
- **FlexRIC**: nearRT-RIC starts and listens on port 36421
- **gNodeB**: Starts with E2 agent enabled, connects to FlexRIC
- **UE**: First UE (ue1) starts and registers with core network
- **Grafana**: Dashboard auto-opens at http://localhost:3000
- **xApp**: KPM monitoring starts writing to CSV

**Expected Output:**
```
Running 5G Core components...
[+] Running 27/27 ✔
Running FlexRIC...
FlexRIC: RUNNING
Running gNodeB...  
gNodeB: RUNNING
Running User Equipment...
User Equipment: RUNNING (ue1)
```

**Verification:**
```bash
# Check gNB logs
cd Next_Generation_Node_B
./view_logs.sh

# Check UE logs  
cd User_Equipment
tail -f logs/ue1_stdout.txt

# Check FlexRIC
cd RAN_Intelligent_Controllers/Flexible-RIC
tail -f logs/flexric_stdout.txt
```

---

### 2. Adding More UEs

**Start Multiple UEs:**
```bash
cd User_Equipment
./run_multiple_ues.sh 7  # Start UEs 1-7
```

**Check Running UEs:**
```bash
./is_running.sh
# Output: User Equipment: RUNNING (ue1 ue2 ue3 ue4 ue5 ue6 ue7)
```

**View Individual UE Logs:**
```bash
tail -f logs/ue3_stdout.txt
```

---

### 3. Traffic Generation

#### Variable Traffic (With Random Spikes)
```bash
cd User_Equipment/additional_scripts
./simulate_core_variable_traffic.sh
```

**What It Does:**
- Generates random traffic patterns per UE
- **80M-100M spikes** with 20% probability (triggers SDU buffer overflow)
- Regular traffic: 100K-999K or 1M-50M
- Random durations: 5-19 seconds
- Random pauses: 3-12 seconds

**Monitoring Traffic:**
```bash
# Press Ctrl+C to stop traffic generation
# Traffic continues until manually stopped
```

#### Other Traffic Scripts:
```bash
# Constant core-to-UE traffic
./simulate_core_traffic_to_ue.sh

# Constant UE-to-core traffic
./simulate_ue_traffic_to_core.sh
```

---

### 4. Drift Detection (Anomaly-Based)

**Start Drift Detector:**
```bash
cd RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/drift_detection
./start_anomaly_detector.sh
```

**What It Does:**
- Uses **Isolation Forest + Moving Average** for anomaly detection
- Detects three drift levels:
  - **NO_DRIFT**: System stable
  - **GRADUAL_DRIFT**: Traffic pattern changes, same UEs
  - **SUDDEN_DRIFT**: UE addition/removal

**Monitor Drift Detection:**
```bash
# Main drift detector log
tail -f logs/drift_detector.log

# RIC actions log
tail -f logs/ric_actions.csv

# Drift events
tail -f logs/drift_events.csv  # Created when drift occurs
```

**Configuration:**
- Config file: `drift_config.yaml`
- RIC Control: Currently `dry_run: false` (active control)
- Logs: `logs/` directory

---

### 5. Monitoring with Grafana

**Access Dashboard:**
```url
http://localhost:3000/dashboards
```

**Default Credentials:**
- Username: `admin`
- Password: `admin`

**Key Panels:**
- **UE Downlink Throughput**: Real-time DL throughput per UE
- **PRB Allocation**: Physical Resource Block usage
- **Active UE Count**: Number of connected UEs
- **RSRP**: Signal strength
- **Total RIC Actions**: Control actions executed

**Data Source:**
- CSV file: `RAN_Intelligent_Controllers/Flexible-RIC/logs/KPI_Metrics.csv`
- Http server: `http://localhost:3030/KPI_Metrics.csv`
- Update interval: 1 second

---

### 6. Managing UEs

#### Stop a Specific UE
```bash
cd User_Equipment
./stop.sh 7  # Stop UE7
```

**What Happens:**
1. SIGTERM sent to UE process
2. **3-second wait** for network detach (graceful deregistration)
3. Network namespace removed
4. UE disappears from gNB logs immediately
5. **5 seconds later**: UE removed from dashboard (xApp filters it out)

#### Stop All UEs
```bash
./stop.sh  # No argument = stop all
```

#### Stop Multiple UEs
```bash
./stop_multiple_ues.sh 7  # Stop all UEs 1-7
```

#### Check UE Status
```bash
./is_running.sh
# Output shows: User Equipment: RUNNING (ue1 ue3 ue5)
```

---

### 7. Viewing Logs

#### gNodeB Logs (Filtered)
```bash
cd Next_Generation_Node_B
./view_logs.sh
```
- **SDU buffer messages are filtered** from view
- Original logs still contain them in `logs/gnb_stdout.txt`

#### UE Logs
```bash
cd User_Equipment
# Single UE
tail -f logs/ue1_stdout.txt

# All UEs
./view_all_ue_logs.sh
```

#### FlexRIC Logs
```bash
cd RAN_Intelligent_Controllers/Flexible-RIC
tail -f logs/flexric_stdout.txt
```

#### Drift Detection Logs
```bash
cd RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/drift_detection
tail -f logs/drift_detector.log
```

#### RIC Actions
```bash
tail -f logs/ric_actions.csv
# Shows: Timestamp, Drift_Type, Action, Parameters, Status, DryRun
```

---

### 8. Stopping the Testbed

**Stop Script:**
```bash
cd Next_Generation_Node_B
./stop.sh
```

This stops:
- gNodeB
- UE (all instances)
- FlexRIC
- 5G Core (Docker containers)
- Grafana
- Python HTTP server

**Manual Cleanup (if needed):**
```bash
# Kill specific processes
pkill -9 -f nr-softmodem
pkill -9 -f nr-uesoftmodem
pkill -9 -f nearRT-RIC
pkill -9 -f xapp_kpm_moni
pkill -9 -f grafana-server
pkill -9 -f "python3.*3030"

# Stop Docker containers
cd 5G_Core_Network/Additional_Cores_5GDeploy
docker compose down
```

---

## Common Scenarios

### Scenario 1: Testing UE Addition/Removal Drift

```bash
# 1. Start testbed with 1 UE
./run_with_grafana_dashboard.sh

# 2. Start drift detector
cd RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/drift_detection
./start_anomaly_detector.sh

# 3. Add more UEs (triggers SUDDEN_DRIFT)
cd User_Equipment
./run_multiple_ues.sh  7

# 4. Monitor drift logs
tail -f ../RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/drift_detection/logs/drift_detector.log

# 5. Remove UEs (triggers SUDDEN_DRIFT)
./stop.sh 7
./stop.sh 6
```

### Scenario 2: Testing SDU Buffer Overflow

```bash
# 1. Start testbed
./run_with_grafana_dashboard.sh

# 2. Start aggressive traffic (triggers SDU buffer overflow)
cd User_Equipment/additional_scripts
./simulate_core_variable_traffic.sh

# 3. Monitor for traffic spikes (80M-100M = 20% chance)
# 4. Check gNB logs (SDU messages filtered from view but still occurring)
```

### Scenario 3: Testing Dashboard UE Removal

```bash
# 1. Start testbed with multiple UEs
./run_with_grafana_dashboard.sh
cd User_Equipment
./run_multiple_ues.sh 5

# 2. Open Grafana dashboard
# URL: http://localhost:3000

# 3. Stop a UE
./stop.sh 3

# 4. Observe:
#    - UE detaches from network (3 seconds)
#    - xApp stops writing UE data after 5 zero-throughput samples
#    - UE disappears from dashboard (~8 seconds total)
```

---

## File Locations

### Configuration Files
- gNB config: `Next_Generation_Node_B/configs/gnb.conf`
- UE configs: `User_Equipment/configs/ue*.conf`
- Drift config: `RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/drift_detection/drift_config.yaml`
- FlexRIC config: `RAN_Intelligent_Controllers/Flexible-RIC/flexric/configs/flexric.conf`

### Log Files
- gNB: `Next_Generation_Node_B/logs/gnb_stdout.txt`
- UE: `User_Equipment/logs/ue*_stdout.txt`
- FlexRIC: `RAN_Intelligent_Controllers/Flexible-RIC/logs/flexric_stdout.txt`
- xApp KPM: `RAN_Intelligent_Controllers/Flexible-RIC/logs/KPI_Metrics.csv`
- Drift: `RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/drift_detection/logs/`

### Scripts
- Main: `run_with_grafana_dashboard.sh`
- Stop: `Next_Generation_Node_B/stop.sh`
- UE management: `User_Equipment/run_multiple_ues.sh`, `stop.sh`
- Traffic: `User_Equipment/additional_scripts/simulate_*.sh`
- Drift: `RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/drift_detection/start_anomaly_detector.sh`

---

## Troubleshooting

### gNB Won't Start
```bash
# Check if E2 Agent was enabled
strings Next_Generation_Node_B/openairinterface5g/cmake_targets/ran_build/build/nr-softmodem | grep e2_agent

# If no output, rebuild with E2:
cd Next_Generation_Node_B/openairinterface5g/cmake_targets
./build_oai -w SIMU --gNB --build-e2
```

### UE Won't Start
```bash
# Check if binary exists
ls User_Equipment/openairinterface5g/cmake_targets/ran_build/build/nr-uesoftmodem

# If missing, rebuild:
cd User_Equipment/openairinterface5g/cmake_targets
./build_oai -w SIMU --nrUE
```

### FlexRIC Crashes (No E2 Nodes)
- Ensure gNB was built with `--build-e2` flag
- Check gNB logs for E2 connection messages
- Wait longer for E2 setup (script waits 30s)

### Dashboard Shows Disconnected UEs
- **Expected behavior** now - xApp filters them after 5 seconds
- UEs with 0 throughput for 5+ samples are excluded

### Traffic Script Won't Stop
```bash
# Find and kill iperf processes
pkill -9 -f iperf
cd User_Equipment/additional_scripts
# Press Ctrl+C in the terminal running the script
```

---

## Key Features Implemented

✅ **E2 Agent Integration**: gNB connects to FlexRIC with E2SM-KPM
✅ **Anomaly-Based Drift Detection**: Isolation Forest + Moving Average  
✅ **Automatic UE Removal**: Disconnected UEs filtered from dashboard
✅ **Graceful UE Detach**: 3-second wait for network deregistration
✅ **SDU Log Filtering**: View logs without SDU buffer noise
✅ **Variable Traffic**: Random spikes to trigger buffer overflow
✅ **RIC Control Actions**: Dry-run disabled, active control enabled
✅ **Real-Time Monitoring**: Grafana dashboard with live KPI data

---

## Next Steps After Startup

1. **Access Grafana**: http://localhost:3000 (admin/admin)
2. **Start Traffic**: `./simulate_core_variable_traffic.sh`
3. **Enable Drift Detection**: `./start_anomaly_detector.sh`
4. **Test UE Management**: Add/remove UEs with `run_multiple_ues.sh` and `stop.sh`
5. **Monitor Logs**: Use `tail -f` on various log files
6. **Watch Dashboard**: Observe metrics and UE behavior in real-time

---

**End of Guide**
