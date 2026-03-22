#!/usr/bin/env python3
"""
Jain's Fairness Index (JFI) Monitor for O-RAN
Calculates fairness across UEs for throughput and PRB allocation
JFI = (Σx_i)² / (n × Σx_i²)
"""

import pandas as pd
import numpy as np
import time
import json
import os
from datetime import datetime
from pathlib import Path

# Paths
SCRIPT_DIR = Path(__file__).parent
CSV_PATH = SCRIPT_DIR / "../../logs/KPI_Metrics.csv"
OUTPUT_DIR = SCRIPT_DIR / "logs"
DASHBOARD_DATA = SCRIPT_DIR / "dashboard_data.json"

# Create output directory
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def calculate_jfi(values):
    """Calculate Jain's Fairness Index: (Σx_i)² / (n × Σx_i²)"""
    values = np.array(values, dtype=float)
    values = values[values > 0]  # Only consider active UEs
    
    if len(values) == 0:
        return 1.0, 0
    if len(values) == 1:
        return 1.0, 1
    
    n = len(values)
    sum_x = np.sum(values)
    sum_x_sq = np.sum(values ** 2)
    
    if sum_x_sq == 0:
        return 1.0, n
    
    jfi = (sum_x ** 2) / (n * sum_x_sq)
    return round(jfi, 4), n

def get_status(jfi):
    """Get status based on JFI value"""
    if jfi >= 0.95:
        return "EXCELLENT", "🟢"
    elif jfi >= 0.80:
        return "GOOD", "🟡"
    elif jfi >= 0.60:
        return "FAIR", "🟠"
    else:
        return "POOR", "🔴"

def read_latest_kpis():
    """Read and filter KPI metrics - only active UEs (last 30 seconds with activity)"""
    try:
        df = pd.read_csv(CSV_PATH)
        df.columns = df.columns.str.strip().str.rstrip(',')
        
        # Filter offset=0 samples
        if 'Reporting Time Offset (ms)' in df.columns:
            df = df[df['Reporting Time Offset (ms)'] == 0]
        
        # Filter for recent data only (last 30 seconds)
        if 'Time (UNIX ms)' in df.columns:
            df['Time (UNIX ms)'] = pd.to_numeric(df['Time (UNIX ms)'], errors='coerce')
            max_time = df['Time (UNIX ms)'].max()
            cutoff_time = max_time - 30000  # 30 seconds before latest entry
            df = df[df['Time (UNIX ms)'] >= cutoff_time]
            
            if len(df) == 0:
                return None
            
            # Get latest sample per UE
            df = df.sort_values('Time (UNIX ms)')
            df = df.groupby('UE ID').last().reset_index()
        
        # Filter out inactive UEs (zero throughput AND zero PRB = truly removed)
        thp_col = 'DRB.UEThpDl (kbps)'
        prb_col = 'RRU.PrbTotDl (PRBs)'
        if thp_col in df.columns and prb_col in df.columns:
            df = df[(df[thp_col] > 0) | (df[prb_col] > 0)]
        
        if len(df) == 0:
            return None
        
        return df
    except Exception as e:
        print(f"Error reading CSV: {e}")
        return None

def monitor_fairness():
    """Main monitoring loop"""
    print("=" * 60)
    print("  Jain's Fairness Index Monitor for O-RAN")
    print("=" * 60)
    print(f"  CSV Source: {CSV_PATH}")
    print(f"  Refresh: Every 10 seconds")
    print("=" * 60)
    print()
    
    # Initialize CSV logs
    jfi_log = OUTPUT_DIR / "jfi_history.csv"
    ue_log = OUTPUT_DIR / "ue_fairness.csv"
    
    iteration = 0
    
    while True:
        try:
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            df = read_latest_kpis()
            
            if df is None or len(df) == 0:
                print(f"[{timestamp}] No data available")
                time.sleep(10)
                continue
            
            # Extract metrics
            ue_ids = df['UE ID'].values
            thp_dl = df['DRB.UEThpDl (kbps)'].values if 'DRB.UEThpDl (kbps)' in df.columns else []
            thp_ul = df['DRB.UEThpUl (kbps)'].values if 'DRB.UEThpUl (kbps)' in df.columns else []
            prb_dl = df['RRU.PrbTotDl (PRBs)'].values if 'RRU.PrbTotDl (PRBs)' in df.columns else []
            prb_ul = df['RRU.PrbTotUl (PRBs)'].values if 'RRU.PrbTotUl (PRBs)' in df.columns else []
            
            # Calculate JFI for each metric
            jfi_thp_dl, n_thp_dl = calculate_jfi(thp_dl)
            jfi_thp_ul, n_thp_ul = calculate_jfi(thp_ul)
            jfi_prb_dl, n_prb_dl = calculate_jfi(prb_dl)
            jfi_prb_ul, n_prb_ul = calculate_jfi(prb_ul)
            
            # Overall JFI (average)
            jfi_overall = round(np.mean([jfi_thp_dl, jfi_thp_ul, jfi_prb_dl, jfi_prb_ul]), 4)
            
            # Get statuses
            status_thp_dl, icon_thp_dl = get_status(jfi_thp_dl)
            status_thp_ul, icon_thp_ul = get_status(jfi_thp_ul)
            status_prb_dl, icon_prb_dl = get_status(jfi_prb_dl)
            status_prb_ul, icon_prb_ul = get_status(jfi_prb_ul)
            status_overall, icon_overall = get_status(jfi_overall)
            
            # Console Report
            print(f"\n{'─' * 60}")
            print(f"  [{timestamp}]  Active UEs: {len(ue_ids)}")
            print(f"{'─' * 60}")
            print(f"  {icon_thp_dl} Throughput DL JFI: {jfi_thp_dl:.4f} ({status_thp_dl})")
            print(f"  {icon_thp_ul} Throughput UL JFI: {jfi_thp_ul:.4f} ({status_thp_ul})")
            print(f"  {icon_prb_dl} PRB Alloc DL JFI:  {jfi_prb_dl:.4f} ({status_prb_dl})")
            print(f"  {icon_prb_ul} PRB Alloc UL JFI:  {jfi_prb_ul:.4f} ({status_prb_ul})")
            print(f"{'─' * 60}")
            print(f"  {icon_overall} OVERALL JFI:       {jfi_overall:.4f} ({status_overall})")
            print(f"{'─' * 60}")
            
            # Per-UE Report
            print("\n  Per-UE Metrics:")
            for i, ue_id in enumerate(ue_ids):
                ue_thp = thp_dl[i] if i < len(thp_dl) else 0
                ue_prb = prb_dl[i] if i < len(prb_dl) else 0
                print(f"    UE {int(ue_id)}: Thp={ue_thp:.2f} kbps, PRB={ue_prb:.0f}")
            
            # Save to CSV logs
            jfi_entry = pd.DataFrame([{
                'Timestamp': timestamp,
                'Active_UEs': len(ue_ids),
                'JFI_Thp_DL': jfi_thp_dl,
                'JFI_Thp_UL': jfi_thp_ul,
                'JFI_PRB_DL': jfi_prb_dl,
                'JFI_PRB_UL': jfi_prb_ul,
                'JFI_Overall': jfi_overall,
                'Status': status_overall
            }])
            
            if jfi_log.exists():
                jfi_entry.to_csv(jfi_log, mode='a', header=False, index=False)
            else:
                jfi_entry.to_csv(jfi_log, mode='w', header=True, index=False)
            
            # Save per-UE data
            for i, ue_id in enumerate(ue_ids):
                ue_entry = pd.DataFrame([{
                    'Timestamp': timestamp,
                    'UE_ID': int(ue_id),
                    'Thp_DL': thp_dl[i] if i < len(thp_dl) else 0,
                    'Thp_UL': thp_ul[i] if i < len(thp_ul) else 0,
                    'PRB_DL': prb_dl[i] if i < len(prb_dl) else 0,
                    'PRB_UL': prb_ul[i] if i < len(prb_ul) else 0
                }])
                if ue_log.exists():
                    ue_entry.to_csv(ue_log, mode='a', header=False, index=False)
                else:
                    ue_entry.to_csv(ue_log, mode='w', header=True, index=False)
            
            # Save dashboard data (JSON for HTML)
            dashboard_data = {
                'timestamp': timestamp,
                'active_ues': int(len(ue_ids)),
                'metrics': {
                    'thp_dl': {'jfi': jfi_thp_dl, 'status': status_thp_dl, 'n': n_thp_dl},
                    'thp_ul': {'jfi': jfi_thp_ul, 'status': status_thp_ul, 'n': n_thp_ul},
                    'prb_dl': {'jfi': jfi_prb_dl, 'status': status_prb_dl, 'n': n_prb_dl},
                    'prb_ul': {'jfi': jfi_prb_ul, 'status': status_prb_ul, 'n': n_prb_ul},
                    'overall': {'jfi': jfi_overall, 'status': status_overall}
                },
                'ues': [{'id': int(ue_ids[i]), 
                         'thp_dl': float(thp_dl[i]) if i < len(thp_dl) else 0,
                         'prb_dl': float(prb_dl[i]) if i < len(prb_dl) else 0}
                        for i in range(len(ue_ids))]
            }
            
            with open(DASHBOARD_DATA, 'w') as f:
                json.dump(dashboard_data, f, indent=2)
            
            iteration += 1
            time.sleep(10)
            
        except KeyboardInterrupt:
            print("\n\nMonitor stopped by user.")
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(10)

if __name__ == "__main__":
    monitor_fairness()
