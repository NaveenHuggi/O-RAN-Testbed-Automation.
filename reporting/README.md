# O-RAN Testbed Automated Performance Report Generator

## Overview

This automated reporting system executes different test scenarios on the O-RAN testbed, collects performance metrics, performs statistical analysis, and generates comprehensive HTML reports with visualizations.

## Features

- **Automated Test Execution**: Runs predefined test scenarios automatically
- **Multi-Scenario Support**: Baseline, scalability, traffic variation, drift detection, and fairness tests
- **Comprehensive Data Collection**: KPI metrics, drift events, RIC actions, fairness indices
- **Statistical Analysis**: Mean, median, std dev, percentiles for all metrics
- **Rich Visualizations**: Time-series plots, box plots, comparison charts
- **HTML Reports**: Professional, responsive HTML reports with embedded charts
- **Scenario Comparison**: Compare performance across different test scenarios

## Quick Start

### Prerequisites

- O-RAN testbed fully installed and configured
- Python 3.7 or higher
- No other tests running on the testbed

### Installation

Dependencies are automatically installed on first run. To manually install:

```bash
pip3 install --user -r reporting/requirements.txt
```

### Generate Report

Run all scenarios:
```bash
./generate_performance_report.sh
```

Run specific scenarios:
```bash
./generate_performance_report.sh --scenarios baseline scalability_light
```

Use custom config:
```bash
./generate_performance_report.sh --config my_config.yaml
```

## Available Test Scenarios

Configured in `reporting/config.yaml`:

1. **baseline**: Single UE baseline performance (180s)
2. **scalability_light**: 3 UEs with traffic (180s)
3. **scalability_medium**: 5 UEs with traffic (180s)
4. **scalability_heavy**: 7 UEs with traffic (180s)
5. **traffic_variation**: Variable traffic patterns (300s)
6. **ue_dynamics**: UE addition/removal testing (240s)
7. **drift_detection**: Drift detection validation (300s)
8. **fairness_monitoring**: Jain's Fairness Index monitoring (240s)

## Output Structure

Reports are saved in timestamped directories:

```
reports/report_YYYY-MM-DD_HH-MM-SS/
├── index.html          # Main HTML report
├── results.json        # JSON results data
├── charts/             # Generated visualizations
│   ├── baseline_throughput_timeseries.png
│   ├── scalability_light_prb_utilization.png
│   ├── comparison_downlink_throughput_boxplot.png
│   └── ...
└── data/               # Collected data per scenario
    ├── baseline/
    │   ├── kpi_metrics.csv
    │   ├── drift_events.csv
    │   └── ...
    └── scalability_light/
        └── ...
```

## Metrics Collected

### KPI Metrics
- **Throughput**: DL/UL throughput (kbps)
- **PRB Utilization**: PRB allocation DL/UL
- **Signal Quality**: RSRP (dBm)
- **UE Count**: Active UE count timeline

### Drift Detection
- Drift event count and types
- Detection latency
- Drift rate statistics

### RIC Actions
- Action count by type
- Success rate
- Dry-run ratio
- Actions per drift type

### Fairness Metrics
- Jain's Fairness Index (JFI) statistics
- Per-UE fairness scores
- Compliance rate against threshold

## Configuration

Edit `reporting/config.yaml` to customize:

- Test scenario parameters (duration, UE counts, traffic patterns)
- Data collection settings
- Metric thresholds
- Report output settings
- Chart styling

## Architecture

### Components

- **report_generator.py**: Main orchestrator
- **scenario_executor.py**: Test scenario execution
- **data_collector.py**: Data collection from CSV/logs
- **metrics_analyzer.py**: Statistical analysis
- **visualization.py**: Chart generation
- **utils.py**: Helper utilities

### Workflow

1. **Scenario Execution**: Start testbed → Configure scenario → Collect data
2. **Data Collection**: Read CSV files within scenario time range
3. **Analysis**: Calculate statistics, detect patterns
4. **Visualization**: Generate charts and graphs
5. **Report Generation**: Compile HTML report with all results

## Troubleshooting

### Dependencies Not Installing

```bash
# Manual installation
pip3 install --user pandas numpy matplotlib plotly jinja2 pyyaml seaborn scipy
```

### Testbed Won't Start

- Ensure no other instances running: `./stop.sh`
- Check logs: `tail -f Next_Generation_Node_B/logs/gnb_stdout.txt`
- Verify system requirements met

### No Data Collected

- Check KPI metrics file exists: `RAN_Intelligent_Controllers/Flexible-RIC/logs/KPI_Metrics.csv`
- Ensure xApp is running during test
- Verify time range is correct

### Charts Not Generating

- Check matplotlib backend: `python3 -c "import matplotlib; print(matplotlib.get_backend())"`
- Ensure write permissions in charts/ directory
- Check log file: `reporting/report_generation.log`

## Customization

### Adding New Scenarios

Edit `reporting/config.yaml`:

```yaml
scenarios:
  my_custom_scenario:
    name: "My Custom Test"
    description: "Description of test"
    duration: 300  # seconds
    num_ues: 3
    traffic_enabled: true
    drift_detector_enabled: true
```

### Modifying Metrics

Edit `metrics_analyzer.py` to add custom metric calculations:

```python
def analyze_custom_metric(self, df: pd.DataFrame):
    # Your analysis code
    pass
```

### Custom Visualizations

Add to `visualization.py`:

```python
def plot_custom_chart(self, df, scenario_name):
    # Your plotting code
    pass
```

## Performance Considerations

- **Duration**: Full test suite takes ~1-2 hours
- **Disk Space**: Each report ~50-100 MB depending on test duration
- **Memory**: ~2-4 GB RAM required during execution
- **CPU**: Multi-core recommended for faster chart generation

## Safety Features

- **Graceful Cleanup**: Ctrl+C triggers proper testbed shutdown
- **Process Tracking**: All spawned processes tracked and cleaned up
- **Error Recovery**: Continues to next scenario on failure
- **Data Archival**: Original CSV files preserved

## Tips

- Run during off-peak hours for consistent results
- Disable unnecessary system services during testing  
- Monitor system resources (CPU, memory, disk)
- Review log files if scenarios fail
- Compare reports over time to track trends

## Support

For issues or questions:
- Check log file: `reporting/report_generation.log`
- Review testbed logs in `logs/` directories
- Refer to main README in project root

## License

Part of the O-RAN Testbed Automation Project
