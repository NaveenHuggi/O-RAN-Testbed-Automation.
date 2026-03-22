"""
RIC Control Action Executor
Triggers FlexRIC MAC control messages for drift mitigation

Author: Drift Detection System
Date: 2025-11-23
"""

import subprocess
import logging
import json
from pathlib import Path
from datetime import datetime

# Import MAC control bridge
try:
    from mac_control_bridge import MACControlBridge
    MAC_BRIDGE_AVAILABLE = True
except ImportError:
    MAC_BRIDGE_AVAILABLE = False

class RICControlExecutor:
    """Execute RIC control actions via FlexRIC MAC SM"""
    
    def __init__(self, config, dry_run=False):
        """
        Initialize RIC control executor
        
        Args:
            config: Configuration dictionary
            dry_run: If True, only log actions without executing
        """
        self.config = config
        self.dry_run = dry_run
        self.logger = logging.getLogger('RICControl')
        self.action_log_path = 'logs/ric_actions.csv'
        self.mac_sm_id = config['ric_control']['mac_sm_id']
        
        # Initialize MAC control bridge
        if MAC_BRIDGE_AVAILABLE:
            self.mac_bridge = MACControlBridge(dry_run=dry_run)
            connectivity_ok = self.mac_bridge.test_connectivity()
            if connectivity_ok:
                self.logger.info("✓ MAC Control Bridge initialized")
            else:
                self.logger.warning("⚠ MAC Control Bridge connectivity issue")
        else:
            self.mac_bridge = None
            self.logger.warning("MAC Control Bridge not available - using fallback")
        
        # Ensure log directory exists
        Path(self.action_log_path).parent.mkdir(parents=True, exist_ok=True)
        
        # Initialize action log CSV
        if not Path(self.action_log_path).exists():
            with open(self.action_log_path, 'w') as f:
                f.write('Time (UNIX ms),Timestamp,Drift_Type,Action,Parameters,Status,DryRun\n')
    
    def log_action(self, drift_type, action_name, parameters, status='EXECUTED'):
        """Log RIC action to CSV"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        unix_ms = int(datetime.now().timestamp() * 1000)
        
        with open(self.action_log_path, 'a') as f:
            f.write(f'{unix_ms},{timestamp},{drift_type},{action_name},"{json.dumps(parameters)}",{status},{self.dry_run}\n')
    
    def execute_mac_control(self, action_id, parameters=None):
        """
        Execute MAC control message via FlexRIC
        
        Args:
            action_id: MAC action identifier (or action name string)
            parameters: Optional parameters dict
        
        Returns:
            bool: Success status
        """
        # Map action_id to action name if it's an integer
        action_map = {
            1: 'REDISTRIBUTE_PRBS',
            2: 'INCREASE_FAIRNESS',
            3: 'RECLAIM_UNUSED_PRBS',
            4: 'BOOST_PRB_ALLOCATION',
            5: 'ADJUST_POWER_CONTROL',
            10: 'OPTIMIZE_THROUGHPUT',
            11: 'ADJUST_SCHEDULING_WEIGHTS',
            12: 'RECLAIM_UNUSED_PRBS',
            13: 'OPTIMIZE_MCS',
            20: 'ENFORCE_STRICT_PRB_LIMIT',
            21: 'FORCE_FAIR_SCHEDULING',
            22: 'RESET_TO_BASELINE',
            23: 'EMERGENCY_RESOURCE_REALLOC',
        }
        
        if isinstance(action_id, int):
            action_name = action_map.get(action_id, f'ACTION_{action_id}')
        else:
            action_name = action_id
        
        if self.dry_run:
            self.logger.info(f"[DRY-RUN] MAC Control action {action_name} with params: {parameters}")
            return True
        
        try:
            # Use MAC control bridge if available
            if self.mac_bridge:
                success = self.mac_bridge.send_mac_control(action_name, parameters)
                if success:
                    self.logger.info(f"✓ MAC control executed: {action_name}")
                return success
            else:
                # Fallback: log warning
                self.logger.warning(f"MAC bridge unavailable - cannot execute {action_name}")
                return False
            
        except Exception as e:
            self.logger.error(f"Failed to execute MAC control: {e}")
            return False
    
    def handle_ue_addition_drift(self):
        """
        Handle drift caused by UE addition
        
        Actions:
        - Redistribute PRBs fairly across UEs
        - Increase scheduling fairness
        """
        self.logger.info("Handling UE ADDITION drift")
        
        actions_taken = []
        
        if self.config['ric_control']['actions']['ue_addition']['redistribute_prbs']:
            action = 'REDISTRIBUTE_PRBS'
            params = {'strategy': 'fair_share', 'priority': 'equal'}
            
            if self.execute_mac_control(action_id=1, parameters=params):
                actions_taken.append(action)
                self.log_action('UE_ADDITION', action, params, 'SUCCESS')
        
        if self.config['ric_control']['actions']['ue_addition']['increase_scheduling_fairness']:
            action = 'INCREASE_FAIRNESS'
            params = {'scheduler': 'round_robin', 'weight': 1.0}
            
            if self.execute_mac_control(action_id=2, parameters=params):
                actions_taken.append(action)
                self.log_action('UE_ADDITION', action, params, 'SUCCESS')
        
        return actions_taken
    
    def handle_ue_loss_drift(self):
        """
        Handle drift caused by UE disconnection
        
        Actions:
        - Reclaim freed PRBs
        - Redistribute to remaining UEs
        """
        self.logger.info("Handling UE LOSS drift")
        
        actions_taken = []
        
        if self.config['ric_control']['actions']['ue_loss']['reclaim_prbs']:
            action = 'RECLAIM_PRBS'
            params = {'redistribute': True, 'optimization': 'throughput'}
            
            if self.execute_mac_control(action_id=3, parameters=params):
                actions_taken.append(action)
                self.log_action('UE_LOSS', action, params, 'SUCCESS')
        
        return actions_taken
    
    def handle_high_traffic_drift(self):
        """
        Handle drift caused by traffic surge
        
        Actions:
        - Boost PRB allocation
        - Adjust scheduling priority
        """
        self.logger.info("Handling HIGH TRAFFIC drift")
        
        actions_taken = []
        
        boost_percentage = self.config['ric_control']['actions']['high_traffic']['boost_prb_allocation']
        
        action = 'BOOST_PRB_ALLOCATION'
        params = {'increase_percent': boost_percentage, 'temporary': True}
        
        if self.execute_mac_control(action_id=4, parameters=params):
            actions_taken.append(action)
            self.log_action('HIGH_TRAFFIC', action, params, 'SUCCESS')
        
        return actions_taken
    
    def handle_poor_signal_drift(self):
        """
        Handle drift caused by poor RSRP
        
        Actions:
        - Adjust power control
        - Consider handover if available
        """
        self.logger.info("Handling POOR SIGNAL drift")
        
        actions_taken = []
        
        if self.config['ric_control']['actions']['poor_signal']['adjust_power_control']:
            action = 'ADJUST_POWER_CONTROL'
            params = {'increase_power': True, 'step_dB': 2}
            
            if self.execute_mac_control(action_id=5, parameters=params):
                actions_taken.append(action)
                self.log_action('POOR_SIGNAL', action, params, 'SUCCESS')
        
        return actions_taken
    
    def handle_no_drift(self, kpi_sample=None):
        """
        Handle NO DRIFT state - monitoring only, no intervention
        
        Strategy:
        - Log monitoring status
        - No scheduling changes (system is stable)
        """
        if not self.config['ric_control'].get('scheduling_policies', {}).get('no_drift', {}).get('log_status', False):
            return []
        
        self.logger.info("NO DRIFT - System stable, monitoring only")
        
        action = 'MONITOR_ONLY'
        params = {'status': 'stable', 'intervention': 'none'}
        
        self.log_action('NO_DRIFT', action, params, 'MONITORED')
        return ['MONITOR_ONLY']
    
    def handle_gradual_drift(self, kpi_sample=None):
        """
        Handle GRADUAL DRIFT - gentle parameter optimization
        
        Strategy:
        - Adjust PRB allocation (±15%)
        - Optimize scheduling weights  
        - Boost throughput for high-traffic UEs
        - Reclaim unused PRBs
        """
        self.logger.info("GRADUAL DRIFT - Applying parameter optimization")
        
        actions_taken = []
        policy = self.config['ric_control'].get('scheduling_policies', {}).get('gradual_drift', {})
        
        # 1. Optimize throughput
        if policy.get('optimize_throughput', False):
            action = 'OPTIMIZE_THROUGHPUT'
            params = {
                'prb_boost_percent': policy.get('prb_adjustment_percent', 15),
                'target': 'high_traffic_ues',
                'temporary': True
            }
            
            if self.execute_mac_control(action_id=10, parameters=params):
                actions_taken.append(action)
                self.log_action('GRADUAL_DRIFT', action, params, 'SUCCESS')
        
        # 2. Adjust scheduling weights
        if policy.get('scheduling_weight_delta', 0) > 0:
            action = 'ADJUST_SCHEDULING_WEIGHTS'
            params = {
                'delta': policy.get('scheduling_weight_delta', 0.2),
                'strategy': 'balanced'
            }
            
            if self.execute_mac_control(action_id=11, parameters=params):
                actions_taken.append(action)
                self.log_action('GRADUAL_DRIFT', action, params, 'SUCCESS')
        
        # 3. Optimize PRB efficiency  
        if policy.get('optimize_prb_efficiency', False):
            action = 'RECLAIM_UNUSED_PRBS'
            params = {'redistribute': True, 'threshold': 'low_utilization'}
            
            if self.execute_mac_control(action_id=12, parameters=params):
                actions_taken.append(action)
                self.log_action('GRADUAL_DRIFT', action, params, 'SUCCESS')
        
        # 4. MCS adjustment
        if policy.get('mcs_adjustment', False):
            action = 'OPTIMIZE_MCS'
            params = {'adapt_to_channel_quality': True}
            
            if self.execute_mac_control(action_id=13, parameters=params):
                actions_taken.append(action)
                self.log_action('GRADUAL_DRIFT', action, params, 'SUCCESS')
        
        return actions_taken
    
    def handle_sudden_drift(self, kpi_sample=None, trigger_retrain_callback=None):
        """
        Handle SUDDEN DRIFT - strict enforcement + model retrain
        
        Strategy:
        - Enforce strict PRB limits per UE
        - Force fair scheduling across all UEs
        - Reset to baseline parameters
        - Trigger ML model retraining
        - Emergency resource reallocation
        
        Args:
            kpi_sample: Current KPI sample for context
            trigger_retrain_callback: Function to call for model retraining
        """
        self.logger.error("SUDDEN DRIFT - Enforcing strict scheduling policy")
        
        actions_taken = []
        policy = self.config['ric_control'].get('scheduling_policies', {}).get('sudden_drift', {})
        
        # 1. Trigger model retraining
        if policy.get('trigger_retrain', False):
            action = 'TRIGGER_MODEL_RETRAIN'
            params = {'reason': 'sudden_drift', 'immediate': True}
            
            # Call retrain callback if provided
            if trigger_retrain_callback:
                try:
                    trigger_retrain_callback()
                    self.logger.info("✓ Model retraining initiated")
                except Exception as e:
                    self.logger.error(f"Model retraining failed: {e}")
            
            actions_taken.append(action)
            self.log_action('SUDDEN_DRIFT', action, params, 'INITIATED')
        
        # 2. Enforce strict PRB limits
        action = 'ENFORCE_STRICT_PRB_LIMIT'
        params = {
            'max_prb_per_ue': policy.get('strict_prb_limit', 50),
            'enforce_hard_cap': True
        }
        
        if self.execute_mac_control(action_id=20, parameters=params):
            actions_taken.append(action)
            self.log_action('SUDDEN_DRIFT', action, params, 'SUCCESS')
        
        # 3. Force fairness
        if policy.get('force_fairness', False):
            action = 'FORCE_FAIR_SCHEDULING'
            params = {'strategy': 'round_robin', 'equal_weights': True}
            
            if self.execute_mac_control(action_id=21, parameters=params):
                actions_taken.append(action)
                self.log_action('SUDDEN_DRIFT', action, params, 'SUCCESS')
        
        # 4. Reset to baseline
        if policy.get('reset_to_baseline', False):
            action = 'RESET_TO_BASELINE'
            params = {'restore_defaults': True, 'clear_overrides': True}
            
            if self.execute_mac_control(action_id=22, parameters=params):
                actions_taken.append(action)
                self.log_action('SUDDEN_DRIFT', action, params, 'SUCCESS')
        
        # 5. Emergency reallocation
        if policy.get('emergency_reallocation', False):
            action = 'EMERGENCY_RESOURCE_REALLOC'
            params = {'redistribute_all': True, 'priority': 'fairness'}
            
            if self.execute_mac_control(action_id=23, parameters=params):
                actions_taken.append(action)
                self.log_action('SUDDEN_DRIFT', action, params, 'SUCCESS')
        
        return actions_taken
    
    def handle_gradual_drift_legacy(self):
        """Legacy handler - kept for compatibility"""
        self.logger.info("Handling GRADUAL drift")
        
        # Default to high traffic handling
        return self.handle_high_traffic_drift()
    
    def handle_sudden_drift_legacy(self):
        """
        Handle sudden drift (likely UE addition/removal)
        
        Strategy:
        - Analyze if UE count increased or decreased
        - Apply appropriate mitigation
        """
        self.logger.info("Handling SUDDEN drift")
        
        # Default to UE addition handling
        # In real implementation, we'd check current vs previous UE count
        return self.handle_ue_addition_drift()
    
    
    def trigger_action(self, drift_type, kpi_sample=None, trigger_retrain_callback=None):
        """
        Main entry point to trigger RIC action based on drift type
        
        Args:
            drift_type: Type of detected drift (NO_DRIFT, SUDDEN_DRIFT, GRADUAL_DRIFT, etc.)
            kpi_sample: Current KPI sample for context
            trigger_retrain_callback: Callback function for model retraining
        
        Returns:
            list: Actions taken
        """
        if not self.config['ric_control']['enable']:
            self.logger.debug("RIC control disabled in config")
            return []
        
        self.logger.info(f"Triggering RIC action for drift type: {drift_type}")
        
        # Route to appropriate handler
        handlers = {
            'NO_DRIFT': lambda: self.handle_no_drift(kpi_sample),
            'SUDDEN_DRIFT': lambda: self.handle_sudden_drift(kpi_sample, trigger_retrain_callback),
            'GRADUAL_DRIFT': lambda: self.handle_gradual_drift(kpi_sample),
            'UE_ADDITION': self.handle_ue_addition_drift,
            'UE_LOSS': self.handle_ue_loss_drift,
            'HIGH_TRAFFIC': self.handle_high_traffic_drift,
            'POOR_SIGNAL': self.handle_poor_signal_drift,
            'DRIFT_DETECTED': lambda: self.handle_sudden_drift(kpi_sample, trigger_retrain_callback)  # Default
        }
        
        handler = handlers.get(drift_type, lambda: self.handle_sudden_drift(kpi_sample, trigger_retrain_callback))
        actions = handler()
        
        self.logger.info(f"RIC actions completed: {actions}")
        return actions

def main():
    """Test RIC control executor"""
    import yaml
    
    # Load config
    with open('drift_config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='[%(levelname)s] %(message)s'
    )
    
    # Test executor
    executor = RICControlExecutor(config, dry_run=False)
    
    print("\n" + "="*70)
    print("RIC CONTROL EXECUTOR TEST")
    print("="*70)
    
    # Test each drift type
    drift_types = ['SUDDEN_DRIFT', 'GRADUAL_DRIFT', 'UE_ADDITION', 'UE_LOSS']
    
    for drift_type in drift_types:
        print(f"\n--- Testing {drift_type} ---")
        actions = executor.trigger_action(drift_type)
        print(f"Actions taken: {actions}\n")
    
    print("="*70)
    print(f"✓ Test complete. Check logs/ric_actions.csv")
    print("="*70)

if __name__ == '__main__':
    main()
