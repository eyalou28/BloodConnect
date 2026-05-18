import sqlite3
import os

db_path = 'db.sqlite3'
if not os.path.exists(db_path):
    print(f"Error: {db_path} not found.")
else:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("UPDATE miniprojet_demandeurgente SET delai = '2026-12-31' WHERE delai LIKE '2004-%';")
    print(f"Updated {cursor.rowcount} rows in miniprojet_demandeurgente.")
    conn.commit()
    conn.close()
