"""
gesture_logger.py — records every gesture event to a CSV file.
This is what turns the gesture controller into a data source you can
analyze, instead of just a control tool.
"""

import csv
import os
from datetime import datetime

LOG_FILE = "gesture_log.csv"


def init_log():
    """Create the log file with headers if it doesn't already exist."""
    if not os.path.exists(LOG_FILE):
        with open(LOG_FILE, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "mode", "gesture", "action", "value"])


def log_event(mode, gesture, action, value=""):
    """
    mode:    'desktop' or 'presentation'
    gesture: e.g. 'index_only', 'index_middle', 'thumb_only'
    action:  e.g. 'volume', 'brightness', 'play_pause', 'next_slide'
    value:   optional numeric value (e.g. volume percent), else blank
    """
    with open(LOG_FILE, "a", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([datetime.now().isoformat(timespec="seconds"), mode, gesture, action, value])