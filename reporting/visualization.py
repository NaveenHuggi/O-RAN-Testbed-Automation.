#!/usr/bin/env python3
"""
Visualization module for O-RAN Testbed Performance Reports
Generates charts and graphs using matplotlib and plotly
"""

import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
import seaborn as sns


class Visualizer:
    """Generate visualizations for performance reports"""
    
    def __init__(self, config: Dict[str, Any], logger: logging.Logger, output_dir: str):
        """Initialize visualizer"""
        self.config = config
        self.logger = logger
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Chart settings
        chart_config = config.get('report', {})
        self.dpi = chart_config.get('chart_dpi', 150)
        self.format = chart_config.get('chart_format', 'png')
        
        # Set style
        try:
            plt.style.use('seaborn-v0_8-darkgrid')
        except:
            plt.style.use('default')
        
        sns.set_palette("husl")
    
    def save_figure(self, fig, filename: str) -> str:
        """Save figure to file"""
        output_path = self.output_dir / f"{filename}.{self.format}"
        fig.savefig(output_path, dpi=self.dpi, bbox_inches='tight')
        plt.close(fig)
        self.logger.info(f"Saved chart: {output_path}")
        return str(output_path)
    
    def plot_throughput_timeseries(
        self,
        df: pd.DataFrame,
        scenario_name: str
    ) -> Optional[str]:
        """Plot throughput time series"""
        if df is None or df.empty:
            return None
        
        if 'Timestamp' not in df.columns:
            self.logger.warning("No timestamp column for time series plot")
            return None
        
        self.logger.info(f"Generating throughput time series for {scenario_name}...")
        
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8))
        
        df['Timestamp'] = pd.to_datetime(df['Timestamp'])
        
        # Downlink throughput
        if 'DRB.UEThpDl (kbps)' in df.columns:
            ax1.plot(df['Timestamp'], df['DRB.UEThpDl (kbps)'], label='DL Throughput', linewidth=1.5)
            ax1.set_ylabel('Throughput (kbps)', fontsize=12)
            ax1.set_title(f'Downlink Throughput - {scenario_name}', fontsize=14, fontweight='bold')
            ax1.grid(True, alpha=0.3)
            ax1.legend()
        
        # Uplink throughput
        if 'DRB.UEThpUl (kbps)' in df.columns:
            ax2.plot(df['Timestamp'], df['DRB.UEThpUl (kbps)'], label='UL Throughput', color='orange', linewidth=1.5)
            ax2.set_ylabel('Throughput (kbps)', fontsize=12)
            ax2.set_xlabel('Time', fontsize=12)
            ax2.set_title(f'Uplink Throughput - {scenario_name}', fontsize=14, fontweight='bold')
            ax2.grid(True, alpha=0.3)
            ax2.legend()
        
        plt.tight_layout()
        return self.save_figure(fig, f"{scenario_name}_throughput_timeseries")
    
    def plot_prb_utilization(
        self,
        df: pd.DataFrame,
        scenario_name: str
    ) -> Optional[str]:
        """Plot PRB utilization over time"""
        if df is None or df.empty:
            return None
        
        if 'Timestamp' not in df.columns:
            return None
        
        self.logger.info(f"Generating PRB utilization chart for {scenario_name}...")
        
        fig, ax = plt.subplots(figsize=(12, 6))
        
        df['Timestamp'] = pd.to_datetime(df['Timestamp'])
        
        if 'RRU.PrbTotDl (PRBs)' in df.columns:
            ax.plot(df['Timestamp'], df['RRU.PrbTotDl (PRBs)'], label='DL PRBs', linewidth=1.5)
        
        if 'RRU.PrbTotUl (PRBs)' in df.columns:
            ax.plot(df['Timestamp'], df['RRU.PrbTotUl (PRBs)'], label='UL PRBs', linewidth=1.5)
        
        ax.set_ylabel('PRB Count', fontsize=12)
        ax.set_xlabel('Time', fontsize=12)
        ax.set_title(f'PRB Utilization - {scenario_name}', fontsize=14, fontweight='bold')
        ax.grid(True, alpha=0.3)
        ax.legend()
        
        plt.tight_layout()
        return self.save_figure(fig, f"{scenario_name}_prb_utilization")
    
    def plot_signal_quality(
        self,
        df: pd.DataFrame,
        scenario_name: str
    ) -> Optional[str]:
        """Plot signal quality (RSRP) over time"""
        if df is None or df.empty:
            return None
        
        if 'Timestamp' not in df.columns or 'RSRP.Mean (dBm)' not in df.columns:
            return None
        
        self.logger.info(f"Generating signal quality chart for {scenario_name}...")
        
        fig, ax = plt.subplots(figsize=(12, 6))
        
        df['Timestamp'] = pd.to_datetime(df['Timestamp'])
        
        ax.plot(df['Timestamp'], df['RSRP.Mean (dBm)'], linewidth=1.5, color='green')
        ax.set_ylabel('RSRP (dBm)', fontsize=12)
        ax.set_xlabel('Time', fontsize=12)
        ax.set_title(f'Signal Quality (RSRP) - {scenario_name}', fontsize=14, fontweight='bold')
        ax.grid(True, alpha=0.3)
        
        # Add quality thresholds
        ax.axhline(y=-80, color='r', linestyle='--', alpha=0.5, label='Good (-80 dBm)')
        ax.axhline(y=-100, color='orange', linestyle='--', alpha=0.5, label='Fair (-100 dBm)')
        ax.legend()
        
        plt.tight_layout()
        return self.save_figure(fig, f"{scenario_name}_signal_quality")
    
    def plot_statistics_boxplot(
        self,
        scenario_results: Dict[str, Dict[str, Any]],
        metric_name: str = 'downlink_throughput'
    ) -> Optional[str]:
        """Plot box plot comparing metric across scenarios"""
        self.logger.info(f"Generating box plot for {metric_name}...")
        
        data = []
        labels = []
        
        for scenario_name, results in scenario_results.items():
            kpi_data = results.get('data', {}).get('kpi_metrics')
            if kpi_data is None or kpi_data.empty:
                continue
            
            if metric_name == 'downlink_throughput' and 'DRB.UEThpDl (kbps)' in kpi_data.columns:
                data.append(kpi_data['DRB.UEThpDl (kbps)'].dropna())
                labels.append(scenario_name)
            elif metric_name == 'uplink_throughput' and 'DRB.UEThpUl (kbps)' in kpi_data.columns:
                data.append(kpi_data['DRB.UEThpUl (kbps)'].dropna())
                labels.append(scenario_name)
            elif metric_name == 'prb_utilization' and 'RRU.PrbTotDl (PRBs)' in kpi_data.columns:
                data.append(kpi_data['RRU.PrbTotDl (PRBs)'].dropna())
                labels.append(scenario_name)
        
        if not data:
            return None
        
        fig, ax = plt.subplots(figsize=(12, 6))
        
        bp = ax.boxplot(data, labels=labels, patch_artist=True)
        
        # Color boxes
        colors = sns.color_palette("husl", len(data))
        for patch, color in zip(bp['boxes'], colors):
            patch.set_facecolor(color)
        
        ax.set_ylabel('Value', fontsize=12)
        ax.set_title(f'{metric_name.replace("_", " ").title()} - Scenario Comparison', 
                     fontsize=14, fontweight='bold')
        ax.grid(True, alpha=0.3, axis='y')
        plt.xticks(rotation=45, ha='right')
        
        plt.tight_layout()
        return self.save_figure(fig, f"comparison_{metric_name}_boxplot")
    
    def plot_ue_count_timeline(
        self,
        df: pd.DataFrame,
        scenario_name: str
    ) -> Optional[str]:
        """Plot UE count over time"""
        if df is None or df.empty:
            return None
        
        if 'Timestamp' not in df.columns or 'UE_Count' not in df.columns:
            return None
        
        self.logger.info(f"Generating UE count timeline for {scenario_name}...")
        
        fig, ax = plt.subplots(figsize=(12, 6))
        
        df['Timestamp'] = pd.to_datetime(df['Timestamp'])
        
        ax.step(df['Timestamp'], df['UE_Count'], where='post', linewidth=2)
        ax.fill_between(df['Timestamp'], df['UE_Count'], alpha=0.3, step='post')
        ax.set_ylabel('Active UE Count', fontsize=12)
        ax.set_xlabel('Time', fontsize=12)
        ax.set_title(f'Active UE Count - {scenario_name}', fontsize=14, fontweight='bold')
        ax.grid(True, alpha=0.3)
        ax.set_ylim(bottom=0)
        
        plt.tight_layout()
        return self.save_figure(fig, f"{scenario_name}_ue_count")
    
    def plot_drift_events_timeline(
        self,
        drift_events: pd.DataFrame,
        scenario_name: str
    ) -> Optional[str]:
        """Plot drift events on timeline"""
        if drift_events is None or drift_events.empty:
            return None
        
        if 'Timestamp' not in drift_events.columns:
            return None
        
        self.logger.info(f"Generating drift events timeline for {scenario_name}...")
        
        fig, ax = plt.subplots(figsize=(12, 6))
        
        drift_events['Timestamp'] = pd.to_datetime(drift_events['Timestamp'])
        
        # Plot events by type
        drift_types = drift_events['Drift_Type'].unique() if 'Drift_Type' in drift_events.columns else ['Unknown']
        colors = {'GRADUAL_DRIFT': 'orange', 'SUDDEN_DRIFT': 'red', 'NO_DRIFT': 'green'}
        
        for drift_type in drift_types:
            type_events = drift_events[drift_events['Drift_Type'] == drift_type] if 'Drift_Type' in drift_events.columns else drift_events
            ax.scatter(type_events['Timestamp'], [drift_type] * len(type_events),
                      label=drift_type, s=100, alpha=0.7,
                      color=colors.get(drift_type, 'blue'))
        
        ax.set_xlabel('Time', fontsize=12)
        ax.set_title(f'Drift Detection Events - {scenario_name}', fontsize=14, fontweight='bold')
        ax.legend()
        ax.grid(True, alpha=0.3, axis='x')
        
        plt.tight_layout()
        return self.save_figure(fig, f"{scenario_name}_drift_events")
    
    def plot_jfi_history(
        self,
        jfi_history: pd.DataFrame,
        scenario_name: str
    ) -> Optional[str]:
        """Plot Jain's Fairness Index over time"""
        if jfi_history is None or jfi_history.empty:
            return None
        
        if 'Timestamp' not in jfi_history.columns or 'JFI' not in jfi_history.columns:
            return None
        
        self.logger.info(f"Generating JFI history chart for {scenario_name}...")
        
        fig, ax = plt.subplots(figsize=(12, 6))
        
        jfi_history['Timestamp'] = pd.to_datetime(jfi_history['Timestamp'])
        
        ax.plot(jfi_history['Timestamp'], jfi_history['JFI'], linewidth=2, color='purple')
        ax.set_ylabel('Jain\'s Fairness Index', fontsize=12)
        ax.set_xlabel('Time', fontsize=12)
        ax.set_title(f'Fairness Index (JFI) - {scenario_name}', fontsize=14, fontweight='bold')
        ax.grid(True, alpha=0.3)
        ax.set_ylim(0, 1)
        
        # Add threshold line
        threshold = 0.7
        ax.axhline(y=threshold, color='r', linestyle='--', alpha=0.5, label=f'Threshold ({threshold})')
        ax.legend()
        
        plt.tight_layout()
        return self.save_figure(fig, f"{scenario_name}_jfi_history")
    
    def plot_scenario_comparison_bar(
        self,
        scenario_results: Dict[str, Dict[str, Any]]
    ) -> Optional[str]:
        """Plot bar chart comparing key metrics across scenarios"""
        self.logger.info("Generating scenario comparison bar chart...")
        
        scenarios = []
        throughputs = []
        prb_utils = []
        jfi_scores = []
        
        for scenario_name, results in scenario_results.items():
            analysis = results.get('analysis', {})
            
            scenarios.append(scenario_name)
            
            # Throughput
            if 'throughput' in analysis and 'downlink' in analysis['throughput']:
                throughputs.append(analysis['throughput']['downlink'].get('mean', 0) / 1000)  # Convert to Mbps
            else:
                throughputs.append(0)
            
            # PRB utilization
            if 'prb_utilization' in analysis and 'downlink' in analysis['prb_utilization']:
                prb_utils.append(analysis['prb_utilization']['downlink'].get('mean', 0))
            else:
                prb_utils.append(0)
            
            # JFI
            if 'fairness' in analysis and 'jfi_statistics' in analysis['fairness']:
                jfi_scores.append(analysis['fairness']['jfi_statistics'].get('mean', 0))
            else:
                jfi_scores.append(0)
        
        if not scenarios:
            return None
        
        fig, axes = plt.subplots(1, 3, figsize=(16, 5))
        
        x = np.arange(len(scenarios))
        width = 0.6
        
        # Throughput
        axes[0].bar(x, throughputs, width, color=sns.color_palette("husl", len(scenarios)))
        axes[0].set_ylabel('Throughput (Mbps)', fontsize=12)
        axes[0].set_title('Mean DL Throughput', fontsize=12, fontweight='bold')
        axes[0].set_xticks(x)
        axes[0].set_xticklabels(scenarios, rotation=45, ha='right')
        axes[0].grid(True, alpha=0.3, axis='y')
        
        # PRB Utilization
        axes[1].bar(x, prb_utils, width, color=sns.color_palette("husl", len(scenarios)))
        axes[1].set_ylabel('PRB Count', fontsize=12)
        axes[1].set_title('Mean PRB Utilization (DL)', fontsize=12, fontweight='bold')
        axes[1].set_xticks(x)
        axes[1].set_xticklabels(scenarios, rotation=45, ha='right')
        axes[1].grid(True, alpha=0.3, axis='y')
        
        # JFI
        if any(jfi_scores):
            axes[2].bar(x, jfi_scores, width, color=sns.color_palette("husl", len(scenarios)))
            axes[2].set_ylabel('JFI Score', fontsize=12)
            axes[2].set_title('Mean Fairness Index', fontsize=12, fontweight='bold')
            axes[2].set_xticks(x)
            axes[2].set_xticklabels(scenarios, rotation=45, ha='right')
            axes[2].set_ylim(0, 1)
            axes[2].axhline(y=0.7, color='r', linestyle='--', alpha=0.5)
            axes[2].grid(True, alpha=0.3, axis='y')
        
        plt.tight_layout()
        return self.save_figure(fig, "scenario_comparison_bar")
    
    def generate_all_charts(
        self,
        scenario_name: str,
        data: Dict[str, pd.DataFrame]
    ) -> Dict[str, str]:
        """Generate all charts for a scenario"""
        self.logger.info(f"Generating all charts for {scenario_name}...")
        
        charts = {}
        
        kpi_data = data.get('kpi_metrics')
        if kpi_data is not None:
            charts['throughput_timeseries'] = self.plot_throughput_timeseries(kpi_data, scenario_name)
            charts['prb_utilization'] = self.plot_prb_utilization(kpi_data, scenario_name)
            charts['signal_quality'] = self.plot_signal_quality(kpi_data, scenario_name)
            charts['ue_count'] = self.plot_ue_count_timeline(kpi_data, scenario_name)
        
        drift_events = data.get('drift_events')
        if drift_events is not None and not drift_events.empty:
            charts['drift_events'] = self.plot_drift_events_timeline(drift_events, scenario_name)
        
        jfi_history = data.get('jfi_history')
        if jfi_history is not None and not jfi_history.empty:
            charts['jfi_history'] = self.plot_jfi_history(jfi_history, scenario_name)
        
        # Filter out None values
        charts = {k: v for k, v in charts.items() if v is not None}
        
        return charts


if __name__ == '__main__':
    # Test visualizer
    import yaml
    
    with open('config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    logger = logging.getLogger(__name__)
    logging.basicConfig(level=logging.INFO)
    
    visualizer = Visualizer(config, logger, "charts")
    print("Visualizer initialized successfully")
