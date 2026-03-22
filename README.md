# O-RAN Testbed Automation

An automated, deployable, and fully monitored Open RAN (O-RAN) testbed environment. This repository integrates a 5G Core Network, gNodeB, 5G User Equipment (UE), and a Flexible RAN Intelligent Controller (FlexRIC), along with advanced real-time monitoring, machine learning-driven drift detection, and automated performance reporting.

## Architecture & Core Components

This deployment represents a comprehensive end-to-end 5G O-RAN system:
- **5G Core Network**: Open5GS [\[1\]][open5gs-core] (containerized deployment).
- **RAN (gNodeB & UE)**: OpenAirInterface (OAI) [\[2\]][oai-ue-gnb] compiled with E2 Agent support.
- **RIC**: Mosaic5G FlexRIC [\[3\]][mosaic-flexric] providing near-RT RIC capabilities and custom xApps.
- **Real-Time Monitoring**: KPM monitoring xApp coupled with a Python HTTP server and Grafana dashboards for live visualization of UEs, PRB allocation, throughput, and RSRP.
- **Drift Detection xApp**: Machine Learning pipeline (utilizing Isolation Forest, Moving Average, and LSTM models) for detecting network anomalies and traffic pattern drifts in real-time.
- **Automated Performance Reporting**: Python-based reporting engine (in the `reporting/` directory) to execute multi-scenario tests (e.g., baseline, varying UE loads, traffic bursts, fairness monitoring) and generate comprehensive HTML reports.

## Prerequisites

- **OS**: Linux (tested heavily on Ubuntu environments)
- **Hardware**: ~8GB RAM, multi-core CPU. **AVX2 instruction set support is required** (If using a VM, ensure VT-x/AMD-V is enabled).
- **Software Dependencies**: Docker, Docker Compose, Python 3.12+ (with `python3-venv` and `python3-full`), CMake, and essential build tools.

## Quick Start & Usage

### 1. Installation
Use the provided scripts to build and install the testbed components:
```bash
./full_install.sh
```
To generate necessary configuration files for each component:
```bash
./generate_configurations.sh
```

### 2. Python Environment Setup
For the reporting and drift detection components, initialize the isolated Python virtual environments:
```bash
./setup_reporting.sh
```

### 3. Execution
Start the entire testbed, including the 5G Core, FlexRIC, gNodeB, UE, and the Grafana dashboard for live monitoring:
```bash
./run_with_grafana_dashboard.sh
```
*(Note: To add more UEs dynamically, use `./User_Equipment/run_multiple_ues.sh <num_ues>`)*

### 4. Automated Reporting
Generate professional performance reports covering predefined scenarios (Baseline, Scalability, Drift, Fairness):
```bash
./generate_performance_report.sh
```

### 5. Stopping the Testbed
Terminate all testbed components cleanly:
```bash
./stop.sh
```

**For more detailed usage, traffic generation, log viewing, and component configuration, please refer to the [EXECUTION_GUIDE.md](EXECUTION_GUIDE.md).**

## Handover Scenario

The script `run_handover_scenario.sh`, based on the handover tutorial [\[4\]][oai-handover], automates the setup of a handover scenario with two DUs (Distributed Units) and one CU (Centralized Unit).
- Trigger a handover for UE 1 in a round robin manner from the current DU to the next using the telnet CU console: `ci trigger_f1_ho 1`

## Documentation Overview

To help you navigate, this repository contains detailed documentation across various components:
- `EXECUTION_GUIDE.md` - Comprehensive guide on running scenarios and interacting with the testbed.
- `INSTALLATION.md` - Details regarding Python environment setups and requirements.
- `DRIFT_DETECTION_INTEGRATION_SUMMARY.md` - Overview of the ML drift detection xApp setup and logs.
- `REPORTING_SYSTEM_SUMMARY.md` - Detail on the 8 pre-configured test scenarios and the HTML report generator.

---

## References

1. Open Source implementation for 5G Core and EPC. Open5GS. [https://github.com/open5gs/open5gs][open5gs-core]
2. Openairinterface 5G Wireless Implementation. OpenAirInterface. [https://gitlab.eurecom.fr/oai/openairinterface5g][oai-ue-gnb]
3. Flexible RAN Intelligent Controller (FlexRIC) and E2 Agent. Mosaic5G. [https://gitlab.eurecom.fr/mosaic5g/flexric][mosaic-flexric]
4. OpenAirInterface Handover Tutorial. OpenAirInterface. [https://gitlab.eurecom.fr/oai/openairinterface5g/-/blob/develop/doc/handover-tutorial.md][oai-handover]

[open5gs-core]: https://github.com/open5gs/open5gs
[oai-ue-gnb]: https://gitlab.eurecom.fr/oai/openairinterface5g
[mosaic-flexric]: https://gitlab.eurecom.fr/mosaic5g/flexric
[oai-handover]: https://gitlab.eurecom.fr/oai/openairinterface5g/-/blob/develop/doc/handover-tutorial.md

---

## License & NIST Disclaimer

This software was developed by employees of the National Institute of Standards and Technology (NIST), an agency of the Federal Government. 

**NIST Disclaimer:**
NIST-developed software is provided by NIST as a public service. You may use, copy and distribute copies of the software in any medium, provided that you keep intact this entire notice. You may improve, modify and create derivative works of the software or any portion of the software, and you may copy and distribute such modifications or works. Modified works should carry a notice stating that you changed the software and should note the date and nature of any such change. Please explicitly acknowledge the National Institute of Standards and Technology as the source of the software.

NIST-developed software is expressly provided "AS IS." NIST MAKES NO WARRANTY OF ANY KIND, EXPRESS, IMPLIED, IN FACT OR ARISING BY OPERATION OF LAW, INCLUDING, WITHOUT LIMITATION, THE IMPLIED WARRANTY OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, NON-INFRINGEMENT, AND DATA ACCURACY. NIST NEITHER REPRESENTS NOR WARRANTS THAT THE OPERATION OF THE SOFTWARE WILL BE UNINTERRUPTED OR ERROR-FREE, OR THAT ANY DEFECTS WILL BE CORRECTED. NIST DOES NOT WARRANT OR MAKE ANY REPRESENTATIONS REGARDING THE USE OF THE SOFTWARE OR THE RESULTS THEREOF, INCLUDING BUT NOT LIMITED TO THE CORRECTNESS, ACCURACY, RELIABILITY, OR USEFULNESS OF THE SOFTWARE.

You are solely responsible for determining the appropriateness of using and distributing the software and you assume all risks associated with its use, including but not limited to the risks and costs of program errors, compliance with applicable laws, damage to or loss of data, programs or equipment, and the unavailability or interruption of operation. This software is not intended to be used in any situation where a failure could cause risk of injury or damage to property. The software developed by NIST employees is not subject to copyright protection within the United States.