# Jain's Fairness Index (JFI) Logger - Documentation

## Overview

The JFI logger **continuously monitors** resource allocation fairness across all UEs connected to the gNodeB. It calculates Jain's Fairness Index for:
- **Throughput** (Downlink & Uplink)
- **PRB Allocation** (Downlink & Uplink)

---

## What It Does

### 1. Calculates Fairness Metrics

For each time window (every second):
- **JFI for DL Throughput**: How fairly is downlink throughput distributed?
- **JFI for UL Throughput**: How fairly is uplink throughput distributed?
- **JFI for DL PRBs**: Are Physical Resource Blocks fairly allocated for downlink?
- **JFI for UL PRBs**: Are Physical Resource Blocks fairly allocated for uplink?

### 2. Provides Context

For each metric, logs:
- Number of active UEs
- Mean, Min, Max, Std Dev of resource allocation
- Overall fairness classification

### 3. Classifies Fairness

| JFI Value | Classification | Meaning |
|-----------|----------------|---------|
| 0.95 - 1.0 | **EXCELLENT** | Near-perfect fairness |
| 0.85 - 0.95 | **GOOD** | Acceptable fairness |
| 0.70 - 0.85 | **FAIR** | Moderate fairness |
| 0.50 - 0.70 | **POOR** | Concerning unfairness |
| < 0.50 | **CRITICAL** | Severe unfairness |

---

## How to Use

### Quick Start

```bash
cd /home/open5gs/O-RAN-Testbed-Automation/OpenAirInterface_Testbed/RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/drift_detection

# Option 1: Use startup script (recommended)
./start_jfi_logger.sh

# Option 2: Run directly
.venv/bin/python3 jains_fairness_logger.py
```

### Monitor Fairness

```bash
# Watch real-time fairness metrics
tail -f logs/jains_fairness_index.csv

# View log messages (warnings for poor fairness)
tail -f logs/jfi_logger.log
```

### Example Output

**CSV Output** (`logs/jains_fairness_index.csv`):
```csv
Time (UNIX ms),Timestamp,Num_UEs,JFI_Throughput_DL,JFI_Throughput_UL,JFI_PRB_DL,JFI_PRB_UL,...
1735214400000,2025-12-26 19:00:00.000,3,0.9823,0.9456,0.9901,0.9678,...
```

**Log Messages**:
```
[INFO] ✓ EXCELLENT Fairness: 3 UEs, JFI_DL=0.982, JFI_UL=0.946
[WARNING] ⚠️ POOR Fairness: 2 UEs, JFI_DL=0.623, JFI_UL=0.701
```

---

## Understanding the Output

### CSV Columns

| Column | Description |
|--------|-------------|
| `Num_UEs` | Number of active UEs in this window |
| `JFI_Throughput_DL` | Jain's Fairness Index for DL throughput (0-1) |
| `JFI_Throughput_UL` | Jain's Fairness Index for UL throughput (0-1) |
| `JFI_PRB_DL` | Jain's Fairness Index for DL PRB allocation (0-1) |
| `JFI_PRB_UL` | Jain's Fairness Index for UL PRB allocation (0-1) |
| `Throughput_DL_Mean` | Average DL throughput across all UEs (kbps) |
| `Throughput_DL_Min` | Minimum DL throughput (poorest UE) |
| `Throughput_DL_Max` | Maximum DL throughput (best UE) |
| `PRB_DL_Mean` | Average PRB allocation |
| `Fairness_Status` | Overall classification (EXCELLENT/GOOD/FAIR/POOR/CRITICAL) |

### Example Scenarios

**Scenario 1: Perfect Fairness (3 UEs)**
```
UE1: 5000 kbps
UE2: 5000 kbps  
UE3: 5000 kbps
→ JFI = 1.0 (EXCELLENT)
```

**Scenario 2: Moderate Fairness (3 UEs)**
```
UE1: 8000 kbps
UE2: 5000 kbps
UE3: 3000 kbps
→ JFI ≈ 0.87 (GOOD)
```

**Scenario 3: Poor Fairness (3 UEs)**
```
UE1: 15000 kbps
UE2: 1000 kbps
UE3: 500 kbps
→ JFI ≈ 0.42 (CRITICAL)
```

---

## Integration with Drift Detection

The JFI logger works **alongside** the drift detector:

1. **Drift Detector**: Identifies when system behavior changes
2. **RIC Control**: Takes corrective actions (e.g., "REDISTRIBUTE_PRBS")
3. **JFI Logger**: Measures **if the actions improved fairness**

### Workflow Example

```
1. Initial State: 2 UEs, JFI = 0.95 (EXCELLENT)
2. Event: Add UE #3
3. Drift Detected: SUDDEN_DRIFT
4. RIC Action: REDISTRIBUTE_PRBS
5. JFI Logger: Measures new JFI
   - If JFI stays > 0.9 → Action worked! ✓
   - If JFI drops to 0.6 → Action failed, need adjustment ✗
```

---

## Testing Fairness

### Test 1: Add UEs and Check Fairness

```bash
# Terminal 1: Start testbed
cd /home/open5gs/O-RAN-Testbed-Automation/OpenAirInterface_Testbed
./run_with_grafana_dashboard.sh

# Terminal 2: Start JFI logger
cd RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/drift_detection
./start_jfi_logger.sh

# Terminal 3: Watch fairness
tail -f logs/jains_fairness_index.csv | grep -E "Num_UEs|[0-9]"

# Terminal 4: Add UEs
cd User_Equipment
./connect_ue.sh 2  # Add UE 2
sleep 10
./connect_ue.sh 3  # Add UE 3

# Check: Does JFI stay above 0.85?
```

### Test 2: Traffic Variation

```bash
# Generate variable traffic
cd User_Equipment/additional_scripts
./simulate_core_variable_traffic.sh

# Watch JFI - should remain relatively stable (> 0.7)
# Large fluctuations indicate scheduling issues
```

---

## Stop the Logger

```bash
# Find PID
pgrep -f jains_fairness_logger.py

# Kill
kill <PID>

# Or use pkill
pkill -f jains_fairness_logger.py
```

---

## Troubleshooting

### No JFI values logged

**Check**:
```bash
# Is KPI data flowing?
tail -5 ../../logs/KPI_Metrics.csv

# Are there active UEs?
grep -v "^0,0" ../../logs/KPI_Metrics.csv | tail -5
```

**Fix**: Ensure testbed is running and UEs are connected with traffic.

### JFI always 1.0

**Cause**: Only 1 UE active (single UE is always "fair")

**Solution**: Connect multiple UEs

### JFI values seem wrong

**Check** the raw data:
```bash
# Last 10 samples for each UE
tail -20 ../../logs/KPI_Metrics.csv | cut -d',' -f3,7,8,9,10
```

Verify throughput values make sense.

---

## Advanced: Grafana Integration

The JFI CSV can be added to Grafana:

1. Configure Infinity datasource to read `jains_fairness_index.csv`
2. Create panels:
   - **Line chart**: JFI over time (all 4 metrics)
   - **Gauge**: Current overall JFI
   - **Stat**: Fairness status (color-coded)
   - **Table**: Per-metric breakdown

---

## Mathematical Details

### Jain's Fairness Index Formula

```
JFI = (Σx_i)² / (n × Σx_i²)
```

Where:
- `x_i` = resource for UE i (throughput or PRBs)
- `n` = number of UEs

### Properties

- **Range**: [1/n, 1]
- **1.0**: Perfect fairness (all UEs equal)
- **1/n**: Worst case (one UE gets everything)
- **Independent of scale**: Works for any resource type

### Example Calculation

3 UEs with throughput: [5000, 5000, 3000] kbps

```
Sum = 13000
Sum² = 169,000,000
Sum of squares = 25,000,000 + 25,000,000 + 9,000,000 = 59,000,000

JFI = 169,000,000 / (3 × 59,000,000)
    = 169,000,000 / 177,000,000
    ≈ 0.955 (EXCELLENT)
```

---

## Files Created

- `jains_fairness_logger.py` - Main logger script
- `start_jfi_logger.sh` - Startup helper
- `logs/jains_fairness_index.csv` - Fairness metrics (auto-created)
- `logs/jfi_logger.log` - Log messages (auto-created)
- `logs/jfi_console.log` - Console output (auto-created)

---

**Author**: O-RAN Drift Detection System  
**Date**: 2025-12-26  
**Version**: 1.0.0
