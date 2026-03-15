"""
ml package for DETD (Smart Mosquito Repellent System)

Purpose:
- Store user feedback/events (storage.py)
- Seed initial/demo learning data (fake_seed.py)
- Provide "learning + prediction" helpers (learner.py)

This file exposes stable imports for app.py like:
from ml import init_db, seed_if_empty, auto_decision, active_hours_chart, intensity_timeline, usage_pattern, peak_time_text
"""

from .storage import init_db, log_event, update_hourly
from .fake_seed import seed_if_empty
from .learner import (
    auto_decision,
    active_hours_chart,
    raw_frequency_chart,
    intensity_timeline,
    usage_pattern,
    peak_time_text,
)

__all__ = [
    "init_db",
    "_connect",
    "log_event",
    "update_hourly",
    "seed_if_empty",
    "auto_decision",
    "active_hours_chart",
    "raw_frequency_chart",
    "intensity_timeline",
    "usage_pattern",
    "peak_time_text",
]

