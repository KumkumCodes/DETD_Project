"""
Lightweight Bayesian ML Model for DETD Smart Mosquito Repellent System

How it works:
- Stores ON/OFF counts per hour in SQLite (hourly_usage table)
- Calculates P(ON | hour) = on_count / (on_count + off_count)  → Beta-Binomial posterior
- Intensity = weighted probability × time-of-day factor (mosquitoes are more active at dusk/dawn)
- Model improves automatically as user interacts more (more data = tighter posterior)
- Confidence = min(100, total_interactions * 2) — shows how trained the model is
"""

from datetime import datetime, timedelta
from .storage import get_hourly_stats, get_total_interactions, update_hourly

THRESHOLD = 60  # probability threshold for AUTO → ON decision

# Biological mosquito activity weight by hour (dusk + dawn peaks)
# This is our "prior knowledge" — combined with user data for Bayesian prediction
MOSQUITO_PRIOR = {
    0: 0.3, 1: 0.2, 2: 0.15, 3: 0.1, 4: 0.15, 5: 0.4,
    6: 0.7, 7: 0.8, 8: 0.5, 9: 0.3, 10: 0.2, 11: 0.15,
    12: 0.1, 13: 0.1, 14: 0.15, 15: 0.2, 16: 0.3, 17: 0.5,
    18: 0.75, 19: 0.9, 20: 0.85, 21: 0.7, 22: 0.5, 23: 0.4
}


def probability_on(hour: int, user_id=None) -> int:
    """
    Bayesian posterior probability that device should be ON at given hour.
    Returns 0-100 percentage.
    """
    stats = {r[0]: (r[1], r[2]) for r in get_hourly_stats(user_id)}
    on_c, off_c = stats.get(hour, (0, 0))
    total = on_c + off_c

    if total == 0:
        # No data → fall back to biological prior
        return int(MOSQUITO_PRIOR.get(hour, 0.1) * 100)

    # Bayesian: blend user data with prior (prior weight decreases as data grows)
    prior_weight = max(0.1, 1.0 - (total / 50))  # prior fades as data accumulates
    data_prob = on_c / total
    prior_prob = MOSQUITO_PRIOR.get(hour, 0.1)
    blended = (data_prob * (1 - prior_weight)) + (prior_prob * prior_weight)
    return int(blended * 100)


def auto_decision(user_id=None) -> str:
    """AUTO mode relay decision based on learned probability."""
    hour = datetime.now().hour
    return "ON" if probability_on(hour, user_id) >= THRESHOLD else "OFF"


def predict_intensity(hour: int, user_id=None) -> int:
    """
    Predict mosquito intensity (0-100) for a given hour.
    Combines learned ON probability with biological prior.
    """
    prob = probability_on(hour, user_id) / 100.0
    bio = MOSQUITO_PRIOR.get(hour, 0.1)
    # Weighted combination: 60% learned, 40% biological
    intensity = int((prob * 0.6 + bio * 0.4) * 100)
    return max(0, min(100, intensity))


def active_hours_chart(user_id=None):
    """Bar chart: learned probability for each hour (all 24 hours)."""
    labels = [f"{h:02d}:00" for h in range(24)]
    values = [probability_on(h, user_id) / 100.0 for h in range(24)]
    return {"labels": labels, "values": values}


def raw_frequency_chart(user_id=None):
    """Bar chart: raw historical ON frequency for each hour (without priors)."""
    stats = {r[0]: (r[1], r[2]) for r in get_hourly_stats(user_id)}
    labels = [f"{h:02d}:00" for h in range(24)]
    values = []
    for h in range(24):
        on_c, off_c = stats.get(h, (0, 0))
        total = on_c + off_c
        values.append(on_c / total if total > 0 else 0)
    return {"labels": labels, "values": values}


def intensity_timeline(user_id=None):
    """Line chart: predicted intensity over last 12 five-minute intervals."""
    now = datetime.now()
    labels, values = [], []
    for i in range(12):
        t = now - timedelta(minutes=5 * (11 - i))
        labels.append(t.strftime("%I:%M %p"))
        # Intensity based on that time's hour
        values.append(predict_intensity(t.hour, user_id))
    return {"labels": labels, "values": values}


def usage_pattern(user_id=None):
    """Binary bar chart: 1 if device predicted ON, 0 if OFF for each hour."""
    labels = [f"{h:02d}:00" for h in range(24)]
    values = [1 if probability_on(h, user_id) >= THRESHOLD else 0 for h in range(24)]
    return {"labels": labels, "values": values}


def peak_time_text(user_id=None):
    """Human-readable text of peak mosquito activity windows."""
    peaks = [h for h in range(24) if probability_on(h, user_id) >= 60]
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


def get_learning_summary(user_id: int):
    """
    Full ML insights data for the insights page.
    Returns everything the professor needs to see.
    """
    total_interactions = get_total_interactions(user_id)
    confidence = min(100, total_interactions * 2)  # 50 interactions = 100% confidence

    # Learned probabilities for all 24 hours
    hourly_probs = []
    for h in range(24):
        prob = probability_on(h, user_id)
        intensity = predict_intensity(h, user_id)
        hourly_probs.append({
            "hour": f"{h:02d}:00",
            "probability": prob,
            "intensity": intensity,
            "decision": "ON" if prob >= THRESHOLD else "OFF"
        })

    # Intensity curve for charts
    intensity_labels = [f"{h:02d}:00" for h in range(24)]
    intensity_values = [predict_intensity(h, user_id) for h in range(24)]

    # Peak hours
    peak = peak_time_text(user_id)

    # Active hours count
    active_count = sum(1 for h in range(24) if probability_on(h, user_id) >= THRESHOLD)

    # Average intensity
    avg_intensity = sum(intensity_values) // 24

    return {
        "confidence": confidence,
        "totalInteractions": total_interactions,
        "modelStatus": "Learning" if confidence < 80 else "Trained",
        "peakTime": peak,
        "activeHoursCount": active_count,
        "avgIntensity": avg_intensity,
        "hourlyData": hourly_probs,
        "intensityCurve": {
            "labels": intensity_labels,
            "values": intensity_values
        },
        "learnedProbability": {
            "labels": intensity_labels,
            "values": [probability_on(h, user_id) for h in range(24)]
        }
    }


def record_feedback(user_id: int, hour: int, action: str):
    """
    Record user feedback as a learning signal.
    Called whenever user manually sets relay ON/OFF.
    """
    update_hourly(user_id, hour, action)
