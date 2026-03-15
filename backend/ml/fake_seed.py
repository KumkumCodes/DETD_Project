from .storage import get_hourly_stats, _connect

FAKE_ON_HOURS = list(range(5, 9)) + list(range(18, 22))

def seed_if_empty():
    rows = get_hourly_stats()
    total = sum(r[1] + r[2] for r in rows)
    if total > 0:
        return

    con = _connect()
    cur = con.cursor()

    for h in range(24):
        if h in FAKE_ON_HOURS:
            cur.execute("UPDATE hourly_stats SET on_count = on_count + 12 WHERE hour = ?", (h,))
        else:
            cur.execute("UPDATE hourly_stats SET off_count = off_count + 8 WHERE hour = ?", (h,))

    con.commit()
    con.close()

