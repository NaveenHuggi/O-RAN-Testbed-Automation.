# O-RAN Testbed Performance Report Generator - Installation

## Quick Setup (Python 3.12+ with PEP 668)

Your system uses Python 3.12 which requires a virtual environment. Follow these steps:

### 1. Install python3-venv (if not already installed)

```bash
sudo apt-get install python3-venv python3-full
```

### 2. Run the setup script

```bash
cd /home/open5gs/O-RAN-Testbed-Automation/OpenAirInterface_Testbed
./setup_reporting.sh
```

This will:
- Create a virtual environment in `reporting/.venv`
- Install all required Python packages
- Mark the installation as complete

### 3. Verify the setup

```bash
./test_reporting_setup.sh
```

You should see all tests pass with ✓ marks.

### 4. Generate your first report

```bash
# Quick test (5 minutes)
./generate_performance_report.sh --scenarios baseline

# Or full test suite (1-2 hours)
./generate_performance_report.sh
```

## What Changed

The system now uses a **Python virtual environment** instead of installing packages globally. This avoids the "externally-managed-environment" error you encountered.

**Benefits:**
- ✅ No system-wide package conflicts
- ✅ Clean, isolated Python environment  
- ✅ Compliant with PEP 668
- ✅ Easy to remove (just delete `reporting/.venv/`)

## Scripts Created

- **`setup_reporting.sh`** - One-time setup (creates venv, installs packages)
- **`test_reporting_setup.sh`** - Validates the installation
- **`generate_performance_report.sh`** - Main script (updated to use venv)

## Troubleshooting

### Error: "python3-venv not found"

```bash
sudo apt-get install python3-venv python3-full
```

### Want to start fresh?

```bash
rm -rf reporting/.venv
./setup_reporting.sh
```

### Old installation attempts

If you previously tried `pip3 install --user`, those packages won't interfere with the virtual environment.

## Alternative: Use --break-system-packages (NOT RECOMMENDED)

If you prefer not to use a virtual environment (not recommended):

```bash
pip3 install --break-system-packages -r reporting/requirements.txt
```

**Warning**: This can break your system Python installation. Use the virtual environment approach instead.
