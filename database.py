import os
import sqlite3
from datetime import datetime

CATEGORIES = ["Family", "Friends", "College", "Work", "Other"]

CATEGORY_COLORS = {
    "Family": "#ec4899",
    "Friends": "#10b981",
    "College": "#6366f1",
    "Work": "#3b82f6",
    "Other": "#f59e0b",
}

def get_db_path(app_db_path=None):
    if app_db_path:
        return app_db_path
    return os.environ.get("DATABASE_PATH", os.path.join("instance", "contacts.db"))


def get_connection(db_path):
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path):
    """Initialize SQLite database and create contacts table if it doesn't exist."""
    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                email TEXT,
                category TEXT DEFAULT 'Other',
                address TEXT,
                company TEXT,
                job_title TEXT,
                notes TEXT,
                avatar TEXT,
                is_favourite INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def row_to_dict(row):
    if row is None:
        return None
    d = dict(row)
    d["is_favourite"] = bool(d.get("is_favourite", 0))
    return d


def fetch_contacts(db_path, category=None, favourites_only=False, search=None, sort="recent"):
    conn = get_connection(db_path)
    try:
        clauses = []
        params = []

        if category and category in CATEGORIES:
            clauses.append("category = ?")
            params.append(category)

        if favourites_only:
            clauses.append("is_favourite = 1")

        if search:
            like = f"%{search.strip()}%"
            clauses.append(
                "(full_name LIKE ? OR phone LIKE ? OR email LIKE ? OR company LIKE ? OR category LIKE ?)"
            )
            params.extend([like, like, like, like, like])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        sort_map = {
            "az": "LOWER(full_name) ASC, id DESC",
            "za": "LOWER(full_name) DESC, id DESC",
            "recent": "created_at DESC, id DESC",
            "oldest": "created_at ASC, id ASC",
        }
        order_sql = sort_map.get(sort, sort_map["recent"])

        rows = conn.execute(
            f"SELECT * FROM contacts {where_sql} ORDER BY {order_sql}",
            params,
        ).fetchall()
        return [row_to_dict(r) for r in rows]
    finally:
        conn.close()


def get_contact_by_id(db_path, contact_id):
    conn = get_connection(db_path)
    try:
        row = conn.execute("SELECT * FROM contacts WHERE id = ?", (contact_id,)).fetchone()
        return row_to_dict(row)
    finally:
        conn.close()


def find_duplicate(db_path, phone, email=None, exclude_id=None):
    conn = get_connection(db_path)
    try:
        if exclude_id is not None:
            row = conn.execute(
                "SELECT id, full_name FROM contacts WHERE (phone = ? OR (email IS NOT NULL AND email != '' AND LOWER(email) = LOWER(?))) AND id != ?",
                (phone, email or "", exclude_id),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT id, full_name FROM contacts WHERE phone = ? OR (email IS NOT NULL AND email != '' AND LOWER(email) = LOWER(?))",
                (phone, email or ""),
            ).fetchone()
        return row_to_dict(row)
    finally:
        conn.close()


def insert_contact(db_path, data):
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            """
            INSERT INTO contacts (
                full_name, phone, email, category, address, company, job_title,
                notes, avatar, is_favourite, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["full_name"],
                data["phone"],
                data.get("email") or "",
                data.get("category") or "Other",
                data.get("address") or "",
                data.get("company") or "",
                data.get("job_title") or "",
                data.get("notes") or "",
                data.get("avatar") or "",
                1 if data.get("is_favourite") else 0,
                now,
                now,
            ),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def update_contact(db_path, contact_id, data):
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            """
            UPDATE contacts
            SET full_name = ?, phone = ?, email = ?, category = ?, address = ?,
                company = ?, job_title = ?, notes = ?, avatar = ?, is_favourite = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                data["full_name"],
                data["phone"],
                data.get("email") or "",
                data.get("category") or "Other",
                data.get("address") or "",
                data.get("company") or "",
                data.get("job_title") or "",
                data.get("notes") or "",
                data.get("avatar") or "",
                1 if data.get("is_favourite") else 0,
                now,
                contact_id,
            ),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def delete_contact(db_path, contact_id):
    conn = get_connection(db_path)
    try:
        cur = conn.execute("DELETE FROM contacts WHERE id = ?", (contact_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def toggle_favourite(db_path, contact_id):
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection(db_path)
    try:
        row = conn.execute("SELECT is_favourite FROM contacts WHERE id = ?", (contact_id,)).fetchone()
        if row is None:
            return None
        new_val = 0 if row["is_favourite"] else 1
        conn.execute(
            "UPDATE contacts SET is_favourite = ?, updated_at = ? WHERE id = ?",
            (new_val, now, contact_id),
        )
        conn.commit()
        return bool(new_val)
    finally:
        conn.close()


def get_statistics(db_path):
    conn = get_connection(db_path)
    try:
        total = conn.execute("SELECT COUNT(*) FROM contacts").fetchone()[0]
        favourites = conn.execute("SELECT COUNT(*) FROM contacts WHERE is_favourite = 1").fetchone()[0]
        cat_rows = conn.execute(
            "SELECT category, COUNT(*) as cnt FROM contacts GROUP BY category"
        ).fetchall()
        categories = {cat: 0 for cat in CATEGORIES}
        for r in cat_rows:
            if r["category"] in categories:
                categories[r["category"]] = r["cnt"]
            else:
                categories["Other"] += r["cnt"]

        return {
            "total": total,
            "favourites": favourites,
            "family": categories["Family"],
            "friends": categories["Friends"],
            "college": categories["College"],
            "work": categories["Work"],
            "other": categories["Other"],
            "categories": categories,
        }
    finally:
        conn.close()

