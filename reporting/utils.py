#!/usr/bin/env python3
"""
Utility functions for O-RAN Testbed Report Generation
Provides helper functions for file operations, data handling, and common tasks
"""

import os
import sys
import json
import yaml
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional
import pandas as pd


def setup_logging(config: Dict[str, Any]) -> logging.Logger:
    """Setup logging configuration"""
    log_config = config.get('logging', {})
    
    # Create logger
    logger = logging.getLogger('report_generator')
    logger.setLevel(getattr(logging, log_config.get('level', 'INFO')))
    
    # Clear existing handlers
    logger.handlers = []
    
    # Console handler
    if log_config.get('console', True):
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(
            logging.Formatter(log_config.get('format', '%(levelname)s - %(message)s'))
        )
        logger.addHandler(console_handler)
    
    # File handler
    if 'file' in log_config:
        log_file = Path(log_config['file'])
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(
            logging.Formatter(log_config.get('format', '%(levelname)s - %(message)s'))
        )
        logger.addHandler(file_handler)
    
    return logger


def load_config(config_path: str = "reporting/config.yaml") -> Dict[str, Any]:
    """Load configuration from YAML file"""
    config_file = Path(config_path)
    if not config_file.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
    
    with open(config_file, 'r') as f:
        config = yaml.safe_load(f)
    
    return config


def create_timestamped_dir(base_dir: str, prefix: str = "report") -> Path:
    """Create a timestamped directory for report output"""
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    report_dir = Path(base_dir) / f"{prefix}_{timestamp}"
    report_dir.mkdir(parents=True, exist_ok=True)
    
    # Create subdirectories
    (report_dir / "data").mkdir(exist_ok=True)
    (report_dir / "charts").mkdir(exist_ok=True)
    
    return report_dir


def safe_read_csv(
    file_path: str,
    required_columns: Optional[List[str]] = None,
    logger: Optional[logging.Logger] = None
) -> Optional[pd.DataFrame]:
    """Safely read CSV file with error handling"""
    try:
        path = Path(file_path)
        if not path.exists():
            if logger:
                logger.warning(f"CSV file not found: {file_path}")
            return None
        
        if path.stat().st_size == 0:
            if logger:
                logger.warning(f"CSV file is empty: {file_path}")
            return None
        
        df = pd.read_csv(file_path)
        
        # Check for required columns
        if required_columns:
            missing_cols = set(required_columns) - set(df.columns)
            if missing_cols:
                if logger:
                    logger.warning(f"Missing columns in {file_path}: {missing_cols}")
                return None
        
        return df
    
    except Exception as e:
        if logger:
            logger.error(f"Error reading CSV {file_path}: {str(e)}")
        return None


def clean_csv_data(df: pd.DataFrame, timestamp_col: str = 'Timestamp') -> pd.DataFrame:
    """Clean and prepare CSV data for analysis"""
    if df is None or df.empty:
        return df
    
    # Convert timestamp if present
    if timestamp_col in df.columns:
        try:
            # Use errors='coerce' to convert invalid timestamps to NaT
            df[timestamp_col] = pd.to_datetime(df[timestamp_col], errors='coerce')
            
            # Remove rows with invalid timestamps
            before_count = len(df)
            df = df[df[timestamp_col].notna()].copy()
            after_count = len(df)
            
            if before_count != after_count:
                # Some invalid timestamps were found and removed
                removed = before_count - after_count
                # Note: logger not available here, will be silent
        except Exception:
            pass
    
    # Remove duplicates
    df = df.drop_duplicates()
    
    # Sort by timestamp if available
    if timestamp_col in df.columns and pd.api.types.is_datetime64_any_dtype(df[timestamp_col]):
        df = df.sort_values(timestamp_col).reset_index(drop=True)
    
    return df


def filter_by_timerange(
    df: pd.DataFrame,
    start_time: datetime,
    end_time: datetime,
    timestamp_col: str = 'Timestamp'
) -> pd.DataFrame:
    """Filter dataframe by time range"""
    if df is None or df.empty:
        return df
    
    if timestamp_col not in df.columns:
        return df
    
    # Try to ensure timestamp column is datetime
    if not pd.api.types.is_datetime64_any_dtype(df[timestamp_col]):
        try:
            # Try to convert, with error handling for invalid formats
            df[timestamp_col] = pd.to_datetime(df[timestamp_col], errors='coerce')
            
            # Check if conversion resulted in too many NaT (Not a Time) values
            nat_count = df[timestamp_col].isna().sum()
            if nat_count == len(df):
                # All timestamps are invalid, skip filtering
                return df
            elif nat_count > 0:
                # Some timestamps are invalid, filter them out first
                df = df[df[timestamp_col].notna()].copy()
        
        except Exception:
            # If conversion completely fails, return unfiltered
            return df
    
    # Now filter by time range
    try:
        mask = (df[timestamp_col] >= start_time) & (df[timestamp_col] <= end_time)
        return df[mask].reset_index(drop=True)
    except Exception:
        # If filtering fails, return unfiltered
        return df


def calculate_statistics(series: pd.Series, percentiles: List[int] = [25, 75, 95]) -> Dict[str, float]:
    """Calculate comprehensive statistics for a data series"""
    if series is None or series.empty:
        return {}
    
    # Remove NaN values
    series = series.dropna()
    
    if series.empty:
        return {}
    
    stats = {
        'count': len(series),
        'mean': series.mean(),
        'median': series.median(),
        'std': series.std(),
        'min': series.min(),
        'max': series.max(),
    }
    
    # Add percentiles
    for p in percentiles:
        stats[f'p{p}'] = series.quantile(p / 100.0)
    
    return stats


def format_metric_value(value: float, unit: str = "") -> str:
    """Format metric value with appropriate precision and unit"""
    if pd.isna(value):
        return "N/A"
    
    # Format based on magnitude
    if abs(value) >= 1000000:
        formatted = f"{value/1000000:.2f}M"
    elif abs(value) >= 1000:
        formatted = f"{value/1000:.2f}k"
    elif abs(value) >= 1:
        formatted = f"{value:.2f}"
    else:
        formatted = f"{value:.4f}"
    
    if unit:
        formatted += f" {unit}"
    
    return formatted


def save_json(data: Dict[str, Any], file_path: str, logger: Optional[logging.Logger] = None):
    """Save data to JSON file"""
    try:
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(path, 'w') as f:
            json.dump(data, f, indent=2, default=str)
        
        if logger:
            logger.info(f"Saved JSON to {file_path}")
    
    except Exception as e:
        if logger:
            logger.error(f"Error saving JSON to {file_path}: {str(e)}")


def load_json(file_path: str, logger: Optional[logging.Logger] = None) -> Optional[Dict[str, Any]]:
    """Load data from JSON file"""
    try:
        path = Path(file_path)
        if not path.exists():
            if logger:
                logger.warning(f"JSON file not found: {file_path}")
            return None
        
        with open(path, 'r') as f:
            data = json.load(f)
        
        return data
    
    except Exception as e:
        if logger:
            logger.error(f"Error loading JSON from {file_path}: {str(e)}")
        return None


def wait_for_file(
    file_path: str,
    timeout: int = 60,
    check_interval: int = 2,
    logger: Optional[logging.Logger] = None
) -> bool:
    """Wait for a file to be created and contain data"""
    import time
    
    path = Path(file_path)
    elapsed = 0
    
    while elapsed < timeout:
        if path.exists() and path.stat().st_size > 0:
            if logger:
                logger.info(f"File ready: {file_path}")
            return True
        
        time.sleep(check_interval)
        elapsed += check_interval
    
    if logger:
        logger.warning(f"Timeout waiting for file: {file_path}")
    return False


def archive_file(source_path: str, dest_dir: str, logger: Optional[logging.Logger] = None):
    """Archive a file to destination directory"""
    import shutil
    
    try:
        source = Path(source_path)
        if not source.exists():
            if logger:
                logger.warning(f"Source file not found for archiving: {source_path}")
            return
        
        dest = Path(dest_dir) / source.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        
        shutil.copy2(source, dest)
        
        if logger:
            logger.info(f"Archived {source_path} to {dest}")
    
    except Exception as e:
        if logger:
            logger.error(f"Error archiving {source_path}: {str(e)}")


def get_file_age_seconds(file_path: str) -> Optional[float]:
    """Get file age in seconds"""
    path = Path(file_path)
    if not path.exists():
        return None
    
    mtime = path.stat().st_mtime
    return datetime.now().timestamp() - mtime


def ensure_directory_exists(dir_path: str):
    """Ensure directory exists, create if not"""
    Path(dir_path).mkdir(parents=True, exist_ok=True)


if __name__ == '__main__':
    # Test utilities
    print("Utilities module loaded successfully")
    config = load_config()
    print(f"Loaded config with {len(config)} sections")
