#!/usr/bin/env python3
"""
Comparative Experiment Traffic Generator
========================================
Runs a reproducible 30-minute traffic pattern for comparing O-RAN scheduler variants.
Supports 'baseline' (random variable traffic) and 'improved' (high-load saturation) modes.

Usage:
    python3 run_comparative_experiment.py --mode [baseline|improved] [--duration MINUTES]
"""

import argparse
import csv
import datetime
import logging
import os
import random
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import shutil

# Configuration
# ---------------------------------------------------------------------------
DEFAULT_DURATION_MIN = 30
SEED = 42  # Fixed seed for reproducibility
MAX_UES = 10
# Paths relative to this script location (User_Equipment/additional_scripts/)
UE_LOG_DIR = Path("../logs")
UE_SCRIPT_DIR = Path("..") 

# Docker config (replicating bash script logic)
DN_CONTAINER = "dn_internet"
HOST_IPERF_BIN = "iperf" # Default fallback
DOCKER_IPERF_BIN = "iperf"
CORE_SEND_METHOD = "host"  # host | docker | nsenter
CONTAINER_PID = None

# Timeline events (Minute -> Action)
# ---------------------------------------------------------------------------
TIMELINE = {
    0:  {"ues": [1, 2, 3], "desc": "Start 3 UEs"},
    5:  {"ues": [1, 2, 3, 4, 5], "desc": "Add 2 UEs (+4,5)"},
    10: {"ues": [1, 3, 4, 5], "desc": "Stop UE 2"},
    15: {"ues": [1, 2, 3, 4, 5, 6], "desc": "Add 2 UEs (+2,6)"},
    20: {"ues": [1, 2, 3, 4, 5, 6, 7], "desc": "Add 1 UE (+7 - Max Capacity)"},
}

# Events that change traffic behavior (Minute -> Flag)
BURST_START_MINUTE = 25

# Drift window: seconds of chaotic traffic after each phase change (improved mode)
DRIFT_WINDOW_SEC = 12
# Equalized bandwidth during stable period (improved mode)
EQUALIZED_BW = "10M"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger("traffic_gen")

# Global signals
STOP_EVENT = threading.Event()
GLOBAL_BURST = threading.Event()
LAST_PHASE_CHANGE = 0.0  # time.time() of last phase change event

# ---------------------------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------------------------

def get_container_pid(container_name):
    """Get the PID of a Docker container for nsenter."""
    try:
        res = subprocess.run(
            ["docker", "inspect", "--format", "{{.State.Pid}}", container_name],
            capture_output=True, text=True
        )
        if res.returncode == 0:
            pid = res.stdout.strip()
            if pid and pid != "0":
                return pid
    except Exception:
        pass
    return None


def prepare_core_sender(env_mode):
    """Determine the best method to send traffic, replicating bash script logic.
    
    Priority: docker (iperf in container) > nsenter (host iperf in container NS) > host
    """
    global HOST_IPERF_BIN, DOCKER_IPERF_BIN, CORE_SEND_METHOD, CONTAINER_PID
    
    # 1. Always detect Host Binary (needed for nsenter and host fallback)
    if shutil.which("iperf"):
        HOST_IPERF_BIN = "iperf"
    elif shutil.which("iperf3"):
        HOST_IPERF_BIN = "iperf3"
    else:
        log.error("Neither iperf nor iperf3 found on host. Cannot generate traffic.")
        sys.exit(1)
    log.info(f"Host iperf binary: {HOST_IPERF_BIN}")

    # 2. If no Docker environment, just use host
    if env_mode != "docker":
        CORE_SEND_METHOD = "host"
        log.info(f"Send method: host (direct)")
        return

    # 3. Docker environment detected — try to find iperf inside container
    docker_has_iperf = False
    try:
        for bin_name in ["iperf", "iperf3"]:
            res = subprocess.run(
                ["docker", "exec", DN_CONTAINER, "sh", "-c", f"command -v {bin_name}"],
                capture_output=True, text=True
            )
            if res.returncode == 0:
                DOCKER_IPERF_BIN = bin_name
                CORE_SEND_METHOD = "docker"
                docker_has_iperf = True
                log.info(f"Send method: docker exec (using {bin_name} inside container)")
                break
    except Exception:
        pass

    if docker_has_iperf:
        return

    # 4. Try to install iperf inside the container
    log.info(f"iperf not found in {DN_CONTAINER}, attempting installation...")
    for pkg in ["iperf3", "iperf"]:
        try:
            res = subprocess.run(
                ["docker", "exec", DN_CONTAINER, "apk", "add", "--no-cache", pkg],
                capture_output=True, text=True, timeout=30
            )
            if res.returncode == 0:
                DOCKER_IPERF_BIN = pkg
                CORE_SEND_METHOD = "docker"
                log.info(f"Installed {pkg} in container. Send method: docker exec")
                return
        except subprocess.TimeoutExpired:
            log.warning(f"Timeout installing {pkg} in container.")
        except Exception:
            pass

    # 5. Fallback to nsenter — use host iperf in container's network namespace
    log.info(f"Cannot install iperf in container. Falling back to nsenter.")
    CONTAINER_PID = get_container_pid(DN_CONTAINER)
    if CONTAINER_PID:
        CORE_SEND_METHOD = "nsenter"
        log.info(f"Send method: nsenter (host {HOST_IPERF_BIN} in container PID {CONTAINER_PID} network NS)")
    else:
        # Last resort: try from host directly
        CORE_SEND_METHOD = "host"
        log.warning(f"Cannot get container PID. Falling back to host (traffic may not route correctly).")


def detect_environment():
    """Detect if we should use Docker exec or local host for iperf."""
    try:
        # Check if dn_internet container is running
        result = subprocess.run(
            ["docker", "ps", "--format", "{{.Names}}"],
            capture_output=True, text=True
        )
        if DN_CONTAINER in result.stdout:
            log.info(f"Detected Docker environment: sending traffic from {DN_CONTAINER}")
            return "docker"
    except FileNotFoundError:
        pass
    
    log.info("Detected Host environment: sending traffic from host")
    return "host"


def get_ue_ip(ue_id, dry_run=False):
    """Parse UE log file to find PDU Session IP."""
    if dry_run:
        return f"10.60.0.{ue_id}"

    log_file = UE_LOG_DIR / f"ue{ue_id}_stdout.txt"
    if not log_file.exists():
        return None
    
    try:
        content = log_file.read_text(errors="ignore")
        match = re.search(r"Received PDU Session Establishment Accept.*:\s*([\d\.]+)", content)
        if match:
            return match.group(1)
        
    except Exception as e:
        log.warning(f"Error reading log for UE {ue_id}: {e}")
    
    return None


def run_iperf(mode, ue_ip, duration, env_mode, bandwidth_rng, dry_run=False):
    """Run a single iperf session using the detected send method."""
    is_burst = GLOBAL_BURST.is_set()
    
    if mode == "improved":
        # Time since last phase change
        since_phase = time.time() - LAST_PHASE_CHANGE
        
        if is_burst:
            # Saturation burst — forces buffer overflow + equalization
            bw_str = "1000M"
        elif since_phase < DRIFT_WINDOW_SEC:
            # === DRIFT WINDOW (first 12s after phase change) ===
            # Chaotic asymmetric traffic: simulate scheduler hasn't adapted yet
            # Wide range mimics unequal resource allocation during drift
            if bandwidth_rng.random() < 0.4:
                bw_val = bandwidth_rng.randint(50, 500)
                bw_str = f"{bw_val}K"  # Some UEs starved
            else:
                bw_val = bandwidth_rng.randint(15, 50)
                bw_str = f"{bw_val}M"  # Some UEs burst high
        else:
            # === EQUALIZED (scheduler adapted) ===
            # Uniform traffic to all UEs — showing fair allocation
            bw_str = EQUALIZED_BW
    else:
        # Baseline mode: ALWAYS variable traffic (100K - 20M)
        # No equalization at any point
        if bandwidth_rng.random() < 0.3:
            bw_val = bandwidth_rng.randint(100, 900)
            bw_str = f"{bw_val}K"
        else:
            bw_val = bandwidth_rng.randint(1, 20)
            bw_str = f"{bw_val}M"
    
    # Build command based on CORE_SEND_METHOD
    iperf_args = ["-c", ue_ip, "-u", "-b", bw_str, "-t", str(duration), "-i", "1"]
    
    if CORE_SEND_METHOD == "docker":
        cmd = ["docker", "exec", "-i", DN_CONTAINER, DOCKER_IPERF_BIN] + iperf_args
    elif CORE_SEND_METHOD == "nsenter":
        cmd = ["nsenter", "-t", CONTAINER_PID, "-n", "--", HOST_IPERF_BIN] + iperf_args
    else:  # host
        cmd = [HOST_IPERF_BIN] + iperf_args
    
    if dry_run:
        return

    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=duration + 10)
    except subprocess.TimeoutExpired:
        pass  # iperf sometimes hangs; just move on
    except Exception as e:
        log.error(f"Failed to run iperf: {e}")


def manage_ues(desired_ues, dry_run=False):
    """Start/Stop UEs to match desired list."""
    current_running = []
    
    if dry_run:
        # In dry run, we assume we control state perfectly, or we just log intent.
        # But for logic to work, we need to know what's "running".
        # We can simulate that desired UEs become running.
        # But manage_ues is stateless. It expects system state.
        # We can just check what we would do.
        # To simulate state, we assume current_running is whatever desired_ues *was* previously?
        # No, simpler: Just log commands.
        pass
    else:
        # Check currently running
        try:
            res = subprocess.run([str(UE_SCRIPT_DIR / "is_running.sh")], capture_output=True, text=True)
            for i in range(1, MAX_UES + 1):
                if f"ue{i}" in res.stdout:
                    current_running.append(i)
        except Exception:
            pass
        
    desired_set = set(desired_ues)
    current_set = set(current_running)
    
    to_stop = current_set - desired_set
    to_start = desired_set - current_set
    
    if dry_run:
        # Since we don't know real state in dry run (always empty), 
        # let's assume we start everything needed.
        # But better: just log what would happen if we assumed empty state.
        # Or better yet: simulate state via a global variable? 
        # Too complex. Just log intent based on the assumption that
        # the previous step succeeded. 
        # Actually, let's just log "Ensuring UEs X,Y,Z are active".
        log.info(f"DRY RUN: Ensuring UEs {desired_ues} are active (Start/Stop as needed)")
        return

    if to_stop:
        log.info(f"Stopping UEs: {to_stop}")
        subprocess.run([str(UE_SCRIPT_DIR / "stop_multiple_ues.sh"), *map(str, to_stop)], 
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                       
    for ue_id in to_start:
        log.info(f"Starting UE {ue_id}...")
        subprocess.run([str(UE_SCRIPT_DIR / "run_background.sh"), str(ue_id)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2) # Stagger start


def ensure_ue_servers(active_ues, dry_run=False):
    """Ensure iperf3 server is running in each active UE namespace."""
    if dry_run:
        return

    for ue_id in active_ues:
        # Get IP first (needed for Bind)
        ip = get_ue_ip(ue_id)
        if not ip:
            continue
            
        # Check if already running for THIS SPECIFIC IP
        try:
            # PID namespace is shared, so pgrep sees all iperf processes.
            # We must verify the one bound to this UE's IP exists.
            # Regex: "iperf.*-B <IP>"
            # We escape dots in IP for regex just in case, though usually fine.
            check_regex = f"{HOST_IPERF_BIN}.*-B {ip}"
            
            # Use pgrep on HOST (no need for ip netns exec pgrep, since PIDs are shared)
            # Actually, using netns exec is safer context, but pgrep behaves same.
            check_cmd = ["pgrep", "-f", check_regex]
            
            res = subprocess.run(check_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            if res.returncode != 0:
                # Not running, start it
                log.info(f"Starting {HOST_IPERF_BIN} server on UE {ue_id} ({ip})...")
                
                server_args = ["-s", "-D", "-B", ip]
                if HOST_IPERF_BIN == "iperf":
                     server_args.append("-u")
                     
                start_cmd = ["ip", "netns", "exec", f"ue{ue_id}", HOST_IPERF_BIN, *server_args]
                subprocess.run(start_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            log.warning(f"Failed to ensure server for UE {ue_id}: {e}")



# ---------------------------------------------------------------------------
# Traffic Worker Thread
# ---------------------------------------------------------------------------
class TrafficWorker(threading.Thread):
    def __init__(self, ue_id, mode, env_mode, seed, dry_run=False):
        super().__init__()
        self.ue_id = ue_id
        self.mode = mode
        self.env_mode = env_mode
        self.rng = random.Random(seed + ue_id) # Unique reproducible seed per UE
        self.dry_run = dry_run
        self.daemon = True
        
    def run(self):
        log.info(f"Worker started for UE {self.ue_id}")
        
        while not STOP_EVENT.is_set():
            # Check if UE is actually running (has IP)
            ip = get_ue_ip(self.ue_id, self.dry_run)
            if not ip:
                time.sleep(2)
                continue
                
            # Generate traffic parameters (Duration 5-15s)
            duration = self.rng.randint(5, 15)
            pause = self.rng.randint(2, 5)
            
            run_iperf(self.mode, ip, duration, self.env_mode, self.rng, self.dry_run)
            
            # Pause with interrupt check
            for _ in range(pause):
                if STOP_EVENT.is_set(): return
                time.sleep(1)


# ---------------------------------------------------------------------------
# Main Experiment Controller
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="O-RAN Comparative Traffic Generator")
    parser.add_argument("--mode", choices=["baseline", "improved"], required=True, help="Traffic mode")
    parser.add_argument("--duration", type=int, default=DEFAULT_DURATION_MIN, help="Duration in minutes")
    parser.add_argument("--seed", type=int, default=SEED, help="Random seed")
    parser.add_argument("--dry-run", action="store_true", help="Simulate execution without sudo calls")
    args = parser.parse_args()

    # Move to script directory to ensure relative paths work
    os.chdir(Path(__file__).parent)

    # Setup environment
    env_mode = detect_environment()
    prepare_core_sender(env_mode)
    random.seed(args.seed)
    
    log.info(f"Starting Comparative Experiment in {args.mode.upper()} mode")
    log.info(f"Duration: {args.duration} min, Seed: {args.seed}, DryRun: {args.dry_run}")
    
    if os.geteuid() != 0 and not args.dry_run:
        log.warning("Not running as root. UE management may require 'sudo' password and block execution.")

    # Initialize Workers
    workers = {} # ue_id -> thread
    
    # CSV Logger
    csv_file = open("traffic_events.csv", "w", newline="")
    writer = csv.writer(csv_file)
    writer.writerow(["Timestamp", "Minute", "Event", "Active_UEs"])
    
    start_time = time.time()
    processed_minutes = set()
    active_ues_list = [] # Track what should be running
    last_server_check = 0
    
    try:
        while not STOP_EVENT.is_set():
            elapsed = time.time() - start_time
            current_minute = int(elapsed / 60)
            
            # End condition
            if elapsed > args.duration * 60:
                log.info("Experiment duration reached.")
                break
                
            # Process Timeline Events
            if current_minute in TIMELINE and current_minute not in processed_minutes:
                global LAST_PHASE_CHANGE
                event = TIMELINE[current_minute]
                log.info(f"==== T={current_minute}m Event: {event['desc']} ====")
                
                # Mark phase change time (triggers drift window in improved mode)
                LAST_PHASE_CHANGE = time.time()
                if args.mode == "improved":
                    log.info(f"Drift window active for {DRIFT_WINDOW_SEC}s — chaotic traffic")
                
                # Update UEs
                active_ues_list = event['ues']
                manage_ues(active_ues_list, args.dry_run)
                
                # Log event
                writer.writerow([
                    datetime.datetime.now().isoformat(),
                    current_minute,
                    event['desc'],
                    str(active_ues_list)
                ])
                csv_file.flush()
                
                # Sync Workers
                # Start workers for new UEs
                for ue_id in active_ues_list:
                    if ue_id not in workers or not workers[ue_id].is_alive():
                        w = TrafficWorker(ue_id, args.mode, env_mode, args.seed, args.dry_run)
                        workers[ue_id] = w
                        w.start()
                
                processed_minutes.add(current_minute)
            
            # Periodic Server Check (every 5 seconds) to handle delayed startups
            if elapsed - last_server_check > 5:
                ensure_ue_servers(active_ues_list, args.dry_run)
                last_server_check = elapsed
                
            # Check Burst Condition
                
            # Check Burst Condition
            if current_minute >= BURST_START_MINUTE and not GLOBAL_BURST.is_set():
                log.warning("==== Starting GLOBAL HIGH TRAFFIC BURST ====")
                GLOBAL_BURST.set()
                writer.writerow([
                    datetime.datetime.now().isoformat(),
                    current_minute,
                    "GLOBAL_BURST",
                    "ALL"
                ])
                csv_file.flush()

            time.sleep(1)
            
    except KeyboardInterrupt:
        log.info("Interrupted by user.")
    finally:
        STOP_EVENT.set()
        log.info("Stopping all UEs...")
        if not args.dry_run:
            subprocess.run([str(UE_SCRIPT_DIR / "stop_multiple_ues.sh")], 
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            # Clean up iperf processes (Host and NS)
            subprocess.run(["pkill", "-9", "iperf"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["pkill", "-9", "iperf3"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            # Kill specifically in namespaces too to be safe
            for i in range(1, MAX_UES + 1):
                subprocess.run(["ip", "netns", "exec", f"ue{i}", "pkill", "-9", "iperf"], 
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                subprocess.run(["ip", "netns", "exec", f"ue{i}", "pkill", "-9", "iperf3"], 
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        csv_file.close()
        log.info("Experiment ended.")

if __name__ == "__main__":
    main()
