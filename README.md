# O-RAN Testbed Automation

[![License](https://img.shields.io/badge/License-NIST_Public_Domain-blue.svg)](#license--nist-disclaimer)

An advanced, fully automated, and deployable Open Radio Access Network (O-RAN) testbed environment. This repository provides a comprehensive end-to-end 5G ecosystem, integrating a containerized 5G Core Network, a gNodeB (gNB), 5G User Equipment (UE), and a Flexible RAN Intelligent Controller (FlexRIC). 

Designed for rigorous networking research and performance evaluation, the platform features real-time Key Performance Indicator (KPI) monitoring, machine learning-driven drift and anomaly detection, and an automated scenario-based performance reporting engine.

---

## 🏗️ Architecture & Core Components

This deployment constitutes a rigorous, end-to-end 5G O-RAN architecture consisting of the following core components:

- **5G Core Network (5GC)**: Powered by Open5GS [\[1\]][open5gs-core] and orchestrated via containerized Docker deployments.
- **Radio Access Network (RAN)**: Incorporates OpenAirInterface (OAI) [\[2\]][oai-ue-gnb] for both the gNodeB and the User Equipment, compiled with full E2 Agent support.
- **RAN Intelligent Controller (RIC)**: Built using the Mosaic5G FlexRIC [\[3\]][mosaic-flexric] platform to provide near-Real-Time (near-RT) RIC capabilities and facilitate custom xApp integration.
- **Real-Time Telemetry & Monitoring**: Employs an E2SM-KPM xApp coupled with a custom Python HTTP server and Grafana dashboards. This enables live, granular visualization of connected UEs, Physical Resource Block (PRB) allocation, Downlink/Uplink throughput, and Reference Signal Received Power (RSRP).
- **Machine Learning Drift Detection xApp**: An advanced analytics pipeline leveraging Isolation Forest, Moving Average, and Long Short-Term Memory (LSTM) models to identify network anomalies and detect traffic pattern drifts in real-time.
- **Automated Performance Reporting Engine**: A Python-based framework developed to automate complex multi-scenario execution (e.g., system baselining, dynamic UE scaling, traffic burst simulations, and fairness monitoring), producing comprehensive, data-rich HTML reports.

---

## ⚙️ Prerequisites & System Requirements

To ensure a stable deployment, the following hardware and software requirements must be met:

- **Operating System**: Linux (Extensively validated on Ubuntu LTS distributions).
- **Hardware Architecture**: ~8GB RAM and a multi-core CPU. 
  - *Critical Constraint*: **AVX2 instruction set support is strictly required.** (If deploying within a Virtual Machine, host hardware virtualization like VT-x/AMD-V must be enabled and passed through).
- **Software Dependencies**: 
  - Docker & Docker Compose
  - Python 3.12+ (Requires `python3-venv` and `python3-full`)
  - CMake and standard C/C++ essential build tools.

---

## 🚀 Quick Start & Usage

### 1. Build & Installation
Execute the provided installation scripts to compile and instantiate all testbed components:

```bash
./full_install.sh
```

Generate the mandatory configuration files for each network entity:

```bash
./generate_configurations.sh
```

### 2. Python Environment Initialization
For the analytic components (Performance Reporting and Drift Detection), initialize the isolated Python virtual environments:

```bash
./setup_reporting.sh
```

### 3. System Execution
Launch the complete testbed environment, including the 5G Core, FlexRIC, gNodeB, UE, and the live Grafana monitoring dashboard:

```bash
./run_with_grafana_dashboard.sh
```
> **Note:** To dynamically provision additional UEs during runtime, execute:  
> `./User_Equipment/run_multiple_ues.sh <num_ues>`

### 4. Automated Performance Reporting
Trigger the automated testing suite to generate professional performance reports across predefined network scenarios (e.g., Baseline, Scalability, Drift, and Fairness):

```bash
./generate_performance_report.sh
```

### 5. Graceful Termination
Safely terminate and tear down all testbed components and network namespaces:

```bash
./stop.sh
```

---

## 📡 Advanced Configurations & Scenarios

### Handover Scenario Automation
The repository includes a highly automated handover simulation based on the official OpenAirInterface parameters [\[4\]][oai-handover]. 
- Execute `run_handover_scenario.sh` to construct an environment comprising one Centralized Unit (CU) and two Distributed Units (DUs).
- A handover event for a specific UE can be manually triggered via the CU telnet console: `ci trigger_f1_ho 1`.

---

## 📚 Documentation Directory

For comprehensive operational guidelines, architectural deep-dives, and troubleshooting, please refer to the extensive secondary documentation provided within the repository:

- 📖 [**EXECUTION_GUIDE.md**](./EXECUTION_GUIDE.md): In-depth walkthrough on testbed execution, traffic generation, log management, and component interaction.
- ⚙️ [**INSTALLATION.md**](./INSTALLATION.md): Detailed installation roadmap, dependency handling, and Python environment isolation strategies.
- 🤖 [**DRIFT_DETECTION_INTEGRATION_SUMMARY.md**](./DRIFT_DETECTION_INTEGRATION_SUMMARY.md): Complete overview of the Machine Learning-driven Anomaly Detection xApp.
- 📊 [**REPORTING_SYSTEM_SUMMARY.md**](./REPORTING_SYSTEM_SUMMARY.md): Comprehensive breakdown of the automated performance testing parameters, fairness algorithms, and HTML report generation.

---

## 🔗 References

1. Open Source implementation for 5G Core and EPC. Open5GS. [https://github.com/open5gs/open5gs][open5gs-core]
2. Openairinterface 5G Wireless Implementation. OpenAirInterface. [https://gitlab.eurecom.fr/oai/openairinterface5g][oai-ue-gnb]
3. Flexible RAN Intelligent Controller (FlexRIC) and E2 Agent. Mosaic5G. [https://gitlab.eurecom.fr/mosaic5g/flexric][mosaic-flexric]
4. OpenAirInterface Handover Tutorial. OpenAirInterface. [https://gitlab.eurecom.fr/oai/openairinterface5g/-/blob/develop/doc/handover-tutorial.md][oai-handover]

[open5gs-core]: https://github.com/open5gs/open5gs
[oai-ue-gnb]: https://gitlab.eurecom.fr/oai/openairinterface5g
[mosaic-flexric]: https://gitlab.eurecom.fr/mosaic5g/flexric
[oai-handover]: https://gitlab.eurecom.fr/oai/openairinterface5g/-/blob/develop/doc/handover-tutorial.md

---

## ⚖️ License & NIST Disclaimer

This software was developed by employees of the National Institute of Standards and Technology (NIST), an agency of the Federal Government. 

**NIST Disclaimer:**
NIST-developed software is provided by NIST as a public service. You may use, copy and distribute copies of the software in any medium, provided that you keep intact this entire notice. You may improve, modify and create derivative works of the software or any portion of the software, and you may copy and distribute such modifications or works. Modified works should carry a notice stating that you changed the software and should note the date and nature of any such change. Please explicitly acknowledge the National Institute of Standards and Technology as the source of the software.

NIST-developed software is expressly provided "AS IS." NIST MAKES NO WARRANTY OF ANY KIND, EXPRESS, IMPLIED, IN FACT OR ARISING BY OPERATION OF LAW, INCLUDING, WITHOUT LIMITATION, THE IMPLIED WARRANTY OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, NON-INFRINGEMENT, AND DATA ACCURACY. NIST NEITHER REPRESENTS NOR WARRANTS THAT THE OPERATION OF THE SOFTWARE WILL BE UNINTERRUPTED OR ERROR-FREE, OR THAT ANY DEFECTS WILL BE CORRECTED. NIST DOES NOT WARRANT OR MAKE ANY REPRESENTATIONS REGARDING THE USE OF THE SOFTWARE OR THE RESULTS THEREOF, INCLUDING BUT NOT LIMITED TO THE CORRECTNESS, ACCURACY, RELIABILITY, OR USEFULNESS OF THE SOFTWARE.

You are solely responsible for determining the appropriateness of using and distributing the software and you assume all risks associated with its use, including but not limited to the risks and costs of program errors, compliance with applicable laws, damage to or loss of data, programs or equipment, and the unavailability or interruption of operation. This software is not intended to be used in any situation where a failure could cause risk of injury or damage to property. The software developed by NIST employees is not subject to copyright protection within the United States.