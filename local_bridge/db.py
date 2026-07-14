import sqlite3
import hashlib
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).resolve().parent / "jobs.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Table for tracking page hashes
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS page_hashes (
            company_name TEXT PRIMARY KEY,
            last_hash TEXT,
            last_checked TEXT
        )
    """)
    
    # Table for tracked jobs
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            company TEXT,
            title TEXT,
            link TEXT,
            location TEXT,
            score INTEGER,
            is_suitable BOOLEAN,
            reason TEXT,
            processed_at TEXT
        )
    """)
    
    # Safely migrate existing databases if they don't have reason, is_clicked, or is_favorited columns
    try:
        cursor.execute("ALTER TABLE jobs ADD COLUMN reason TEXT")
    except sqlite3.OperationalError:
        pass
        
    try:
        cursor.execute("ALTER TABLE jobs ADD COLUMN is_clicked BOOLEAN DEFAULT 0")
    except sqlite3.OperationalError:
        pass
        
    try:
        cursor.execute("ALTER TABLE jobs ADD COLUMN is_favorited BOOLEAN DEFAULT 0")
    except sqlite3.OperationalError:
        pass
        
    conn.commit()
    conn.close()

def get_page_hash(company_name: str) -> str:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT last_hash FROM page_hashes WHERE company_name = ?", (company_name,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None

def update_page_hash(company_name: str, new_hash: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute("""
        INSERT OR REPLACE INTO page_hashes (company_name, last_hash, last_checked)
        VALUES (?, ?, ?)
    """, (company_name, new_hash, now))
    conn.commit()
    conn.close()

def delete_company_hash(company_name: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM page_hashes WHERE company_name = ?", (company_name,))
    conn.commit()
    conn.close()

def is_job_processed(job_id: str) -> bool:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM jobs WHERE id = ?", (job_id,))
    row = cursor.fetchone()
    conn.close()
    return row is not None

def has_pending_jobs(company_name: str) -> bool:
    """Returns True if any jobs for this company were saved with an LLM failure reason (pending re-evaluation)."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT 1 FROM jobs
        WHERE company = ? AND score = 0 AND (reason LIKE '%Değerlendirme hatası%' OR reason LIKE '%hata%')
        LIMIT 1
    """, (company_name,))
    row = cursor.fetchone()
    conn.close()
    return row is not None

def add_job(job_id: str, company: str, title: str, link: str, location: str, score: int, is_suitable: bool, reason: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute("""
        INSERT OR IGNORE INTO jobs (id, company, title, link, location, score, is_suitable, reason, processed_at, is_clicked, is_favorited)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0)
    """, (job_id, company, title, link, location, score, int(is_suitable), reason, now))
    conn.commit()
    conn.close()

def set_job_clicked(job_id: str, is_clicked: bool):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE jobs SET is_clicked = ? WHERE id = ?", (int(is_clicked), job_id))
    conn.commit()
    conn.close()

def set_job_favorited(job_id: str, is_favorited: bool):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE jobs SET is_favorited = ? WHERE id = ?", (int(is_favorited), job_id))
    conn.commit()
    conn.close()

def get_suitable_jobs() -> list:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, company, title, link, location, score, is_suitable, reason, processed_at, is_clicked, is_favorited
        FROM jobs
        WHERE is_suitable = 1
        ORDER BY score DESC, processed_at DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    
    jobs = []
    for r in rows:
        jobs.append({
            "id": r[0],
            "company": r[1],
            "title": r[2],
            "link": r[3],
            "location": r[4],
            "score": r[5],
            "is_suitable": bool(r[6]),
            "reason": r[7],
            "processed_at": r[8],
            "is_clicked": bool(r[9]),
            "is_favorited": bool(r[10])
        })
    return jobs

def compute_hash(content: str) -> str:
    # Clean text content from common dynamic sections to avoid false delta positives
    # e.g., whitespace changes
    clean_content = "".join(content.split())
    return hashlib.sha256(clean_content.encode("utf-8")).hexdigest()

# Initialize database on import
init_db()
