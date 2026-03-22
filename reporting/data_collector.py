#!/usr/bin/env python3
"""
Data Collector for O-RAN Testbed Performance Reports
Collects data from various sources: KPI metrics, drift events, RIC actions, JFI metrics, logs
"""

import os
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List
import pandas as pd

from utils import (
    safe_read_csv,
    clean_csv_data,
    filter_by_timerange,
    archive_file,
    wait_for_file
)


class DataCollector:
    """Collect and aggregate data from testbed sources"""
    
    def __init__(self, config: Dict[str, Any], logger: logging.Logger):
        """Initialize data collector"""
        self.config = config
        self.logger = logger
        self.testbed_root = Path(config['system']['testbed_root'])
        self.data_config = config['data_collection']
        
        # Data storage
        self.kpi_data = None
        self.drift_events = None
        self.ric_actions = None
        self.jfi_history = None
        self.ue_fairness = None
        
    def get_full_path(self, relative_path: str) -> Path:
        """Convert relative path to full path from testbed root"""
        return self.testbed_root / relative_path
    
    def collect_kpi_metrics(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> Optional[pd.DataFrame]:
        """Collect KPI metrics from CSV file"""
        self.logger.info("Collecting KPI metrics...")
        
        kpi_path = self.get_full_path(self.data_config['kpi_metrics_path'])
        
        # Wait for file to be created if needed
        if not kpi_path.exists():
            self.logger.warning(f"KPI metrics file not found: {kpi_path}")
            return None
        
        df = safe_read_csv(str(kpi_path), logger=self.logger)
        
        if df is None or df.empty:
            self.logger.warning("No KPI data collected")
            return None
        
        # Clean data
        df = clean_csv_data(df)
        
        # Filter by time range if provided
        if start_time and end_time:
            df = filter_by_timerange(df, start_time, end_time)
        
        self.kpi_data = df
        self.logger.info(f"Collected {len(df)} KPI samples")
        
        return df
    
    def collect_drift_events(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> Optional[pd.DataFrame]:
        """Collect drift detection events"""
        self.logger.info("Collecting drift events...")
        
        drift_path = self.get_full_path(self.data_config['drift_events_path'])
        
        if not drift_path.exists():
            self.logger.info("No drift events file found (may not have been created)")
            return None
        
        df = safe_read_csv(str(drift_path), logger=self.logger)
        
        if df is None or df.empty:
            self.logger.info("No drift events detected")
            return None
        
        # Clean data
        df = clean_csv_data(df)
        
        # Filter by time range if provided
        if start_time and end_time:
            df = filter_by_timerange(df, start_time, end_time)
        
        self.drift_events = df
        self.logger.info(f"Collected {len(df)} drift events")
        
        return df
    
    def collect_ric_actions(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> Optional[pd.DataFrame]:
        """Collect RIC control actions"""
        self.logger.info("Collecting RIC actions...")
        
        ric_path = self.get_full_path(self.data_config['ric_actions_path'])
        
        if not ric_path.exists():
            self.logger.info("No RIC actions file found")
            return None
        
        df = safe_read_csv(str(ric_path), logger=self.logger)
        
        if df is None or df.empty:
            self.logger.info("No RIC actions recorded")
            return None
        
        # Store original count before cleaning
        original_count = len(df)
        
        # Clean data
        df = clean_csv_data(df)
        
        # Check if any rows were removed due to invalid timestamps
        if len(df) < original_count:
            removed = original_count - len(df)
            self.logger.warning(f"Removed {removed} RIC action rows with invalid timestamps")
        
        # Filter by time range if provided
        if start_time and end_time:
            df = filter_by_timerange(df, start_time, end_time)
        
        self.ric_actions = df
        self.logger.info(f"Collected {len(df)} RIC actions")
        
        return df
    
    def collect_jfi_metrics(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> tuple[Optional[pd.DataFrame], Optional[pd.DataFrame]]:
        """Collect Jain's Fairness Index metrics"""
        self.logger.info("Collecting JFI metrics...")
        
        jfi_history_path = self.get_full_path(self.data_config['jfi_history_path'])
        ue_fairness_path = self.get_full_path(self.data_config['ue_fairness_path'])
        
        # Collect JFI history
        jfi_history = None
        if jfi_history_path.exists():
            jfi_history = safe_read_csv(str(jfi_history_path), logger=self.logger)
            if jfi_history is not None:
                jfi_history = clean_csv_data(jfi_history)
                if start_time and end_time:
                    jfi_history = filter_by_timerange(jfi_history, start_time, end_time)
                self.logger.info(f"Collected {len(jfi_history)} JFI history samples")
        
        # Collect UE fairness
        ue_fairness = None
        if ue_fairness_path.exists():
            ue_fairness = safe_read_csv(str(ue_fairness_path), logger=self.logger)
            if ue_fairness is not None:
                ue_fairness = clean_csv_data(ue_fairness)
                if start_time and end_time:
                    ue_fairness = filter_by_timerange(ue_fairness, start_time, end_time)
                self.logger.info(f"Collected {len(ue_fairness)} UE fairness samples")
        
        self.jfi_history = jfi_history
        self.ue_fairness = ue_fairness
        
        return jfi_history, ue_fairness
    
    def collect_all_data(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> Dict[str, Optional[pd.DataFrame]]:
        """Collect all available data sources"""
        self.logger.info("=" * 60)
        self.logger.info("Collecting all data sources...")
        self.logger.info("=" * 60)
        
        kpi_data = self.collect_kpi_metrics(start_time, end_time)
        drift_events = self.collect_drift_events(start_time, end_time)
        ric_actions = self.collect_ric_actions(start_time, end_time)
        jfi_history, ue_fairness = self.collect_jfi_metrics(start_time, end_time)
        
        return {
            'kpi_metrics': kpi_data,
            'drift_events': drift_events,
            'ric_actions': ric_actions,
            'jfi_history': jfi_history,
            'ue_fairness': ue_fairness
        }
    
    def archive_data(self, dest_dir: str):
        """Archive all collected data files to destination directory"""
        self.logger.info(f"Archiving data to {dest_dir}...")
        
        files_to_archive = [
            self.data_config['kpi_metrics_path'],
            self.data_config['drift_events_path'],
            self.data_config['ric_actions_path'],
            self.data_config['jfi_history_path'],
            self.data_config['ue_fairness_path'],
        ]
        
        for rel_path in files_to_archive:
            full_path = self.get_full_path(rel_path)
            if full_path.exists():
                archive_file(str(full_path), dest_dir, self.logger)
    
    def export_data_to_csv(self, dest_dir: str):
        """Export collected dataframes to CSV in destination directory"""
        self.logger.info(f"Exporting data to {dest_dir}...")
        
        dest_path = Path(dest_dir)
        dest_path.mkdir(parents=True, exist_ok=True)
        
        data_exports = {
            'kpi_metrics.csv': self.kpi_data,
            'drift_events.csv': self.drift_events,
            'ric_actions.csv': self.ric_actions,
            'jfi_history.csv': self.jfi_history,
            'ue_fairness.csv': self.ue_fairness
        }
        
        for filename, df in data_exports.items():
            if df is not None and not df.empty:
                output_path = dest_path / filename
                try:
                    df.to_csv(output_path, index=False)
                    self.logger.info(f"Exported {filename} ({len(df)} rows)")
                except Exception as e:
                    self.logger.error(f"Error exporting {filename}: {str(e)}")
    
    def get_data_summary(self) -> Dict[str, Any]:
        """Get summary of collected data"""
        summary = {}
        
        if self.kpi_data is not None:
            summary['kpi_metrics'] = {
                'samples': len(self.kpi_data),
                'columns': list(self.kpi_data.columns),
                'time_range': (
                    self.kpi_data['Timestamp'].min() if 'Timestamp' in self.kpi_data.columns else None,
                    self.kpi_data['Timestamp'].max() if 'Timestamp' in self.kpi_data.columns else None
                )
            }
        
        if self.drift_events is not None:
            summary['drift_events'] = {
                'count': len(self.drift_events),
                'types': self.drift_events.get('Drift_Type', pd.Series()).value_counts().to_dict() if 'Drift_Type' in self.drift_events.columns else {}
            }
        
        if self.ric_actions is not None:
            summary['ric_actions'] = {
                'count': len(self.ric_actions),
                'actions': self.ric_actions.get('Action', pd.Series()).value_counts().to_dict() if 'Action' in self.ric_actions.columns else {}
            }
        
        if self.jfi_history is not None:
            summary['jfi_history'] = {
                'samples': len(self.jfi_history),
                'mean_jfi': self.jfi_history.get('JFI', pd.Series()).mean() if 'JFI' in self.jfi_history.columns else None
            }
        
        return summary


if __name__ == '__main__':
    # Test data collector
    import yaml
    
    with open('config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    logger = logging.getLogger(__name__)
    logging.basicConfig(level=logging.INFO)
    
    collector = DataCollector(config, logger)
    data = collector.collect_all_data()
    summary = collector.get_data_summary()
    
    print("\nData Collection Summary:")
    for key, value in summary.items():
        print(f"\n{key}:")
        print(f"  {value}")
