import sqlite3

def check_db():
    conn = sqlite3.connect('app_data.db')
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    for row in cursor.fetchall():
        table_name = row[0]
        cursor.execute(f"PRAGMA table_info({table_name});")
        print(f"app_data.db - {table_name}: {[r[1] for r in cursor.fetchall()]}")
    conn.close()

    conn = sqlite3.connect('production_data.db')
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    for row in cursor.fetchall():
        table_name = row[0]
        cursor.execute(f"PRAGMA table_info({table_name});")
        print(f"production_data.db - {table_name}: {[r[1] for r in cursor.fetchall()]}")
    conn.close()

if __name__ == '__main__':
    check_db()
