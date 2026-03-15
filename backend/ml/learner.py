from datetime import datetime, timedelta
from .storage import get_hourly_stats

THRESHOLD = 60  # probability threshold for ON

def probability_on(hour: int) -> int:
    stats = {h: (on_c, off_c) for h, on_c, off_c in get_hourly_stats()}
    on_c, off_c = stats.get(hour, (0, 0))
    total = on_c + off_c
    if total == 0:
        return 0
    return int((on_c / total) * 100)

def auto_decision() -> str:
    hour = datetime.now().hour
    return "ON" if probability_on(hour) >= THRESHOLD else "OFF"

def active_hours_chart():
    labels, values = [], []
    for h in range(24):
        p = probability_on(h)
        if p >= THRESHOLD:
            labels.append(f"{h:02d}:00")
            values.append(p)
    if not labels:
        labels, values = ["--"], [0]
    return {"labels": labels, "values": values}

def intensity_timeline():
    now = datetime.now()
    base = probability_on(now.hour)
    labels, values = [], []
    for i in range(11, -1, -1):
        t = now - timedelta(minutes=5*i)
        labels.append(t.strftime("%H:%M"))
        v = max(0, min(100, base + (i % 5 - 2) * 3))
        values.append(v)
    return {"labels": labels, "values": values}

def usage_pattern():
    labels = [f"{h:02d}:00" for h in range(24)]
    values = [1 if probability_on(h) >= THRESHOLD else 0 for h in range(24)]
    return {"labels": labels, "values": values}

def peak_time_text():
    peaks = [h for h in range(24) if probability_on(h) >= 70]
    if not peaks:
        return "--"
    ranges = []
    start = prev = peaks[0]
    for h in peaks[1:]:
        if h == prev + 1:
            prev = h
        else:
            ranges.append((start, prev))
            start = prev = h
    ranges.append((start, prev))
    return " & ".join([f"{a:02d}:00–{b+1:02d}:00" for a, b in ranges])

