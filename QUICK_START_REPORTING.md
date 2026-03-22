# Quick Start Guide - O-RAN Performance Report Generator

## Installation (One-Time Setup)

```bash
cd /home/open5gs/O-RAN-Testbed-Automation/OpenAirInterface_Testbed

# Test configuration
python3 reporting/test_configuration.py

# Install dependencies (if needed)
pip3 install --user -r reporting/requirements.txt
```

## Basic Usage

### Generate Complete Report (All Scenarios)

```bash
./generate_performance_report.sh
```

**Duration**: ~1-2 hours for all 8 scenarios
**Output**: `reports/report_YYYY-MM-DD_HH-MM-SS/`

### Generate Quick Report (Single Scenario)

```bash
./generate_performance_report.sh --scenarios baseline
```

**Duration**: ~5 minutes (including testbed startup)

### Generate Custom Report (Selected Scenarios)

```bash
./generate_performance_report.sh --scenarios baseline scalability_light scalability_medium
```

## Available Scenarios

| Scenario | UEs | Duration | Traffic | Description |
|----------|-----|----------|---------|-------------|
| `baseline` | 1 | 180s | No | Baseline performance |
| `scalability_light` | 3 | 180s | Yes | Light load test |
| `scalability_medium` | 5 | 180s | Yes | Medium load test |
| `scalability_heavy` | 7 | 180s | Yes | Heavy load test |
| `traffic_variation` | 3 | 300s | Variable | Traffic patterns |
| `ue_dynamics` | 5 | 240s | Yes | UE add/remove |
| `drift_detection` | 5 | 300s | Yes | Drift validation |
| `fairness_monitoring` | 5 | 240s | Yes | JFI monitoring |

## Viewing Results

### Open HTML Report

```bash
# Find latest report
LATEST=$(ls -td reports/report_* | head -1)

# Print location
echo "Report: file://$(realpath $LATEST/index.html)"

# Open in browser (if available)
firefox $LATEST/index.html
# or
chromium-browser $LATEST/index.html
# or
xdg-open $LATEST/index.html
```

### View JSON Results

```bash
LATEST=$(ls -td reports/report_* | head -1)
cat $LATEST/results.json | python3 -m json.tool
```

### Check Charts

```bash
LATEST=$(ls -td reports/report_* | head -1)
ls $LATEST/charts/
```

## Report Contents

Each report includes:

- **Executive Summary**: Key performance indicators
- **Scenario Results**: Detailed analysis for each test
  - Configuration details
  - KPI statistics (mean, median, std, min, max, percentiles)
  - Time-series charts (throughput, PRB, RSRP, UE count)
  - Drift detection analysis
  - RIC action analysis
  - Fairness metrics
  - Performance score (0-100)
- **Comparison**: Cross-scenario analysis and ranking
- **Charts**: All visualizations (PNG format, 150 DPI)
- **Raw Data**: CSV exports for each scenario

## Key Metrics

### Throughput
- **DL Throughput**: Downlink throughput in kbps
- **UL Throughput**: Uplink throughput in kbps

### Resource Utilization
- **PRB Allocation**: Physical Resource Blocks (DL/UL)
- **PRB Efficiency**: Utilization percentage

### Signal Quality
- **RSRP**: Reference Signal Received Power (dBm)

### Fairness
- **JFI**: Jain's Fairness Index (0-1 scale, 1 = perfect fairness)
- **Per-UE Fairness**: Individual UE fairness scores

### Drift Detection
- **Event Count**: Number of drift events detected
- **Detection Latency**: Time to detect drift
- **Drift Types**: GRADUAL_DRIFT, SUDDEN_DRIFT

### RIC Actions
- **Total Actions**: Number of RIC control actions
- **Success Rate**: Percentage of successful actions
- **Action Types**: Distribution by action category

## Troubleshooting

### Dependencies Not Found

```bash
pip3 install --user pandas numpy matplotlib plotly jinja2 pyyaml seaborn scipy
```

### Can't Start Testbed

```bash
# Stop any running instances
cd /home/open5gs/O-RAN-Testbed-Automation/OpenAirInterface_Testbed
./stop.sh

# Try again
./generate_performance_report.sh
```

### No Data Collected

Check if KPI metrics file exists:
```bash
ls -lh RAN_Intelligent_Controllers/Flexible-RIC/logs/KPI_Metrics.csv
```

If missing, the xApp may not be running correctly.

### Permission Denied

```bash
chmod +x generate_performance_report.sh
chmod +x reporting/*.py
```

### Charts Not Generating

Check matplotlib backend:
```bash
python3 -c "import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; print('OK')"
```

## Customization

### Modify Scenario Duration

Edit `reporting/config.yaml`:

```yaml
scenarios:
  baseline:
    duration: 300  # Change from 180 to 300 seconds
```

### Add New Scenario

Edit `reporting/config.yaml`:

```yaml
scenarios:
  my_test:
    name: "My Custom Test"
    description: "Testing custom configuration"
    duration: 180
    num_ues: 4
    traffic_enabled: true
```

Run with:
```bash
./generate_performance_report.sh --scenarios my_test
```

### Change Thresholds

Edit `reporting/config.yaml`:

```yaml
metrics:
  throughput_dl:
    threshold_min: 5000  # Change from 1000 to 5000 kbps
```

## Tips

- **First Run**: Start with a single scenario to validate setup
- **Long Tests**: Run during off-peak hours
- **Monitor**: Check `reporting/report_generation.log` for progress
- **Interrupt**: Press Ctrl+C for graceful shutdown
- **Cleanup**: System automatically cleans up testbed after completion

## Command Reference

```bash
# Full test suite
./generate_performance_report.sh

# Quick test
./generate_performance_report.sh --scenarios baseline

# Custom scenarios
./generate_performance_report.sh --scenarios scenario1 scenario2 scenario3

# Help
./generate_performance_report.sh --help

# Validate setup
python3 reporting/test_configuration.py

# View configuration
cat reporting/config.yaml

# Check latest report
ls -lt reports/ | head
```

## Files and Directories

- `generate_performance_report.sh` - Main script
- `reporting/config.yaml` - Configuration file
- `reporting/README.md` - Full documentation
- `reporting/*.py` - Python modules
- `reports/` - Generated reports
- `reporting/report_generation.log` - Execution log

## Support

For detailed documentation, see: `reporting/README.md`

For issues:
1. Check log file: `reporting/report_generation.log`
2. Validate configuration: `python3 reporting/test_configuration.py`
3. Review testbed logs in respective component directories
