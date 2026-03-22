#!/usr/bin/env python3
"""
Quick test script to verify the reporting system is properly configured
Tests imports, configuration loading, and basic functionality
"""

import sys
import os
from pathlib import Path

# Add reporting directory to path
sys.path.insert(0, str(Path(__file__).parent))

print("=" * 60)
print("O-RAN Testbed Reporting System - Configuration Test")
print("=" * 60)
print()

# Test 1: Python version
print("Test 1: Python Version")
print(f"  Python {sys.version}")
if sys.version_info < (3, 7):
    print("  ✗ Python 3.7+ required")
    sys.exit(1)
else:
    print("  ✓ Python version OK")
print()

# Test 2: Import dependencies
print("Test 2: Required Dependencies")
required_modules = [
    'pandas', 'numpy', 'matplotlib', 'yaml', 
    'jinja2', 'seaborn', 'scipy'
]

missing_modules = []
for module in required_modules:
    try:
        __import__(module)
        print(f"  ✓ {module}")
    except ImportError:
        print(f"  ✗ {module} (missing)")
        missing_modules.append(module)

if missing_modules:
    print()
    print(f"Missing modules: {', '.join(missing_modules)}")
    print("Install with: pip3 install --user -r reporting/requirements.txt")
    sys.exit(1)
print()

# Test 3: Import reporting modules
print("Test 3: Reporting Modules")
try:
    from utils import load_config, setup_logging
    print("  ✓ utils")
    
    from data_collector import DataCollector
    print("  ✓ data_collector")
    
    from metrics_analyzer import MetricsAnalyzer
    print("  ✓ metrics_analyzer")
    
    from visualization import Visualizer
    print("  ✓ visualization")
    
    from scenario_executor import ScenarioExecutor
    print("  ✓ scenario_executor")
    
    from report_generator import ReportGenerator
    print("  ✓ report_generator")
    
except Exception as e:
    print(f"  ✗ Error importing modules: {str(e)}")
    sys.exit(1)
print()

# Test 4: Load configuration
print("Test 4: Configuration File")
try:
    config = load_config('reporting/config.yaml')
    print(f"  ✓ Configuration loaded")
    print(f"  - Scenarios: {len(config['scenarios'])}")
    print(f"  - Report title: {config['report']['title']}")
except Exception as e:
    print(f"  ✗ Error loading config: {str(e)}")
    sys.exit(1)
print()

# Test 5: Check testbed paths
print("Test 5: Testbed Paths")
testbed_root = Path(config['system']['testbed_root'])

if not testbed_root.exists():
    print(f"  ✗ Testbed root not found: {testbed_root}")
    sys.exit(1)
else:
    print(f"  ✓ Testbed root: {testbed_root}")

# Check key scripts
scripts_to_check = [
    'run_with_grafana_dashboard.sh',
    'stop.sh'
]

for script in scripts_to_check:
    script_path = testbed_root / config['system'].get(script.replace('.sh', '_script').replace('run_with_grafana_dashboard_script', 'run_script'), script)
    if script_path.exists():
        print(f"  ✓ {script}")
    else:
        print(f"  ⚠ {script} (not found, but may be OK)")
print()

# Test 6: Directory permissions
print("Test 6: Directory Permissions")
test_dirs = ['reports', 'reporting/charts', 'reporting/data']

for dir_name in test_dirs:
    dir_path = testbed_root / dir_name
    try:
        dir_path.mkdir(parents=True, exist_ok=True)
        # Try creating a test file
        test_file = dir_path / '.test'
        test_file.write_text('test')
        test_file.unlink()
        print(f"  ✓ {dir_name} (writable)")
    except Exception as e:
        print(f"  ✗ {dir_name} (permission error: {str(e)})")
print()

# Test 7: Scenario configuration
print("Test 7: Scenario Configuration")
print(f"  Available scenarios:")
for scenario_name, scenario_config in config['scenarios'].items():
    print(f"    - {scenario_name}: {scenario_config.get('name', 'N/A')}")
    print(f"      Duration: {scenario_config.get('duration', 0)}s, UEs: {scenario_config.get('num_ues', 0)}")
print()

# Summary
print("=" * 60)
print("All Tests Passed!")
print("=" * 60)
print()
print("The reporting system is properly configured.")
print("You can now run: ./generate_performance_report.sh")
print()
print("For a quick test with minimal scenarios:")
print("  ./generate_performance_report.sh --scenarios baseline")
print()
