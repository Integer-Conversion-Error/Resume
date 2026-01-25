import sqlite3
import datetime

class JobManager:
    def __init__(self, db_path="jobs.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS jobs
                     (id INTEGER PRIMARY KEY AUTOINCREMENT,
                      title TEXT,
                      company TEXT,
                      description TEXT,
                      created_at TEXT,
                      status TEXT DEFAULT 'Saved')''')
        
        # Migration: Check if status column exists, if not add it
        c.execute("PRAGMA table_info(jobs)")
        columns = [info[1] for info in c.fetchall()]
        if 'status' not in columns:
            c.execute("ALTER TABLE jobs ADD COLUMN status TEXT DEFAULT 'Saved'")
            
        if 'link' not in columns:
            c.execute("ALTER TABLE jobs ADD COLUMN link TEXT")

        conn.commit()
        conn.close()

    def add_job(self, title, company, description, link=None, status="Saved"):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        created_at = datetime.datetime.now().isoformat()
        c.execute("INSERT INTO jobs (title, company, description, link, created_at, status) VALUES (?, ?, ?, ?, ?, ?)",
                  (title, company, description, link, created_at, status))
        new_id = c.lastrowid
        conn.commit()
        conn.close()
        return new_id

    def get_jobs(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        # Return everything needed for cards
        c.execute("SELECT id, title, company, description, created_at, status, link FROM jobs ORDER BY created_at DESC")
        jobs = c.fetchall()
        conn.close()
        return jobs

    def get_job(self, job_id):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("SELECT * FROM jobs WHERE id=?", (job_id,))
        job = c.fetchone()
        conn.close()
        return job

    def update_job_status(self, job_id, new_status):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("UPDATE jobs SET status = ? WHERE id = ?", (new_status, job_id))
        conn.commit()
        conn.close()

    def delete_job(self, job_id):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("DELETE FROM jobs WHERE id=?", (job_id,))
        conn.commit()
        conn.close()

    # Specialized Resume Management
    def get_specialized_resume_path(self, job_id, version="1page"):
        return f"specialized_job_{job_id}_{version}.tex"

    def save_specialized_resume(self, job_id, content, version="1page"):
        path = self.get_specialized_resume_path(job_id, version)
        with open(path, "w") as f:
            f.write(content)
        return path

    def get_specialized_resume(self, job_id, version="1page"):
        path = self.get_specialized_resume_path(job_id, version)
        try:
            with open(path, "r") as f:
                return f.read()
        except FileNotFoundError:
            return None

