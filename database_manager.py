# ═══════════════════════════════════════════════════════════════════════════════
# database_manager.py — Centralized Database Access Layer for Cherry SPC
# ═══════════════════════════════════════════════════════════════════════════════
#
# This module extracts all SQLite connection logic, table creation, CRUD
# operations, and migration code from CHERRY_SPC.py into a single, testable
# module. All pages in the application should use the global `db` instance
# instead of raw sqlite3.connect() calls.
#
# Usage:
#   from database_manager import DatabaseManager
#   db = DatabaseManager(data_path)
#   db.init_all_databases()
#
# ═══════════════════════════════════════════════════════════════════════════════

import os
import json
import sqlite3


class DatabaseManager:
    """Centralized database access for Cherry SPC.

    Every method opens its own connection, executes the query, and closes it.
    This avoids stale-connection bugs in long-running desktop applications.
    """

    # --- Cherry Service Accounts (hardcoded, give one to each customer) ---
    CHERRY_SERVICE_ACCOUNTS = {
        "CHERRY-SVC-001": "Svc@Cherry#579",
        "CHERRY-SVC-002": "Svc@Cherry#938",
        "CHERRY-SVC-003": "Svc@Cherry#427",
        "CHERRY-SVC-004": "Svc@Cherry#766",
        "CHERRY-SVC-005": "Svc@Cherry#095",
        "CHERRY-SVC-006": "Svc@Cherry#624",
        "CHERRY-SVC-007": "Svc@Cherry#813",
        "CHERRY-SVC-008": "Svc@Cherry#722",
        "CHERRY-SVC-009": "Svc@Cherry#091",
        "CHERRY-SVC-010": "Svc@Cherry#400",
        "cherryservice": "cherry@service",
    }
    MAX_CHERRY_USES = 3

    # Database file constants
    DB_APP_DATA = "app_data.db"
    DB_EMPLOYEE = "employee_master.db"
    DB_MACHINE = "machine_master.db"
    DB_CUSTOMER = "customers.db"
    DB_ITEM = "items.db"
    DB_PROCESS = "process_master.db"
    DB_COMPONENT = "component_setup.db"
    DB_AIRGAUGE = "airgauge_master.db"
    DB_PRODUCTION = "production_data.db"

    def __init__(self, data_path_fn):
        """
        Args:
            data_path_fn: A callable that takes a relative filename and returns
                          its absolute path (e.g., the existing `data_path` function).
        """
        self._data_path = data_path_fn

    # ─────────────────────────────────────────────────────────────────────────
    # Internal Helpers
    # ─────────────────────────────────────────────────────────────────────────
    def _connect(self, db_name):
        """Returns a new connection to the named database."""
        return sqlite3.connect(self._data_path(db_name))

    def _execute(self, db_name, sql, params=(), fetchone=False, fetchall=False,
                 row_factory=None, commit=False):
        """
        Generic execute helper. Opens a connection, runs the SQL, and closes.
        Returns cursor result based on fetch flags.
        """
        conn = self._connect(db_name)
        if row_factory:
            conn.row_factory = row_factory
        cursor = conn.cursor()
        cursor.execute(sql, params)
        result = None
        if fetchone:
            result = cursor.fetchone()
        elif fetchall:
            result = cursor.fetchall()
        if commit:
            conn.commit()
        conn.close()
        return result

    # ═════════════════════════════════════════════════════════════════════════
    # DATABASE INITIALIZATION (Table Creation + Migration)
    # ═════════════════════════════════════════════════════════════════════════
    def init_all_databases(self):
        """Initialize all database tables. Safe to call multiple times."""
        self._init_app_data_db()
        self._init_employee_db()
        self._init_machine_db()
        self._init_customer_db()
        self._init_item_db()
        self._init_process_db()
        self._init_component_db()
        self._init_airgauge_db()
        self._init_production_db()

        # Run backward-compat migrations
        self._port_v1_tables_to_separate()
        self._port_v1_airgauge_config()
        self._migrate_json_to_sqlite()
        self._migrate_airgauge_config_json()

    def _init_app_data_db(self):
        conn = self._connect(self.DB_APP_DATA)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS setup_info (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_name TEXT,
                address TEXT,
                admin_password TEXT,
                admin_name TEXT
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cherry_service_usage (
                cherry_id TEXT PRIMARY KEY,
                use_count INTEGER DEFAULT 0
            )
        """)
        # Migration: add admin_name column if missing
        try:
            cursor.execute("SELECT admin_name FROM setup_info LIMIT 1")
        except sqlite3.OperationalError:
            try:
                cursor.execute("ALTER TABLE setup_info ADD COLUMN admin_name TEXT")
            except:
                pass
        conn.commit()
        conn.close()

    def _init_employee_db(self):
        conn = self._connect(self.DB_EMPLOYEE)
        conn.cursor().execute("""
            CREATE TABLE IF NOT EXISTS employee_master (
                id TEXT PRIMARY KEY,
                name TEXT,
                description TEXT,
                phone TEXT
            )
        """)
        conn.commit()
        conn.close()

    def _init_machine_db(self):
        conn = self._connect(self.DB_MACHINE)
        conn.cursor().execute("""
            CREATE TABLE IF NOT EXISTS machine_master (
                code TEXT PRIMARY KEY,
                name TEXT,
                description TEXT
            )
        """)
        conn.commit()
        conn.close()

    def _init_customer_db(self):
        conn = self._connect(self.DB_CUSTOMER)
        conn.cursor().execute("""
            CREATE TABLE IF NOT EXISTS customers (
                code TEXT PRIMARY KEY,
                name TEXT,
                description TEXT,
                email TEXT,
                phone TEXT
            )
        """)
        conn.commit()
        conn.close()

    def _init_item_db(self):
        conn = self._connect(self.DB_ITEM)
        conn.cursor().execute("""
            CREATE TABLE IF NOT EXISTS items (
                code TEXT PRIMARY KEY,
                drawing_no TEXT,
                name TEXT,
                revision_no TEXT
            )
        """)
        conn.commit()
        conn.close()

    def _init_process_db(self):
        conn = self._connect(self.DB_PROCESS)
        conn.cursor().execute("""
            CREATE TABLE IF NOT EXISTS process_master (
                id TEXT PRIMARY KEY,
                name TEXT,
                description TEXT
            )
        """)
        conn.commit()
        conn.close()

    def _init_component_db(self):
        conn = self._connect(self.DB_COMPONENT)
        cursor = conn.cursor()
        try:
            cursor.execute("PRAGMA table_info(component_setup)")
            columns = [info[1] for info in cursor.fetchall()]

            if columns and "drawing_value" not in columns:
                # Table exists but uses old schema — migrate it
                cursor.execute("""
                    CREATE TABLE component_setup_new (
                        airgauge_id TEXT,
                        channel TEXT,
                        drawing_value TEXT,
                        properties TEXT,
                        PRIMARY KEY(airgauge_id, channel, drawing_value)
                    )
                """)
                cursor.execute("SELECT airgauge_id, channel, properties FROM component_setup")
                rows = cursor.fetchall()
                for r in rows:
                    try:
                        props = json.loads(r[2])
                        dv = props.get("drawing_value", "DEFAULT")
                    except:
                        dv = "DEFAULT"
                    cursor.execute(
                        "INSERT INTO component_setup_new (airgauge_id, channel, drawing_value, properties) VALUES (?, ?, ?, ?)",
                        (r[0], r[1], dv, r[2])
                    )
                cursor.execute("DROP TABLE component_setup")
                cursor.execute("ALTER TABLE component_setup_new RENAME TO component_setup")
            else:
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS component_setup (
                        airgauge_id TEXT,
                        channel TEXT,
                        drawing_value TEXT,
                        properties TEXT,
                        PRIMARY KEY(airgauge_id, channel, drawing_value)
                    )
                """)
        except Exception as e:
            print("DB migration error:", e)
        conn.commit()
        conn.close()

    def _init_airgauge_db(self):
        conn = self._connect(self.DB_AIRGAUGE)
        conn.cursor().execute("""
            CREATE TABLE IF NOT EXISTS airgauges (
                id TEXT PRIMARY KEY,
                name TEXT,
                description TEXT
            )
        """)
        # Also create the airgauge_master table (ip → airgauge_id mapping)
        conn.cursor().execute("""
            CREATE TABLE IF NOT EXISTS airgauge_master (
                ip TEXT PRIMARY KEY,
                airgauge_id TEXT
            )
        """)
        conn.commit()
        conn.close()

    def _init_production_db(self):
        conn = self._connect(self.DB_PRODUCTION)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT,
                date TEXT,
                time TEXT,
                reading TEXT,
                offset TEXT,
                status TEXT,
                airgauge_id TEXT,
                channel TEXT,
                drawing TEXT,
                user_id TEXT,
                component_id TEXT,
                item TEXT,
                machine_id TEXT,
                customer TEXT,
                utl TEXT,
                ltl TEXT,
                upload_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        # Add utl/ltl columns if missing (migration guard)
        try:
            cursor.execute("SELECT utl, ltl FROM measurements LIMIT 1")
        except sqlite3.OperationalError:
            try:
                cursor.execute("ALTER TABLE measurements ADD COLUMN utl TEXT")
                cursor.execute("ALTER TABLE measurements ADD COLUMN ltl TEXT")
            except Exception:
                pass
        conn.commit()
        conn.close()

    # ═════════════════════════════════════════════════════════════════════════
    # EMPLOYEE MASTER CRUD
    # ═════════════════════════════════════════════════════════════════════════
    def get_all_employees(self, exclude_reserved=True):
        """Returns list of dicts with keys: id, name, description, phone."""
        try:
            conn = self._connect(self.DB_EMPLOYEE)
            cursor = conn.cursor()
            if exclude_reserved:
                cursor.execute(
                    "SELECT id, name, description, phone FROM employee_master "
                    "WHERE id NOT IN ('999', '000', '335', 999, 0, 335)"
                )
            else:
                cursor.execute("SELECT id, name, description, phone FROM employee_master")
            rows = cursor.fetchall()
            conn.close()
            return [{"id": r[0], "name": r[1], "description": r[2] or "", "phone": r[3] or ""} for r in rows]
        except Exception:
            return []

    def add_employee(self, id, name, description, phone):
        conn = self._connect(self.DB_EMPLOYEE)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO employee_master (id, name, description, phone) VALUES (?, ?, ?, ?)",
            (id, name, description, phone)
        )
        conn.commit()
        conn.close()

    def update_employee(self, id, name, description, phone, old_id):
        conn = self._connect(self.DB_EMPLOYEE)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE employee_master SET id=?, name=?, description=?, phone=? WHERE id=?",
            (id, name, description, phone, old_id)
        )
        conn.commit()
        conn.close()

    def delete_employee(self, id):
        conn = self._connect(self.DB_EMPLOYEE)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM employee_master WHERE id=?", (id,))
        conn.commit()
        conn.close()

    # ═════════════════════════════════════════════════════════════════════════
    # MACHINE MASTER CRUD
    # ═════════════════════════════════════════════════════════════════════════
    def get_all_machines(self):
        """Returns list of dicts with keys: code, name, description."""
        try:
            conn = self._connect(self.DB_MACHINE)
            cursor = conn.cursor()
            cursor.execute("SELECT code, name, description FROM machine_master")
            rows = cursor.fetchall()
            conn.close()
            return [{"code": r[0], "name": r[1], "desc": r[2] or ""} for r in rows]
        except Exception:
            return []

    def add_machine(self, code, name, description):
        conn = self._connect(self.DB_MACHINE)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO machine_master (code, name, description) VALUES (?, ?, ?)",
            (code, name, description)
        )
        conn.commit()
        conn.close()

    def update_machine(self, code, name, description, old_code):
        conn = self._connect(self.DB_MACHINE)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE machine_master SET code=?, name=?, description=? WHERE code=?",
            (code, name, description, old_code)
        )
        conn.commit()
        conn.close()

    def delete_machine(self, code):
        conn = self._connect(self.DB_MACHINE)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM machine_master WHERE code=?", (code,))
        conn.commit()
        conn.close()

    # ═════════════════════════════════════════════════════════════════════════
    # CUSTOMER MASTER CRUD
    # ═════════════════════════════════════════════════════════════════════════
    def get_all_customers(self):
        """Returns list of dicts with keys: code, name, description, email, phone."""
        try:
            conn = self._connect(self.DB_CUSTOMER)
            cursor = conn.cursor()
            cursor.execute("SELECT code, name, description, email, phone FROM customers")
            rows = cursor.fetchall()
            conn.close()
            return [
                {"code": r[0], "name": r[1] or "", "description": r[2] or "",
                 "email": r[3] or "", "phone": r[4] or ""}
                for r in rows
            ]
        except Exception:
            return []

    def add_customer(self, code, name, description, email, phone):
        conn = self._connect(self.DB_CUSTOMER)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO customers (code, name, description, email, phone) VALUES (?, ?, ?, ?, ?)",
            (code, name, description, email, phone)
        )
        conn.commit()
        conn.close()

    def update_customer(self, code, name, description, email, phone, old_code):
        conn = self._connect(self.DB_CUSTOMER)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE customers SET code=?, name=?, description=?, email=?, phone=? WHERE code=?",
            (code, name, description, email, phone, old_code)
        )
        conn.commit()
        conn.close()

    def delete_customer(self, code):
        conn = self._connect(self.DB_CUSTOMER)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM customers WHERE code=?", (code,))
        conn.commit()
        conn.close()

    # ═════════════════════════════════════════════════════════════════════════
    # ITEM MASTER CRUD
    # ═════════════════════════════════════════════════════════════════════════
    def get_all_items(self):
        """Returns list of dicts with keys: code, drawing, name, revision."""
        try:
            conn = self._connect(self.DB_ITEM)
            cursor = conn.cursor()
            cursor.execute("SELECT code, drawing_no, name, revision_no FROM items")
            rows = cursor.fetchall()
            conn.close()
            return [
                {"code": r[0], "drawing": r[1] or "", "name": r[2] or "", "revision": r[3] or ""}
                for r in rows
            ]
        except Exception:
            return []

    def get_items_code_name(self):
        """Returns list of dicts with keys: code, name (for filter dropdowns)."""
        try:
            conn = self._connect(self.DB_ITEM)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT code, name FROM items")
            result = [dict(r) for r in cursor.fetchall()]
            conn.close()
            return result
        except Exception:
            return []

    def add_item(self, code, drawing_no, name, revision_no):
        conn = self._connect(self.DB_ITEM)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO items (code, drawing_no, name, revision_no) VALUES (?, ?, ?, ?)",
            (code, drawing_no, name, revision_no)
        )
        conn.commit()
        conn.close()

    def update_item(self, code, drawing_no, name, revision_no, old_code):
        conn = self._connect(self.DB_ITEM)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE items SET code=?, drawing_no=?, name=?, revision_no=? WHERE code=?",
            (code, drawing_no, name, revision_no, old_code)
        )
        conn.commit()
        conn.close()

    def delete_item(self, code):
        conn = self._connect(self.DB_ITEM)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM items WHERE code=?", (code,))
        conn.commit()
        conn.close()

    # ═════════════════════════════════════════════════════════════════════════
    # PROCESS MASTER CRUD
    # ═════════════════════════════════════════════════════════════════════════
    def get_all_processes(self):
        """Returns list of dicts with keys: id, name, description."""
        try:
            conn = self._connect(self.DB_PROCESS)
            cursor = conn.cursor()
            cursor.execute("SELECT id, name, description FROM process_master")
            rows = cursor.fetchall()
            conn.close()
            return [{"id": r[0], "name": r[1] or "", "description": r[2] or ""} for r in rows]
        except Exception:
            return []

    def add_process(self, id, name, description):
        conn = self._connect(self.DB_PROCESS)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO process_master (id, name, description) VALUES (?, ?, ?)",
            (id, name, description)
        )
        conn.commit()
        conn.close()

    def update_process(self, id, name, description, old_id):
        conn = self._connect(self.DB_PROCESS)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE process_master SET id=?, name=?, description=? WHERE id=?",
            (id, name, description, old_id)
        )
        conn.commit()
        conn.close()

    def delete_process(self, id):
        conn = self._connect(self.DB_PROCESS)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM process_master WHERE id=?", (id,))
        conn.commit()
        conn.close()

    # ═════════════════════════════════════════════════════════════════════════
    # COMPONENT SETUP CRUD
    # ═════════════════════════════════════════════════════════════════════════
    def load_component_map(self):
        """Load component configuration from SQLite. Returns nested dict:
        {airgauge_id: {channel: {drawing_value: {properties}}}}
        """
        try:
            conn = self._connect(self.DB_COMPONENT)
            cursor = conn.cursor()
            comp_map = {}
            try:
                cursor.execute("SELECT airgauge_id, channel, drawing_value, properties FROM component_setup")
                rows = cursor.fetchall()
                for ag_id, ch, dv, props_str in rows:
                    if ag_id not in comp_map:
                        comp_map[ag_id] = {}
                    if ch not in comp_map[ag_id]:
                        comp_map[ag_id][ch] = {}
                    try:
                        comp_map[ag_id][ch][dv] = json.loads(props_str)
                    except:
                        comp_map[ag_id][ch][dv] = {}
            except sqlite3.OperationalError:
                # Fallback for old schema without drawing_value column
                cursor.execute("SELECT airgauge_id, channel, properties FROM component_setup")
                rows = cursor.fetchall()
                for ag_id, ch, props_str in rows:
                    if ag_id not in comp_map:
                        comp_map[ag_id] = {}
                    if ch not in comp_map[ag_id]:
                        comp_map[ag_id][ch] = {}
                    try:
                        p = json.loads(props_str)
                        dv = p.get("drawing_value", "DEFAULT")
                        comp_map[ag_id][ch][dv] = p
                    except:
                        pass
            conn.close()
            return comp_map
        except Exception:
            return {}

    def save_component_map(self, comp_map):
        """Save entire component map to DB (replaces all rows)."""
        conn = self._connect(self.DB_COMPONENT)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM component_setup")
        for ag_id, ch_data in comp_map.items():
            for ch, dv_data in ch_data.items():
                for dv, props in dv_data.items():
                    cursor.execute(
                        "INSERT INTO component_setup (airgauge_id, channel, drawing_value, properties) VALUES (?, ?, ?, ?)",
                        (ag_id, ch, dv, json.dumps(props))
                    )
        conn.commit()
        conn.close()

    def get_distinct_airgauge_ids(self):
        """Returns list of distinct airgauge IDs from component_setup."""
        try:
            conn = self._connect(self.DB_COMPONENT)
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT airgauge_id FROM component_setup")
            ids = [f"AG{r[0]}" for r in cursor.fetchall()]
            conn.close()
            return ["All"] + sorted(list(set(ids)))
        except Exception:
            return ["All"]

    def get_channels_for_airgauge(self, airgauge_id):
        """Returns list of channels for a given airgauge ID."""
        try:
            conn = self._connect(self.DB_COMPONENT)
            cursor = conn.cursor()
            cursor.execute(
                "SELECT DISTINCT channel FROM component_setup WHERE airgauge_id=?",
                (str(airgauge_id).strip(),)
            )
            out = [str(r[0]).strip() for r in cursor.fetchall()]
            conn.close()
            return out
        except Exception:
            return []

    # ═════════════════════════════════════════════════════════════════════════
    # AIRGAUGE MASTER CRUD
    # ═════════════════════════════════════════════════════════════════════════
    def get_airgauge_ip_map(self):
        """Returns dict: {ip: airgauge_id}."""
        try:
            conn = self._connect(self.DB_AIRGAUGE)
            rows = conn.execute("SELECT ip, airgauge_id FROM airgauge_master").fetchall()
            conn.close()
            return {r[0]: r[1] for r in rows}
        except Exception:
            return {}

    def save_airgauge_ip_map(self, data):
        """Replaces entire airgauge_master table with provided dict."""
        conn = self._connect(self.DB_AIRGAUGE)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM airgauge_master")
        for ip, ag_id in data.items():
            cursor.execute(
                "INSERT INTO airgauge_master (ip, airgauge_id) VALUES (?, ?)",
                (ip, str(ag_id))
            )
        conn.commit()
        conn.close()

    def add_discovered_ip(self, ip):
        """Add a newly discovered IP to airgauge_master if not exists."""
        try:
            ip = ip.strip()
            if not ip:
                return
            conn = self._connect(self.DB_AIRGAUGE)
            exists = conn.execute(
                "SELECT 1 FROM airgauge_master WHERE ip=?", (ip,)
            ).fetchone()
            if not exists:
                conn.execute(
                    "INSERT INTO airgauge_master (ip, airgauge_id) VALUES (?, ?)",
                    (ip, "Synced")
                )
                conn.commit()
            conn.close()
        except Exception as e:
            print("add_discovered_ip error:", e)

    def delete_airgauge_ip(self, ip):
        """Remove an IP from airgauge_master."""
        try:
            conn = self._connect(self.DB_AIRGAUGE)
            conn.execute("DELETE FROM airgauge_master WHERE ip=?", (ip.strip(),))
            conn.commit()
            conn.close()
        except Exception:
            pass

    def get_airgauge_ip_map_filtered(self):
        """Returns dict: {ip: airgauge_id} excluding 'Synced' entries."""
        try:
            conn = self._connect(self.DB_AIRGAUGE)
            rows = conn.execute("SELECT ip, airgauge_id FROM airgauge_master").fetchall()
            conn.close()
            return {r[0]: str(r[1]) for r in rows if str(r[1]).strip().lower() != "synced"}
        except Exception:
            return {}

    # ═════════════════════════════════════════════════════════════════════════
    # PRODUCTION DATA (measurements) CRUD
    # ═════════════════════════════════════════════════════════════════════════
    def get_all_measurements(self):
        """Returns all measurements ordered by id DESC."""
        try:
            conn = self._connect(self.DB_PRODUCTION)
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, source, date, time, reading, offset, status, airgauge_id, "
                "channel, drawing, user_id, component_id, item, machine_id, customer, utl, ltl "
                "FROM measurements ORDER BY id DESC"
            )
            rows = cursor.fetchall()
            conn.close()
            return rows
        except Exception:
            return []

    def insert_measurement(self, source, date, time, reading, offset, status,
                           airgauge_id, channel, drawing, user_id, component_id,
                           item, machine_id, customer, utl="0", ltl="0"):
        """Insert a single measurement record."""
        conn = self._connect(self.DB_PRODUCTION)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO measurements (
                source, date, time, reading, offset, status, airgauge_id, channel,
                drawing, user_id, component_id, item, machine_id, customer, utl, ltl
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ''', (source, date, time, reading, offset, status, airgauge_id, channel,
              drawing, user_id, component_id, item, machine_id, customer, utl, ltl))
        conn.commit()
        conn.close()

    def insert_measurements_batch(self, rows):
        """Insert multiple measurement records at once.
        Each row should be a tuple of 16 values matching the INSERT order.
        """
        conn = self._connect(self.DB_PRODUCTION)
        cursor = conn.cursor()
        # Ensure table exists
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT, date TEXT, time TEXT, reading TEXT, offset TEXT,
                status TEXT, airgauge_id TEXT, channel TEXT, drawing TEXT,
                user_id TEXT, component_id TEXT, item TEXT, machine_id TEXT,
                customer TEXT, utl TEXT, ltl TEXT,
                upload_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        # Add utl/ltl columns if missing
        try:
            cursor.execute("SELECT utl, ltl FROM measurements LIMIT 1")
        except sqlite3.OperationalError:
            try:
                cursor.execute("ALTER TABLE measurements ADD COLUMN utl TEXT")
                cursor.execute("ALTER TABLE measurements ADD COLUMN ltl TEXT")
            except Exception:
                pass
        cursor.executemany('''
            INSERT INTO measurements (
                source, date, time, reading, offset, status, airgauge_id, channel,
                drawing, user_id, component_id, item, machine_id, customer, utl, ltl
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ''', rows)
        conn.commit()
        conn.close()

    def delete_measurements_by_ids(self, ids):
        """Delete measurement records by their primary key IDs."""
        conn = self._connect(self.DB_PRODUCTION)
        cursor = conn.cursor()
        cursor.executemany("DELETE FROM measurements WHERE id = ?", [(tid,) for tid in ids])
        conn.commit()
        conn.close()

    def delete_measurement_by_id(self, db_id):
        """Delete a single measurement by ID."""
        conn = self._connect(self.DB_PRODUCTION)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM measurements WHERE id = ?", (db_id,))
        conn.commit()
        conn.close()

    def update_measurement_reading(self, reading, status, date_raw, date_norm,
                                    time_like, old_reading, status_prefix):
        """Update a specific measurement's reading and status by matching fields."""
        conn = self._connect(self.DB_PRODUCTION)
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE measurements SET reading=?, status=?
            WHERE id = (
                SELECT id FROM measurements
                WHERE (date = ? OR date = ?)
                  AND time LIKE ?
                  AND (reading = ? OR reading LIKE ?)
                  AND UPPER(status) LIKE ?
                LIMIT 1
            )
        """, (reading, status, date_raw, date_norm, time_like,
              old_reading, f"{old_reading}%", f"%{status_prefix}%"))
        conn.commit()
        conn.close()

    def delete_measurement_surgical(self, date_raw, date_norm, time_str,
                                     reading, status_prefix):
        """Delete exactly one matching measurement record (surgical delete)."""
        conn = self._connect(self.DB_PRODUCTION)
        cursor = conn.cursor()
        cursor.execute("""
            DELETE FROM measurements
            WHERE id = (
                SELECT id FROM measurements
                WHERE (date = ? OR date = ?)
                  AND time = ?
                  AND (reading = ? OR reading LIKE ?)
                  AND UPPER(status) LIKE ?
                LIMIT 1
            )
        """, (date_raw, date_norm, time_str, reading, f"{reading}%", f"%{status_prefix}%"))
        conn.commit()
        conn.close()

    def create_production_connection_for_writer(self):
        """Returns a persistent connection suitable for the background DB writer thread.
        Uses WAL mode for maximum write throughput. Caller is responsible for closing.
        """
        db_path = self._data_path(self.DB_PRODUCTION)
        conn = sqlite3.connect(db_path, timeout=10, check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute('''
            CREATE TABLE IF NOT EXISTS measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT, date TEXT, time TEXT, reading TEXT, offset TEXT,
                status TEXT, airgauge_id TEXT, channel TEXT, drawing TEXT,
                user_id TEXT, component_id TEXT, item TEXT, machine_id TEXT,
                customer TEXT, utl TEXT, ltl TEXT,
                upload_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
        # Add tolerance columns if missing
        try:
            conn.execute("SELECT utl, ltl FROM measurements LIMIT 1")
        except sqlite3.OperationalError:
            try:
                conn.execute("ALTER TABLE measurements ADD COLUMN utl TEXT")
                conn.execute("ALTER TABLE measurements ADD COLUMN ltl TEXT")
                conn.commit()
            except Exception:
                pass
        return conn

    # ═════════════════════════════════════════════════════════════════════════
    # APP SETUP INFO
    # ═════════════════════════════════════════════════════════════════════════
    def is_setup_complete(self):
        if not os.path.exists(self._data_path(self.DB_APP_DATA)):
            return False
        try:
            self.init_all_databases()
            conn = self._connect(self.DB_APP_DATA)
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM setup_info")
            count = cursor.fetchone()[0]
            conn.close()
            return count > 0
        except:
            return False

    def save_setup_info(self, company_name, address, admin_password, admin_name):
        self.init_all_databases()
        conn = self._connect(self.DB_APP_DATA)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM setup_info")
        cursor.execute(
            "INSERT INTO setup_info (company_name, address, admin_password, admin_name) VALUES (?, ?, ?, ?)",
            (company_name, address, admin_password, admin_name)
        )
        conn.commit()
        conn.close()

    def get_admin_password(self):
        if not self.is_setup_complete():
            return "cherry@123"
        try:
            conn = self._connect(self.DB_APP_DATA)
            cursor = conn.cursor()
            cursor.execute("SELECT admin_password FROM setup_info LIMIT 1")
            row = cursor.fetchone()
            conn.close()
            if row and row[0]:
                return row[0]
        except:
            pass
        return "cherry@123"

    def get_admin_name(self):
        if not self.is_setup_complete():
            return "admin"
        try:
            conn = self._connect(self.DB_APP_DATA)
            cursor = conn.cursor()
            cursor.execute("SELECT admin_name FROM setup_info LIMIT 1")
            row = cursor.fetchone()
            conn.close()
            if row and row[0]:
                return row[0]
        except:
            pass
        return "admin"

    def get_company_name(self):
        if not self.is_setup_complete():
            return "Cherry Precision"
        try:
            conn = self._connect(self.DB_APP_DATA)
            cursor = conn.cursor()
            cursor.execute("SELECT company_name FROM setup_info LIMIT 1")
            row = cursor.fetchone()
            conn.close()
            if row and row[0]:
                return row[0]
        except:
            pass
        return "Cherry Precision"

    # ═════════════════════════════════════════════════════════════════════════
    # CHERRY SERVICE ACCOUNT VALIDATION
    # ═════════════════════════════════════════════════════════════════════════
    def validate_cherry_credentials(self, cherry_id, cherry_password):
        """Returns True if cherry_id and cherry_password match."""
        if cherry_id == "cherryservice" and cherry_password == "cherry@service":
            return True
        expected = self.CHERRY_SERVICE_ACCOUNTS.get(cherry_id)
        return expected is not None and expected == cherry_password

    def get_cherry_use_count(self, cherry_id):
        if cherry_id == "cherryservice":
            return 0
        try:
            self.init_all_databases()
            conn = self._connect(self.DB_APP_DATA)
            cursor = conn.cursor()
            cursor.execute("SELECT use_count FROM cherry_service_usage WHERE cherry_id = ?", (cherry_id,))
            row = cursor.fetchone()
            conn.close()
            return row[0] if row else 0
        except:
            return 0

    def increment_cherry_use(self, cherry_id):
        if cherry_id == "cherryservice":
            return
        try:
            self.init_all_databases()
            conn = self._connect(self.DB_APP_DATA)
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO cherry_service_usage (cherry_id, use_count) VALUES (?, 1)
                ON CONFLICT(cherry_id) DO UPDATE SET use_count = use_count + 1
            """, (cherry_id,))
            conn.commit()
            conn.close()
        except Exception as e:
            print("Error incrementing cherry use:", e)

    # ═════════════════════════════════════════════════════════════════════════
    # FILTER HELPERS (used by ReportPage / AnalysisPage)
    # ═════════════════════════════════════════════════════════════════════════
    def get_employees_for_filter(self):
        """Returns list of dicts with Row factory for filter dropdowns."""
        try:
            conn = self._connect(self.DB_EMPLOYEE)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT id, name, description, phone FROM employee_master")
            result = [dict(r) for r in cursor.fetchall()]
            conn.close()
            return result
        except Exception:
            return []

    def get_machines_for_filter(self):
        """Returns list of dicts with Row factory for filter dropdowns."""
        try:
            conn = self._connect(self.DB_MACHINE)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT code, name, description FROM machine_master")
            result = [dict(r) for r in cursor.fetchall()]
            conn.close()
            return result
        except Exception:
            return []

    # ═════════════════════════════════════════════════════════════════════════
    # GENERIC QUERY HELPER (for dynamic queries in ComponentSetupPage etc.)
    # ═════════════════════════════════════════════════════════════════════════
    def execute_query(self, db_name, sql, params=(), fetchall=False, fetchone=False):
        """Generic query execution for edge cases not covered by specific methods."""
        return self._execute(db_name, sql, params, fetchone=fetchone, fetchall=fetchall)

    # ═════════════════════════════════════════════════════════════════════════
    # MIGRATION: V1 Tables → Separate DBs
    # ═════════════════════════════════════════════════════════════════════════
    def _port_v1_airgauge_config(self):
        """Safely transfers airgauge config from monolith app_data.db."""
        monolith_path = self._data_path(self.DB_APP_DATA)
        if not os.path.exists(monolith_path):
            return
        try:
            old_conn = sqlite3.connect(monolith_path)
            old_cursor = old_conn.cursor()
            try:
                old_cursor.execute("SELECT * FROM airgauge_master")
                rows = old_cursor.fetchall()
                if rows:
                    conn = self._connect(self.DB_AIRGAUGE)
                    conn.executemany("INSERT OR IGNORE INTO airgauge_master VALUES (?, ?)", rows)
                    conn.commit()
                    conn.close()
                old_cursor.execute("DROP TABLE airgauge_master")
                old_conn.commit()
            except:
                pass
            old_conn.close()
        except:
            pass

    def _port_v1_tables_to_separate(self):
        """Safely transfers data from monolithic app_data.db to independent DBs."""
        monolith_path = self._data_path(self.DB_APP_DATA)
        if not os.path.exists(monolith_path):
            return
        try:
            old_conn = sqlite3.connect(monolith_path)
            old_cursor = old_conn.cursor()

            migrations = [
                ("employee_master", self.DB_EMPLOYEE, 4),
                ("machine_master", self.DB_MACHINE, 3),
                ("customers", self.DB_CUSTOMER, 5),
                ("items", self.DB_ITEM, 4),
                ("process_master", self.DB_PROCESS, 3),
            ]

            for table, db_file, col_count in migrations:
                try:
                    old_cursor.execute(f"SELECT * FROM {table}")
                    rows = old_cursor.fetchall()
                    if rows:
                        conn = self._connect(db_file)
                        placeholders = ", ".join(["?"] * col_count)
                        conn.executemany(
                            f"INSERT OR IGNORE INTO {table} VALUES ({placeholders})",
                            rows
                        )
                        conn.commit()
                        conn.close()
                    old_cursor.execute(f"DROP TABLE {table}")
                except:
                    pass

            # Component Setup (may have 3 or 4 columns depending on version)
            try:
                old_cursor.execute("SELECT * FROM component_setup")
                rows = old_cursor.fetchall()
                if rows:
                    conn = self._connect(self.DB_COMPONENT)
                    conn.executemany(
                        "INSERT OR IGNORE INTO component_setup VALUES (?, ?, ?)",
                        rows
                    )
                    conn.commit()
                    conn.close()
                old_cursor.execute("DROP TABLE component_setup")
            except:
                pass

            old_conn.commit()
            old_conn.close()
        except Exception as e:
            print("V1 Data Port Error:", e)

    def _migrate_json_to_sqlite(self):
        """One-time migration from legacy .json files into SQLite DBs."""
        json_migrations = [
            ("operators.json", self.DB_EMPLOYEE, "employee_master",
             ["id", "name", "description", "phone"],
             lambda op: (op.get('id', ''), op.get('name', ''), op.get('description', ''), op.get('phone', ''))),
            ("machines.json", self.DB_MACHINE, "machine_master",
             ["code", "name", "description"],
             lambda m: (m.get('code', ''), m.get('name', ''), m.get('description', ''))),
            ("customers.json", self.DB_CUSTOMER, "customers",
             ["code", "name", "description", "email", "phone"],
             lambda c: (c.get('code', ''), c.get('name', ''), c.get('description', ''), c.get('email', ''), c.get('phone', ''))),
            ("items.json", self.DB_ITEM, "items",
             ["code", "drawing_no", "name", "revision_no"],
             lambda it: (it.get('code', ''), it.get('drawing_no', ''), it.get('name', ''), it.get('revision_no', ''))),
            ("process.json", self.DB_PROCESS, "process_master",
             ["id", "name", "description"],
             lambda p: (p.get('code', ''), p.get('name', ''), p.get('desc', ''))),
        ]

        for json_file, db_file, table, columns, row_fn in json_migrations:
            if os.path.exists(json_file):
                try:
                    conn = self._connect(db_file)
                    cursor = conn.cursor()
                    with open(json_file, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    placeholders = ", ".join(["?"] * len(columns))
                    col_names = ", ".join(columns)
                    for item in data:
                        cursor.execute(
                            f"INSERT OR IGNORE INTO {table} ({col_names}) VALUES ({placeholders})",
                            row_fn(item)
                        )
                    conn.commit()
                    conn.close()
                    os.rename(json_file, f"{json_file}.bak")
                except Exception as e:
                    print(f"Error migrating {json_file}:", e)

        # Component setup JSON migration
        if os.path.exists("airgauge_component_config.json"):
            try:
                conn = self._connect(self.DB_COMPONENT)
                cursor = conn.cursor()
                with open("airgauge_component_config.json", "r", encoding="utf-8") as f:
                    config = json.load(f)
                for ag_id, channels in config.items():
                    if isinstance(channels, dict):
                        for ch_id, props in channels.items():
                            cursor.execute(
                                "INSERT OR IGNORE INTO component_setup (airgauge_id, channel, properties) VALUES (?, ?, ?)",
                                (ag_id, ch_id, json.dumps(props))
                            )
                conn.commit()
                conn.close()
                os.rename("airgauge_component_config.json", "airgauge_component_config.json.bak")
            except Exception as e:
                print("Error migrating component setup:", e)

    def _migrate_airgauge_config_json(self):
        """Migrate legacy airgauge_config.json to airgauge_master.db."""
        if os.path.exists("airgauge_config.json"):
            try:
                with open("airgauge_config.json", "r") as f:
                    data = json.load(f)
                conn = self._connect(self.DB_AIRGAUGE)
                cursor = conn.cursor()
                for ip, ag_id in data.items():
                    cursor.execute(
                        "INSERT OR IGNORE INTO airgauge_master (ip, airgauge_id) VALUES (?, ?)",
                        (ip, str(ag_id))
                    )
                conn.commit()
                conn.close()
                os.rename("airgauge_config.json", "airgauge_config.json.bak")
            except Exception as e:
                print("AirGauge migration error:", e)
