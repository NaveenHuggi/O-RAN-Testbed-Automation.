#!/usr/bin/env python3
"""
Metrics Analyzer for O-RAN Testbed Performance Reports
Performs statistical analysis and calculates performance metrics
"""

import logging
from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np
from scipy import stats

from utils import calculate_statistics, format_metric_value


class MetricsAnalyzer:
    """Analyze performance metrics and generate statistics"""
    
    def __init__(self, config: Dict[str, Any], logger: logging.Logger):
        """Initialize metrics analyzer"""
        self.config = config
        self.logger = logger
        self.metrics_config = config.get('metrics', {})
        self.statistics_to_calc = config.get('report', {}).get('statistics', ['mean', 'median', 'std', 'min', 'max'])
        
    def analyze_kpi_metrics(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze KPI metrics dataframe"""
        if df is None or df.empty:
            self.logger.warning("No KPI data to analyze")
            return {}
        
        self.logger.info("Analyzing KPI metrics...")
        
        analysis = {
            'total_samples': len(df),
            'time_range': {},
            'throughput': {},
            'prb_utilization': {},
            'signal_quality': {},
            'ue_count': {}
        }
        
        # Time range
        if 'Timestamp' in df.columns:
            df['Timestamp'] = pd.to_datetime(df['Timestamp'])
            analysis['time_range'] = {
                'start': df['Timestamp'].min(),
                'end': df['Timestamp'].max(),
                'duration_seconds': (df['Timestamp'].max() - df['Timestamp'].min()).total_seconds()
            }
        
        # Throughput analysis
        dl_throughput_col = 'DRB.UEThpDl (kbps)'
        ul_throughput_col = 'DRB.UEThpUl (kbps)'
        
        if dl_throughput_col in df.columns:
            analysis['throughput']['downlink'] = calculate_statistics(df[dl_throughput_col])
            analysis['throughput']['downlink']['unit'] = 'kbps'
        
        if ul_throughput_col in df.columns:
            analysis['throughput']['uplink'] = calculate_statistics(df[ul_throughput_col])
            analysis['throughput']['uplink']['unit'] = 'kbps'
        
        # PRB utilization
        prb_dl_col = 'RRU.PrbTotDl (PRBs)'
        prb_ul_col = 'RRU.PrbTotUl (PRBs)'
        
        if prb_dl_col in df.columns:
            analysis['prb_utilization']['downlink'] = calculate_statistics(df[prb_dl_col])
            analysis['prb_utilization']['downlink']['unit'] = 'PRBs'
            # Calculate efficiency (0-100%)
            max_prbs = 106  # Typical for 20MHz bandwidth
            analysis['prb_utilization']['downlink']['efficiency_percent'] = (
                df[prb_dl_col].mean() / max_prbs * 100 if df[prb_dl_col].mean() > 0 else 0
            )
        
        if prb_ul_col in df.columns:
            analysis['prb_utilization']['uplink'] = calculate_statistics(df[prb_ul_col])
            analysis['prb_utilization']['uplink']['unit'] = 'PRBs'
        
        # Signal quality (RSRP)
        rsrp_col = 'RSRP.Mean (dBm)'
        if rsrp_col in df.columns:
            analysis['signal_quality']['rsrp'] = calculate_statistics(df[rsrp_col])
            analysis['signal_quality']['rsrp']['unit'] = 'dBm'
        
        # UE count
        ue_count_col = 'UE_Count'
        if ue_count_col in df.columns:
            analysis['ue_count'] = {
                'mean': df[ue_count_col].mean(),
                'mode': df[ue_count_col].mode().iloc[0] if not df[ue_count_col].mode().empty else None,
                'max': df[ue_count_col].max(),
                'min': df[ue_count_col].min()
            }
        
        return analysis
    
    def analyze_drift_detection(
        self,
        drift_events: Optional[pd.DataFrame],
        kpi_data: Optional[pd.DataFrame]
    ) -> Dict[str, Any]:
        """Analyze drift detection effectiveness"""
        if drift_events is None or drift_events.empty:
            self.logger.info("No drift events to analyze")
            return {
                'enabled': False,
                'total_events': 0
            }
        
        self.logger.info("Analyzing drift detection...")
        
        analysis = {
            'enabled': True,
            'total_events': len(drift_events),
            'events_by_type': {},
            'detection_latency': {}
        }
        
        # Count events by type
        if 'Drift_Type' in drift_events.columns:
            analysis['events_by_type'] = drift_events['Drift_Type'].value_counts().to_dict()
        
        # Calculate detection latency (if timestamps available)
        if 'Timestamp' in drift_events.columns and kpi_data is not None:
            drift_events['Timestamp'] = pd.to_datetime(drift_events['Timestamp'])
            
            # For each drift event, calculate time from anomaly start
            # This is a simplified version - actual implementation would need more context
            latencies = []
            for idx, event in drift_events.iterrows():
                # Placeholder for actual latency calculation
                pass
            
            if latencies:
                analysis['detection_latency'] = calculate_statistics(pd.Series(latencies))
                analysis['detection_latency']['unit'] = 'seconds'
        
        # Average drift rate
        if 'Drift_Rate' in drift_events.columns:
            analysis['drift_rate'] = calculate_statistics(drift_events['Drift_Rate'])
        
        return analysis
    
    def analyze_ric_actions(self, ric_actions: Optional[pd.DataFrame]) -> Dict[str, Any]:
        """Analyze RIC control actions"""
        if ric_actions is None or ric_actions.empty:
            self.logger.info("No RIC actions to analyze")
            return {
                'enabled': False,
                'total_actions': 0
            }
        
        self.logger.info("Analyzing RIC actions...")
        
        analysis = {
            'enabled': True,
            'total_actions': len(ric_actions),
            'actions_by_type': {},
            'success_rate': 0.0,
            'dry_run_ratio': 0.0
        }
        
        # Count actions by type
        if 'Action' in ric_actions.columns:
            analysis['actions_by_type'] = ric_actions['Action'].value_counts().to_dict()
        
        # Success rate
        if 'Status' in ric_actions.columns:
            success_count = (ric_actions['Status'] == 'SUCCESS').sum()
            analysis['success_rate'] = (success_count / len(ric_actions) * 100) if len(ric_actions) > 0 else 0
        
        # Dry run ratio
        if 'DryRun' in ric_actions.columns:
            dry_run_count = (ric_actions['DryRun'] == True).sum()
            analysis['dry_run_ratio'] = (dry_run_count / len(ric_actions) * 100) if len(ric_actions) > 0 else 0
        
        # Actions per drift type
        if 'Drift_Type' in ric_actions.columns:
            analysis['actions_per_drift_type'] = ric_actions['Drift_Type'].value_counts().to_dict()
        
        return analysis
    
    def analyze_fairness(
        self,
        jfi_history: Optional[pd.DataFrame],
        ue_fairness: Optional[pd.DataFrame]
    ) -> Dict[str, Any]:
        """Analyze fairness metrics"""
        analysis = {
            'enabled': False,
            'jfi_statistics': {},
            'per_ue_fairness': {}
        }
        
        # JFI history analysis
        if jfi_history is not None and not jfi_history.empty:
            self.logger.info("Analyzing JFI history...")
            analysis['enabled'] = True
            
            if 'JFI' in jfi_history.columns:
                analysis['jfi_statistics'] = calculate_statistics(jfi_history['JFI'])
                analysis['jfi_statistics']['unit'] = ''
                
                # Check against threshold
                threshold = self.metrics_config.get('jfi', {}).get('threshold_min', 0.7)
                below_threshold = (jfi_history['JFI'] < threshold).sum()
                analysis['jfi_statistics']['samples_below_threshold'] = below_threshold
                analysis['jfi_statistics']['threshold'] = threshold
                analysis['jfi_statistics']['compliance_rate'] = (
                    (len(jfi_history) - below_threshold) / len(jfi_history) * 100
                ) if len(jfi_history) > 0 else 0
        
        # Per-UE fairness analysis
        if ue_fairness is not None and not ue_fairness.empty:
            self.logger.info("Analyzing per-UE fairness...")
            
            # Get unique UEs
            if 'UE_ID' in ue_fairness.columns and 'Fairness_Score' in ue_fairness.columns:
                ue_ids = ue_fairness['UE_ID'].unique()
                
                for ue_id in ue_ids:
                    ue_data = ue_fairness[ue_fairness['UE_ID'] == ue_id]
                    analysis['per_ue_fairness'][ue_id] = calculate_statistics(
                        ue_data['Fairness_Score']
                    )
        
        return analysis
    
    def calculate_scenario_score(self, analysis: Dict[str, Any]) -> float:
        """Calculate overall performance score for a scenario (0-100)"""
        score = 100.0
        penalties = []
        
        # Check throughput
        if 'throughput' in analysis and 'downlink' in analysis['throughput']:
            dl_mean = analysis['throughput']['downlink'].get('mean', 0)
            threshold = self.metrics_config.get('throughput_dl', {}).get('threshold_min', 1000)
            if dl_mean < threshold:
                penalty = min(50, (threshold - dl_mean) / threshold * 50)
                penalties.append(('Low DL throughput', penalty))
        
        # Check signal quality
        if 'signal_quality' in analysis and 'rsrp' in analysis['signal_quality']:
            rsrp_mean = analysis['signal_quality']['rsrp'].get('mean', -70)
            threshold = self.metrics_config.get('rsrp', {}).get('threshold_min', -120)
            if rsrp_mean < threshold:
                penalty = min(20, abs(rsrp_mean - threshold) / 10)
                penalties.append(('Poor signal quality', penalty))
        
        # Check fairness
        if 'fairness' in analysis and analysis['fairness'].get('enabled'):
            compliance = analysis['fairness']['jfi_statistics'].get('compliance_rate', 100)
            if compliance < 70:
                penalty = (70 - compliance) / 2
                penalties.append(('Low fairness', penalty))
        
        # Apply penalties
        total_penalty = sum(p[1] for p in penalties)
        score = max(0, score - total_penalty)
        
        return score
    
    def compare_scenarios(self, scenario_results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        """Compare results across multiple scenarios"""
        self.logger.info("Comparing scenarios...")
        
        comparison = {
            'best_throughput_dl': None,
            'best_throughput_ul': None,
            'best_fairness': None,
            'highest_ue_count': None,
            'most_stable': None,
            'overall_ranking': []
        }
        
        # Find best performers
        throughput_scores = {}
        fairness_scores = {}
        stability_scores = {}
        
        for scenario_name, results in scenario_results.items():
            analysis = results.get('analysis', {})
            
            # Throughput
            if 'throughput' in analysis and 'downlink' in analysis['throughput']:
                throughput_scores[scenario_name] = analysis['throughput']['downlink'].get('mean', 0)
            
            # Fairness
            if 'fairness' in analysis and 'jfi_statistics' in analysis['fairness']:
                fairness_scores[scenario_name] = analysis['fairness']['jfi_statistics'].get('mean', 0)
            
            # Stability (inverse of std dev)
            if 'throughput' in analysis and 'downlink' in analysis['throughput']:
                std_dev = analysis['throughput']['downlink'].get('std', float('inf'))
                stability_scores[scenario_name] = 1 / (std_dev + 1)  # Avoid division by zero
        
        # Determine best performers
        if throughput_scores:
            comparison['best_throughput_dl'] = max(throughput_scores, key=throughput_scores.get)
        
        if fairness_scores:
            comparison['best_fairness'] = max(fairness_scores, key=fairness_scores.get)
        
        if stability_scores:
            comparison['most_stable'] = max(stability_scores, key=stability_scores.get)
        
        # Overall ranking based on scores
        scenario_scores = {}
        for scenario_name, results in scenario_results.items():
            scenario_scores[scenario_name] = results.get('score', 0)
        
        if scenario_scores:
            comparison['overall_ranking'] = sorted(
                scenario_scores.items(),
                key=lambda x: x[1],
                reverse=True
            )
        
        return comparison


if __name__ == '__main__':
    # Test metrics analyzer
    import yaml
    
    with open('config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    logger = logging.getLogger(__name__)
    logging.basicConfig(level=logging.INFO)
    
    analyzer = MetricsAnalyzer(config, logger)
    print("Metrics analyzer initialized successfully")
