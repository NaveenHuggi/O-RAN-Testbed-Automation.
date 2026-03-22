#!/usr/bin/env python3
"""
Scenario Executor for O-RAN Testbed Performance Reports
Automates execution of different test scenarios
"""

import os
import sys
import time
import signal
import subprocess
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List

from utils import wait_for_file


class ScenarioExecutor:
    """Execute test scenarios on the O-RAN testbed"""
    
    def __init__(self, config: Dict[str, Any], logger: logging.Logger):
        """Initialize scenario executor"""
        self.config = config
        self.logger = logger
        self.testbed_root = Path(config['system']['testbed_root'])
        self.system_config = config['system']
        
        # Track running processes
        self.processes = {}
        self.current_scenario = None
        
    def run_command(
        self,
        command: str,
        cwd: Optional[str] = None,
        background: bool = False,
        shell: bool = True
    ) -> Optional[subprocess.Popen]:
        """Execute a shell command"""
        work_dir = cwd if cwd else str(self.testbed_root)
        
        self.logger.info(f"Running command: {command}")
        self.logger.debug(f"Working directory: {work_dir}")
        
        try:
            if background:
                process = subprocess.Popen(
                    command,
                    shell=shell,
                    cwd=work_dir,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    preexec_fn=os.setsid if sys.platform != 'win32' else None
                )
                return process
            else:
                result = subprocess.run(
                    command,
                    shell=shell,
                    cwd=work_dir,
                    capture_output=True,
                    text=True,
                    timeout=300
                )
                if result.returncode != 0:
                    self.logger.warning(f"Command failed with return code {result.returncode}")
                    self.logger.debug(f"stderr: {result.stderr}")
                return None
        
        except Exception as e:
            self.logger.error(f"Error running command: {str(e)}")
            return None
    
    def start_testbed(self, wait_time: int = 90) -> bool:
        """Start the basic testbed (core, RIC, gNB, 1 UE)"""
        self.logger.info("=" * 60)
        self.logger.info("Starting O-RAN Testbed...")
        self.logger.info("=" * 60)
        
        # Start in background
        run_script = self.testbed_root / self.system_config['run_script']
        
        process = self.run_command(
            str(run_script),
            background=True
        )
        
        if process is None:
            self.logger.error("Failed to start testbed")
            return False
        
        self.processes['testbed'] = process
        
        # Wait for testbed to be ready
        self.logger.info(f"Waiting {wait_time} seconds for testbed to initialize...")
        time.sleep(wait_time)
        
        # Check if KPI metrics file is being created
        kpi_path = self.testbed_root / self.config['data_collection']['kpi_metrics_path']
        if wait_for_file(str(kpi_path), timeout=60, logger=self.logger):
            self.logger.info("✓ Testbed started successfully")
            return True
        else:
            self.logger.warning("⚠ Testbed started but KPI metrics not detected")
            return True  # Continue anyway
    
    def stop_testbed(self):
        """Stop the testbed"""
        self.logger.info("Stopping testbed...")
        
        # Send SIGTERM to main process
        if 'testbed' in self.processes:
            try:
                os.killpg(os.getpgid(self.processes['testbed'].pid), signal.SIGTERM)
                self.processes['testbed'].wait(timeout=30)
            except Exception as e:
                self.logger.warning(f"Error stopping testbed: {str(e)}")
        
        # Run stop script to ensure cleanup
        stop_script = self.testbed_root / self.system_config['stop_script']
        self.run_command(str(stop_script))
        
        time.sleep(10)  # Wait for cleanup
        self.logger.info("✓ Testbed stopped")
    
    def start_additional_ues(self, num_ues: int, wait_time: int = 30) -> bool:
        """Start additional UEs"""
        if num_ues <= 1:
            return True  # Already have 1 UE from testbed start
        
        self.logger.info(f"Starting {num_ues} UEs...")
        
        ue_script = self.testbed_root / self.system_config['ue_run_script']
        command = f"{ue_script} {num_ues}"
        
        self.run_command(command)
        
        self.logger.info(f"Waiting {wait_time} seconds for UEs to connect...")
        time.sleep(wait_time)
        
        self.logger.info(f"✓ {num_ues} UEs started")
        return True
    
    def start_traffic_generation(self, traffic_type: str = "variable") -> Optional[subprocess.Popen]:
        """Start traffic generation"""
        self.logger.info(f"Starting {traffic_type} traffic generation...")
        
        traffic_script = self.testbed_root / self.system_config['traffic_script']
        
        process = self.run_command(
            str(traffic_script),
            background=True
        )
        
        if process:
            self.processes['traffic'] = process
            time.sleep(5)  # Let traffic start
            self.logger.info("✓ Traffic generation started")
        
        return process
    
    def stop_traffic_generation(self):
        """Stop traffic generation"""
        if 'traffic' in self.processes:
            self.logger.info("Stopping traffic generation...")
            try:
                os.killpg(os.getpgid(self.processes['traffic'].pid), signal.SIGTERM)
                self.processes['traffic'].wait(timeout=10)
            except Exception as e:
                self.logger.warning(f"Error stopping traffic: {str(e)}")
            
            del self.processes['traffic']
            time.sleep(2)
            self.logger.info("✓ Traffic stopped")
    
    def start_drift_detector(self) -> Optional[subprocess.Popen]:
        """Start drift detection xApp"""
        self.logger.info("Starting drift detector...")
        
        drift_script = self.testbed_root / self.system_config['drift_detector_script']
        
        if not drift_script.exists():
            self.logger.warning(f"Drift detector script not found: {drift_script}")
            return None
        
        process = self.run_command(
            str(drift_script),
            background=True,
            cwd=str(drift_script.parent)
        )
        
        if process:
            self.processes['drift_detector'] = process
            time.sleep(5)
            self.logger.info("✓ Drift detector started")
        
        return process
    
    def stop_drift_detector(self):
        """Stop drift detector"""
        if 'drift_detector' in self.processes:
            self.logger.info("Stopping drift detector...")
            try:
                os.killpg(os.getpgid(self.processes['drift_detector'].pid), signal.SIGTERM)
                self.processes['drift_detector'].wait(timeout=10)
            except Exception as e:
                self.logger.warning(f"Error stopping drift detector: {str(e)}")
            
            del self.processes['drift_detector']
            self.logger.info("✓ Drift detector stopped")
    
    def start_jfi_monitor(self) -> Optional[subprocess.Popen]:
        """Start JFI monitor"""
        self.logger.info("Starting JFI monitor...")
        
        jfi_script = self.testbed_root / self.system_config['jfi_monitor_script']
        
        if not jfi_script.exists():
            self.logger.warning(f"JFI monitor script not found: {jfi_script}")
            return None
        
        process = self.run_command(
            str(jfi_script),
            background=True,
            cwd=str(jfi_script.parent)
        )
        
        if process:
            self.processes['jfi_monitor'] = process
            time.sleep(5)
            self.logger.info("✓ JFI monitor started")
        
        return process
    
    def stop_jfi_monitor(self):
        """Stop JFI monitor"""
        if 'jfi_monitor' in self.processes:
            self.logger.info("Stopping JFI monitor...")
            try:
                os.killpg(os.getpgid(self.processes['jfi_monitor'].pid), signal.SIGTERM)
                self.processes['jfi_monitor'].wait(timeout=10)
            except Exception as e:
                self.logger.warning(f"Error stopping JFI monitor: {str(e)}")
            
            del self.processes['jfi_monitor']
            self.logger.info("✓ JFI monitor stopped")
    
    def cleanup_all_processes(self):
        """Stop all running processes"""
        self.logger.info("Cleaning up all processes...")
        
        self.stop_traffic_generation()
        self.stop_drift_detector()
        self.stop_jfi_monitor()
        self.stop_testbed()
        
        self.processes = {}
    
    def execute_scenario(self, scenario_name: str, scenario_config: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a single test scenario"""
        self.current_scenario = scenario_name
        
        self.logger.info("=" * 60)
        self.logger.info(f"EXECUTING SCENARIO: {scenario_name}")
        self.logger.info(f"Description: {scenario_config.get('description', 'N/A')}")
        self.logger.info(f"Duration: {scenario_config.get('duration', 0)} seconds")
        self.logger.info("=" * 60)
        
        start_time = datetime.now()
        
        try:
            # Start testbed if not running
            if 'testbed' not in self.processes:
                if not self.start_testbed():
                    return {'success': False, 'error': 'Failed to start testbed'}
            
            # Start additional UEs if needed
            num_ues = scenario_config.get('num_ues', 1)
            if num_ues > 1:
                self.start_additional_ues(num_ues)
            
            # Start traffic if enabled
            if scenario_config.get('traffic_enabled', False):
                traffic_type = scenario_config.get('traffic_type', 'variable')
                self.start_traffic_generation(traffic_type)
            
            # Start drift detector if enabled
            if scenario_config.get('drift_detector_enabled', False):
                self.start_drift_detector()
            
            # Start JFI monitor if enabled
            if scenario_config.get('jfi_monitor_enabled', False):
                self.start_jfi_monitor()
            
            # Wait for scenario duration
            duration = scenario_config.get('duration', 180)
            self.logger.info(f"Running scenario for {duration} seconds...")
            
            # Progress updates every 30 seconds
            elapsed = 0
            while elapsed < duration:
                sleep_time = min(30, duration - elapsed)
                time.sleep(sleep_time)
                elapsed += sleep_time
                if elapsed < duration:
                    self.logger.info(f"  Progress: {elapsed}/{duration} seconds ({elapsed/duration*100:.1f}%)")
            
            end_time = datetime.now()
            
            self.logger.info(f"✓ Scenario '{scenario_name}' completed successfully")
            
            return {
                'success': True,
                'scenario_name': scenario_name,
                'start_time': start_time,
                'end_time': end_time,
                'duration': (end_time - start_time).total_seconds(),
                'config': scenario_config
            }
        
        except Exception as e:
            self.logger.error(f"Error executing scenario '{scenario_name}': {str(e)}")
            return {
                'success': False,
                'scenario_name': scenario_name,
                'error': str(e)
            }
        
        finally:
            # Cleanup scenario-specific processes
            self.stop_traffic_generation()
            self.stop_drift_detector()
            self.stop_jfi_monitor()
            
            # Allow brief cooldown between scenarios
            self.logger.info("Cooldown period (10 seconds)...")
            time.sleep(10)


if __name__ == '__main__':
    # Test scenario executor
    import yaml
    
    with open('config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    logger = logging.getLogger(__name__)
    logging.basicConfig(level=logging.INFO)
    
    executor = ScenarioExecutor(config, logger)
    print("Scenario executor initialized successfully")
