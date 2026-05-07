#!/usr/bin/env python3
import sqlite3
import os

print(f"Current directory: {os.getcwd()}")
db_path = "ev_charging.db"
print(f"Database path: {db_path}")
print(f"Database exists: {os.path.exists(db_path)}")

conn = sqlite3.connect(db_path)
c = conn.cursor()

# Get list of tables
c.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = c.fetchall()
print(f"\nTables in database: {tables}")

if ('zones',) in tables:
    c.execute("SELECT COUNT(*) FROM zones")
    count = c.fetchone()[0]
    print(f"Zone count: {count}")
    if count > 0:
        c.execute("SELECT id, name FROM zones LIMIT 5")
        zones = c.fetchall()
        print(f"First zones: {zones}")
else:
    print("Zones table not found!")

conn.close()
