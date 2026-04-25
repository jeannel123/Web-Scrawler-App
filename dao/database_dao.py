from typing import List, Optional
import os

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
except ModuleNotFoundError:
    psycopg2 = None
    RealDictCursor = None

from models.job import Job
from models.scraped_data import ScrapedData


class DatabaseDAO:
    def __init__(self, db_config: dict):
        self.db_config = db_config
        self.connection = None

    def connect(self):
        if psycopg2 is None:
            raise RuntimeError(
                "psycopg2 is not installed. Install psycopg2-binary to enable PostgreSQL persistence."
            )
        if not self.connection:
            self.connection = psycopg2.connect(**self.db_config)

    def disconnect(self):
        if self.connection:
            self.connection.close()
            self.connection = None

    def _ensure_scrape_attempts_table(self):
        self.connect()
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS scrape_attempts (
                    id SERIAL PRIMARY KEY,
                    website_url TEXT NOT NULL,
                    company_name VARCHAR(255),
                    industry VARCHAR(255),
                    location VARCHAR(255),
                    source VARCHAR(100) NOT NULL,
                    extraction_status VARCHAR(32) NOT NULL,
                    blocked_reason TEXT,
                    screenshot_path TEXT,
                    preview_text TEXT,
                    created_at TIMESTAMP DEFAULT NOW()
                )
                """
            )
            self.connection.commit()

    @classmethod
    def from_env(cls) -> "DatabaseDAO | None":
        if psycopg2 is None:
            return None
        host = os.getenv("POSTGRES_HOST", "").strip()
        database = os.getenv("POSTGRES_DB", "").strip()
        user = os.getenv("POSTGRES_USER", "").strip()
        password = os.getenv("POSTGRES_PASSWORD", "").strip()
        port = os.getenv("POSTGRES_PORT", "5432").strip()
        if not all([host, database, user, password]):
            return None
        return cls(
            {
                "host": host,
                "dbname": database,
                "user": user,
                "password": password,
                "port": port,
            }
        )

    def get_jobs(self) -> List[Job]:
        self.connect()
        with self.connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute("SELECT * FROM jobs")
            rows = cursor.fetchall()
            return [Job(**row) for row in rows]

    def get_job(self, job_id: int) -> Optional[Job]:
        self.connect()
        with self.connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute("SELECT * FROM jobs WHERE id = %s", (job_id,))
            row = cursor.fetchone()
            return Job(**row) if row else None

    def save_job(self, job: Job) -> int:
        self.connect()
        with self.connection.cursor() as cursor:
            if job.id:
                cursor.execute("""
                    UPDATE jobs SET name=%s, url=%s, status=%s, progress=%s,
                    records=%s, countries=%s, schedule=%s, updated_at=NOW()
                    WHERE id=%s
                """, (job.name, job.url, job.status, job.progress, job.records,
                      job.countries, job.schedule, job.id))
                self.connection.commit()
                return job.id
            else:
                cursor.execute("""
                    INSERT INTO jobs (name, url, status, progress, records, countries, schedule, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
                    RETURNING id
                """, (job.name, job.url, job.status, job.progress, job.records,
                      job.countries, job.schedule))
                job_id = cursor.fetchone()[0]
                self.connection.commit()
                return job_id

    def get_scraped_data(self, limit: int = 100, offset: int = 0) -> List[ScrapedData]:
        self.connect()
        with self.connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute("SELECT * FROM scraped_data LIMIT %s OFFSET %s", (limit, offset))
            rows = cursor.fetchall()
            return [ScrapedData(**row) for row in rows]

    def save_scraped_data(self, data: ScrapedData) -> int:
        self.connect()
        with self.connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO scraped_data (linkedin_url, company_name, contact_person, job_title,
                email, phone, industry, location, website_url, source, extracted_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                RETURNING id
            """, (data.linkedin_url, data.company_name, data.contact_person, data.job_title,
                  data.email, data.phone, data.industry, data.location, data.website_url, data.source))
            data_id = cursor.fetchone()[0]
            self.connection.commit()
            return data_id

    def save_scrape_attempt(
        self,
        *,
        website_url: str,
        company_name: str,
        industry: str,
        location: str,
        source: str,
        extraction_status: str,
        blocked_reason: str = "",
        screenshot_path: str = "",
        preview_text: str = "",
    ) -> int:
        self._ensure_scrape_attempts_table()
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO scrape_attempts (
                    website_url,
                    company_name,
                    industry,
                    location,
                    source,
                    extraction_status,
                    blocked_reason,
                    screenshot_path,
                    preview_text
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    website_url,
                    company_name,
                    industry,
                    location,
                    source,
                    extraction_status,
                    blocked_reason,
                    screenshot_path,
                    preview_text,
                ),
            )
            attempt_id = cursor.fetchone()[0]
            self.connection.commit()
            return attempt_id

    def delete_scraped_data(self, ids: List[int]):
        self.connect()
        with self.connection.cursor() as cursor:
            cursor.execute("DELETE FROM scraped_data WHERE id = ANY(%s)", (ids,))
            self.connection.commit()
