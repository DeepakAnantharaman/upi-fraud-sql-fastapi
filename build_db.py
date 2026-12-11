"""build_db.py: creates fraud.db (schema, synthetic data, views). Run: python build_db.py
All data is made up (random seed 42), so the results are the same on every computer."""
import datetime as dt
import random
import sqlite3
from pathlib import Path

ROOT = Path(__file__).parent
DB_PATH = ROOT / "fraud.db"
START = dt.datetime(2026, 11, 1)
DAYS = 30
FIRST = ["Aarav", "Priya", "Rahul", "Sneha", "Vikram", "Anjali", "Karthik", "Divya", "Arjun", "Meera", "Rohit", "Kavya", "Suresh", "Lakshmi", "Manoj", "Pooja"]
LAST = ["Sharma", "Iyer", "Reddy", "Nair", "Patel", "Gupta", "Kumar", "Shetty", "Tiwari", "Menon", "Rao", "Das"]
CITIES = ["Chennai", "Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Kolkata", "Kochi"]
HOUR_WEIGHTS = [1, 1, 1, 1, 1, 2, 3, 5, 7, 8, 9, 9, 9, 8, 8, 8, 9, 10, 10, 10, 9, 7, 4, 2]   # busy in the day, quiet at night


def ts(d):
    return d.strftime("%Y-%m-%d %H:%M:%S")


def make_data(rng):
    customers = [(i, f"{rng.choice(FIRST)} {rng.choice(LAST)}", rng.choice(CITIES), rng.choices(["min", "full"], [3, 7])[0],
                  (START - dt.timedelta(days=rng.randint(30, 700))).strftime("%Y-%m-%d"), "active") for i in range(1, 1001)]
    devices = [(f"D{c[0]:04d}", c[0], c[4] + " 09:00:00") for c in customers]
    payees = [(i, f"shop{i:03d}@fakebank", "merchant") for i in range(1, 401)] + \
             [(i, f"user{i:04d}@fakebank", "person") for i in range(401, 1001)]
    mules = rng.sample(range(401, 1001), 15)                       # person accounts that collect stolen money
    shops = [p[0] for p in payees if p[2] == "merchant"]
    people = [p[0] for p in payees if p[2] == "person" and p[0] not in mules]
    favourites = {c[0]: rng.sample(shops, 4) + rng.sample(people, 1) for c in customers}   # most payments go to shops

    txns = []                                                      # (ts, customer, payee, device, amount, is_fraud)
    for _ in range(20000):                                         # normal behaviour
        cid = rng.randint(1, 1000)
        payee = rng.choice(favourites[cid]) if rng.random() < 0.7 else rng.choice(shops if rng.random() < 0.75 else people)
        when = START + dt.timedelta(days=rng.randrange(DAYS), hours=rng.choices(range(24), HOUR_WEIGHTS)[0],
                                    minutes=rng.randrange(60), seconds=rng.randrange(60))
        amount = round(min(max(rng.lognormvariate(6.2, 0.9), 20), 20000), 2)
        txns.append((ts(when), cid, payee, f"D{cid:04d}", amount, 0))

    for k, cid in enumerate(rng.sample(range(1, 1001), 40), start=1):   # account takeover: new phone, night, burst, big amounts
        start = START + dt.timedelta(days=rng.randint(3, 29), hours=rng.randint(0, 4), minutes=rng.randrange(60))
        dev = f"ATK{k:03d}"
        devices.append((dev, cid, ts(start)))
        targets = rng.sample(mules, rng.randint(1, 2))
        when = start
        for _ in range(rng.randint(3, 6)):
            txns.append((ts(when), cid, rng.choice(targets), dev, float(rng.randrange(8000, 40001, 100)), 1))
            when += dt.timedelta(minutes=rng.randint(1, 5))

    for mule in mules:                                             # scam: many victims pay one mule within about 6 days
        burst_start = rng.randrange(DAYS - 6)
        for cid in rng.sample(range(1, 1001), rng.randint(10, 25)):
            when = START + dt.timedelta(days=burst_start + rng.randrange(6), hours=rng.randint(9, 21), minutes=rng.randrange(60), seconds=rng.randrange(60))
            txns.append((ts(when), cid, mule, f"D{cid:04d}", float(rng.randrange(2000, 15001, 100)), 1))

    txns.sort()
    blocklist = [(m, "Confirmed mule account", ts(START + dt.timedelta(days=20))) for m in mules[:5]]   # analysts block 5 of the 15 on day 20
    return customers, devices, payees, txns, blocklist


def build(db_path=DB_PATH, seed=42):
    db_path = Path(db_path)
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    con.executescript((ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))
    customers, devices, payees, txns, blocklist = make_data(random.Random(seed))
    con.executemany("INSERT INTO customers VALUES (?,?,?,?,?,?)", customers)
    con.executemany("INSERT INTO devices VALUES (?,?,?)", devices)
    con.executemany("INSERT INTO payees VALUES (?,?,?)", payees)
    con.executemany("INSERT INTO transactions (txn_ts, customer_id, payee_id, device_id, amount, is_fraud) VALUES (?,?,?,?,?,?)", txns)
    con.executemany("INSERT INTO blocklist VALUES (?,?,?)", blocklist)
    con.executescript((ROOT / "sql" / "views.sql").read_text(encoding="utf-8"))
    con.commit()
    n, f = con.execute("SELECT COUNT(*), SUM(is_fraud) FROM transactions").fetchone()
    con.close()
    return db_path, n, f


if __name__ == "__main__":
    path, n, f = build()
    print(f"Built {path.name}: {n:,} transactions, {f} fraud ({100 * f / n:.1f}%)")
