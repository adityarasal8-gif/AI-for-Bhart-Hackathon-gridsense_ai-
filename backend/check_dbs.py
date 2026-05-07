#!/usr/bin/env python3
import sqlite3

for db_path in ["D:\\gridsense-ai\\ev_charging.db", "D:\\gridsense-ai\\backend\\ev_charging.db"]:
    print(f"\n=== Checking {db_path} ===")
    try:
        conn = sqlite3.connect(db_path)
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM zones")
        count = c.fetchone()[0]
        print(f"Zone count: {count}")
        if count > 0:
            c.execute("SELECT id, name FROM zones LIMIT 3")
            zones = c.fetchall()
            print(f"Sample zones: {zones}")
        conn.close()
    except Exception as e:
        print(f"Error: {e}")
