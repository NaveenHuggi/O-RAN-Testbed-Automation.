# Continuous Traffic Generator for ML Training

## Purpose
Generate sustained, high-volume traffic for collecting ML training data with meaningful KPI metrics.

## Script Location
```bash
User_Equipment/additional_scripts/generate_continuous_training_traffic.sh
```

## Key Differences from simulate_core_variable_traffic.sh

| Feature | Variable Traffic | Continuous Training |
|---------|-----------------|---------------------|
| **Traffic Pattern** | Bursty (5-19s bursts) | **Continuous (sustained)** |
| **Pauses** | 3-12s between bursts | **No pauses** |
| **Bandwidth** | Random (100K-20M) | **Fixed 10M per UE** |
| **Purpose** | Realistic scenarios | **Training data** |
| **KPI Visibility** | Low (mostly idle) | **High (always active)** |

## How to Use

### 1. Start Testbed
```bash
cd /home/open5gs/O-RAN-Testbed-Automation/OpenAirInterface_Testbed
./run_with_grafana_dashboard.sh
```

### 2. Wait for UE Connection
Ensure UE is connected (check logs or dashboard).

### 3. Start Continuous Traffic
```bash
cd User_Equipment/additional_scripts
./generate_continuous_training_traffic.sh
```

**Expected Output**:
```
==============================================
CONTINUOUS High-Volume Traffic Generator
for ML Training Data Collection
==============================================
Mode: CONTINUOUS, sustained high bandwidth
Bandwidth: 10M per UE
Duration: Until Ctrl+C
==============================================

Starting continuous traffic for 1 UE(s)...
[UE 1] CONTINUOUS traffic worker started (target 10.60.0.1)
[UE 1] Bandwidth: 10M (sustained)
Started continuous traffic for UE 1 (PID: 12345)

✓ Continuous high-volume traffic active!
  KPI metrics should now show sustained throughput
  Press Ctrl+C to stop
```

### 4. Monitor KPIs
In another terminal:
```bash
# Watch real-time KPIs
tail -f RAN_Intelligent_Controllers/Flexible-RIC/logs/KPI_Metrics.csv
```

**You should now see**:
```csv
Time (UNIX ms),UE ID,DRB.UEThpDl (kbps),DRB.UEThpUl (kbps),RRU.PrbTotDl (PRBs),...
1763474506330,1,8523.45,125.67,273,...
1763474507330,1,8612.23,128.34,273,...
1763474508330,1,8445.89,122.45,273,...
```
**✓ Non-zero throughput values!**

### 5. Collect Training Data
Let it run for **10-15 minutes** to collect sufficient training samples:
- At 1 sample/second: 600-900 samples
- Recommended: 1000+ samples for good model training

### 6. Optional: Add More UEs
While traffic is running, add UE2 in another terminal:
```bash
cd User_Equipment
sudo ./run.sh 2
```

The script will **automatically detect** and start traffic for UE2!

### 7. Stop Traffic
Press `Ctrl+C` in the traffic script terminal.

**Output**:
```
Stopping continuous traffic workers...
All traffic stopped.
```

## Multi-UE Behavior

The script continuously monitors for UE changes:

**UE Addition**: Automatically starts traffic for new UE
```
monitor_ues: Detected new UE 2
[UE 2] CONTINUOUS traffic worker started
Started continuous traffic for UE 2 (PID: 12346)
```

**UE Removal**: Automatically stops traffic when UE disconnects
```
[UE 1] UE is no longer running. Stopping traffic worker.
```

## Training Data Collection Workflow

```
1. Start testbed → 2. Start continuous traffic → 3. Wait 10-15 min → 4. Stop → 5. Copy CSV
                                ↓
                    Monitor KPIs (should show continuous throughput)
```

### After Collection
```bash
# Copy KPI data to drift detection training directory
cp RAN_Intelligent_Controllers/Flexible-RIC/logs/KPI_Metrics.csv \
   RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/drift_detection/training_data/

# Train LSTM model
cd RAN_Intelligent_Controllers/Flexible-RIC/additional_scripts/drift_detection
.venv/bin/python3 lstm_model_trainer.py
```

## Bandwidth Configuration

To change bandwidth, edit the script:
```bash
# Line 60:
CONTINUOUS_BANDWIDTH="10M"  # Change to 5M, 15M, 20M, etc.
```

## Troubleshooting

### Issue: KPIs still show zero
**Check**:
1. Is UE connected? `./is_running.sh` in User_Equipment
2. Is iperf running? `ps aux | grep iperf`
3. Is traffic reaching UE? Check UE logs for PDU session

### Issue: "Error: No running UEs found"
**Solution**: Start UE first with `./run_background.sh` in User_Equipment

### Issue: Traffic stops after a few seconds
**Check**: iperf process may have crashed. Look in UE logs for errors.

## Next Steps After Data Collection

1. **Verify data quality**: Check that DRB.UEThpDl and DRB.UEThpUl are non-zero
2. **Train LSTM model**: Use the new training data
3. **Validate model**: Check R² score is > 0.7
4. **Deploy drift detection**: Proceed with Phase 3

---

**Note**: This script generates **high network load**. Only use for training data collection, not for production testing.
