"""
Run:  python setup_db.py
"""
import os
import sqlite3

DB = "smarthomehub.db"

if os.path.exists(DB):
    os.remove(DB)                       # start from a clean database every time

con = sqlite3.connect(DB)
con.execute("PRAGMA foreign_keys = ON")
for script in ("schema.sql", "data.sql"):
    with open(script, encoding="utf-8") as f:
        con.executescript(f.read())
    print(f"ran {script}")

# 1) Referential integrity: lists every row whose foreign key points nowhere
bad = con.execute("PRAGMA foreign_key_check").fetchall()
print("foreign key violations:", len(bad))

# 2) Row counts per table
tables = ["CUSTOMER", "PLAN", "HUB", "DEVICE", "S_CAMERA", "S_LOCK", "THERMOSTAT",
          "READING", "EVENT", "RULE", "ACTION", "TRIGGER", "EXECUTES", "IS_ACTIVATED_BY"]
for t in tables:
    n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    print(f"  {t:<16} {n:>4} rows")

con.close()
print(f"\n{DB} is ready.")
