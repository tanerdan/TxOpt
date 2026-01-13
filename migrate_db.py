"""
Veritabani migration scripti
settings_json sutununu ekler
"""
import sqlite3
import os

db_path = os.path.join(os.path.dirname(__file__), 'app.db')

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Sutun var mi kontrol et
    cursor.execute("PRAGMA table_info(optimization_results)")
    columns = [col[1] for col in cursor.fetchall()]

    if 'settings_json' not in columns:
        cursor.execute('ALTER TABLE optimization_results ADD COLUMN settings_json TEXT')
        conn.commit()
        print("settings_json sutunu eklendi!")
    else:
        print("settings_json sutunu zaten mevcut.")

    conn.close()
else:
    print(f"Veritabani bulunamadi: {db_path}")
