"""
Seeds realistic demo data into hourly_usage for a given user.
This gives the ML model something to start with for the demo.
As the user interacts, their real data blends with this seed.
"""

from .storage import get_hourly_stats, _connect, get_total_interactions

# Realistic mosquito-active hours (dawn + dusk pattern)
SEED_DATA = {
    0: (2, 8),   1: (1, 9),   2: (1, 10),  3: (0, 10),
    4: (2, 8),   5: (8, 4),   6: (12, 2),  7: (10, 3),
    8: (6, 6),   9: (3, 8),   10: (2, 10), 11: (1, 10),
    12: (1, 10), 13: (1, 10), 14: (2, 9),  15: (3, 8),
    16: (4, 7),  17: (7, 4),  18: (11, 2), 19: (14, 1),
    20: (12, 2), 21: (9, 4),  22: (5, 6),  23: (3, 8),
}


def seed_if_empty(user_id=1):
    """Seed demo data for a user if they have no interactions yet."""
    total = get_total_interactions(user_id)
    if total > 0:
        return  # already has data, skip

    con = _connect()
    cur = con.cursor()

    for hour, (on_count, off_count) in SEED_DATA.items():
        cur.execute(
            "INSERT OR REPLACE INTO hourly_usage (user_id, hour, on_count, off_count) VALUES (?, ?, ?, ?)",
            (user_id, hour, on_count, off_count)
        )

    con.commit()
    con.close()


def seed_for_user(user_id: int):
    """Called when a new user signs up — gives them starting demo data."""
    seed_if_empty(user_id)
