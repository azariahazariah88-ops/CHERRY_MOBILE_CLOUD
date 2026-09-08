import sqlite3, os

# All databases to clean
dbs = [
    'airgauge_master.db',
    'app_data.db',
    'component_setup.db',
    'customers.db',
    'employee_master.db',
    'items.db',
    'machine_master.db',
    'process_master.db',
    'production_data.db',
]

for db in dbs:
    if not os.path.exists(db):
        print(f'SKIP (not found): {db}')
        continue

    conn = sqlite3.connect(db)
    cur = conn.cursor()

    # Get all user tables (skip sqlite internal tables)
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
    tables = [r[0] for r in cur.fetchall()]

    for t in tables:
        cur.execute(f'DELETE FROM "{t}"')
        print(f'  Cleared: {db} -> {t}')

    # Reset autoincrement counters (table may not exist in all DBs)
    try:
        cur.execute("DELETE FROM sqlite_sequence WHERE 1=1")
    except sqlite3.OperationalError:
        pass

    conn.commit()
    # Shrink the file (must be outside transaction)
    conn.isolation_level = None
    conn.execute('VACUUM')
    conn.close()
    print(f'OK: {db}')

print('\nAll databases wiped and vacuumed. Ready for fresh install packaging.')
