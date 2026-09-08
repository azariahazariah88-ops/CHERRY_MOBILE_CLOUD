import sqlite3, os

dbs_tables = {
    'airgauge_master.db':   ['airgauges', 'airgauge_master'],
    'app_data.db':          ['setup_info', 'cherry_service_usage'],
    'component_setup.db':   ['component_setup'],
    'customers.db':         ['customers'],
    'employee_master.db':   ['employee_master'],
    'items.db':             ['items'],
    'machine_master.db':    ['machine_master'],
    'process_master.db':    ['process_master'],
    'production_data.db':   ['measurements'],
}

for db, tables in dbs_tables.items():
    print(f'\n=== {db} ===')
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    for t in tables:
        cur.execute(f'SELECT * FROM "{t}" LIMIT 5')
        rows = cur.fetchall()
        if rows:
            print(f'  [{t}] columns: {list(rows[0].keys())}')
            for r in rows:
                print(f'    {dict(r)}')
        else:
            print(f'  [{t}] empty')
    conn.close()
