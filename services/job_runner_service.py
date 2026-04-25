from __future__ import annotations

from datetime import datetime
import json
import logging
import threading

try:
    from PySide6.QtCore import QObject, QThread, Signal, Slot
except ImportError:  # pragma: no cover
    try:
        from PyQt6.QtCore import QObject, QThread, pyqtSignal as Signal, pyqtSlot as Slot
    except ImportError:  # pragma: no cover
        from PyQt5.QtCore import QObject, QThread, pyqtSignal as Signal, pyqtSlot as Slot

from services.scraping_service import ScrapingService


logger = logging.getLogger(__name__)


class ScrapeJobWorker(QObject):
    progress = Signal(str, int, int)
    records_batch = Signal(object)
    log_line = Signal(str)
    status_payload = Signal(object)
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, job: dict):
        super().__init__()
        self.job = dict(job)
        self.scraping_service = ScrapingService()
        self._resume_event = threading.Event()
        self._resume_event.set()

    def set_paused(self, paused: bool) -> None:
        if paused:
            self._resume_event.clear()
        else:
            self._resume_event.set()

    def wait_if_paused(self) -> None:
        while not self._resume_event.wait(timeout=0.2):
            continue

    @Slot()
    def run(self) -> None:
        try:
            result = self.scraping_service.scrape_job(
                self.job,
                progress_callback=self.progress.emit,
                batch_callback=self.records_batch.emit,
                log_callback=self.log_line.emit,
                status_callback=self.status_payload.emit,
                pause_callback=self.wait_if_paused,
            )
            self.finished.emit(result)
        except Exception as exc:  # pragma: no cover - runtime/UI path
            logger.exception(
                "ScrapeJobWorker failed for job=%s",
                self.job.get("name", "Unnamed Job"),
            )
            self.failed.emit(str(exc))


class JobRunnerService(QObject):
    job_updated = Signal(dict)
    records_extracted = Signal(object)
    error_logged = Signal(dict)

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._jobs: dict[int, dict] = {}
        self._runtime: dict[int, dict] = {}
        self.last_error = ""

    def register_jobs(self, jobs: list[dict]) -> None:
        active_ids: set[int] = set()
        for job in jobs:
            job_id = job.get("id")
            if job_id is None:
                continue
            active_ids.add(job_id)
            self._jobs[job_id] = job
            self._runtime.setdefault(job_id, {"execution_log": []})

        removed_ids = [job_id for job_id in self._jobs if job_id not in active_ids]
        for job_id in removed_ids:
            self._jobs.pop(job_id, None)
            self._runtime.pop(job_id, None)

    def toggle_job(self, job_id: int) -> bool:
        job = self._jobs.get(job_id)
        if job is None:
            self.last_error = "The selected scraper job could not be found."
            return False
        if self._is_running(job):
            return self.pause_job(job_id)
        return self.start_job(job_id)

    def start_job(self, job_id: int) -> bool:
        job = self._jobs.get(job_id)
        if job is None:
            self.last_error = "The selected scraper job could not be found."
            return False

        if not self._has_runnable_target(job):
            self.last_error = "Set a valid target URL or batch URL list before running this job."
            return False

        conflicting_job_name = self._find_duplicate_running_job_name(job_id)
        if conflicting_job_name:
            self.last_error = (
                "Another job is already scraping this URL. Wait for it to complete or pause it first. "
                f"Active job: {conflicting_job_name}."
            )
            return False

        runtime = self._runtime.setdefault(job_id, {"execution_log": []})
        worker = runtime.get("worker")
        thread = runtime.get("thread")
        if worker is not None and thread is not None and thread.isRunning():
            if runtime.get("paused"):
                worker.set_paused(False)
                runtime["paused"] = False
                runtime["active"] = True
                job["status"] = "running"
                self._append_log(job_id, "Resumed scraper job.")
                self._emit_job_update(job_id)
                self.last_error = ""
                return True
            self.last_error = f"{job.get('name', 'This scraper job')} is already running."
            return False

        self._prepare_job_runtime(job_id)
        job["status"] = "running"
        job["progress"] = 0
        job["records"] = "0"
        job["error_summary"] = ""
        self._append_log(job_id, "Started scraper job.")

        worker = ScrapeJobWorker(job)
        thread = QThread(self)
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.progress.connect(
            lambda message, completed, total, current_job_id=job_id: self._handle_progress(
                current_job_id,
                message,
                completed,
                total,
            )
        )
        worker.records_batch.connect(
            lambda payload, current_job_id=job_id: self._handle_records_batch(
                current_job_id,
                payload,
            )
        )
        worker.log_line.connect(
            lambda line, current_job_id=job_id: self._handle_log_line(current_job_id, line)
        )
        worker.status_payload.connect(
            lambda payload, current_job_id=job_id: self._handle_status_payload(
                current_job_id,
                payload,
            )
        )
        worker.finished.connect(
            lambda result, current_job_id=job_id: self._handle_finished(current_job_id, result)
        )
        worker.failed.connect(
            lambda error_message, current_job_id=job_id: self._handle_failed(
                current_job_id,
                error_message,
            )
        )
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        worker.failed.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)

        runtime["worker"] = worker
        runtime["thread"] = thread
        runtime["active"] = True
        runtime["paused"] = False
        thread.start()
        self._emit_job_update(job_id)
        self.last_error = ""
        return True

    def pause_job(self, job_id: int) -> bool:
        job = self._jobs.get(job_id)
        runtime = self._runtime.get(job_id)
        if job is None or runtime is None:
            self.last_error = "The selected scraper job could not be found."
            return False

        worker = runtime.get("worker")
        thread = runtime.get("thread")
        if worker is None or thread is None or not thread.isRunning():
            self.last_error = "The selected scraper job is not currently running."
            return False

        worker.set_paused(True)
        runtime["paused"] = True
        runtime["active"] = False
        job["status"] = "paused"
        self._append_log(job_id, "Paused scraper job.")
        self._emit_job_update(job_id)
        self.last_error = ""
        return True

    def start_all_jobs(self) -> int:
        started = 0
        for job_id in list(self._jobs):
            if self.start_job(job_id):
                started += 1
        return started

    def get_error_rows(self) -> list[dict]:
        errors = []
        for job_id, job in self._jobs.items():
            if str(job.get("status", "")).casefold() != "failed" and not job.get("error_summary"):
                continue
            errors.append(
                {
                    "job_id": job_id,
                    "job_name": job.get("name", "Unnamed Job"),
                    "run_date": job.get("last_run", "Never"),
                    "records": job.get("records", "0"),
                    "error_type": job.get("error_type", "Execution issue"),
                    "recommended_fix": job.get("recommended_fix", "Review selectors and retry."),
                }
            )
        return errors

    def _prepare_job_runtime(self, job_id: int) -> None:
        runtime = self._runtime.setdefault(job_id, {})
        runtime["execution_log"] = []
        runtime["recent_records"] = []
        runtime["worker"] = None
        runtime["thread"] = None
        runtime["active"] = False
        runtime["paused"] = False

    def _handle_progress(self, job_id: int, message: str, completed: int, total: int) -> None:
        job = self._jobs.get(job_id)
        if job is None:
            return
        if total > 0:
            job["progress"] = max(0, min(100, round((completed / total) * 100)))
        job["current_action"] = message
        self._emit_job_update(job_id)

    def _handle_records_batch(self, job_id: int, payload: object) -> None:
        job = self._jobs.get(job_id)
        runtime = self._runtime.get(job_id)
        if job is None or runtime is None:
            return
        records = list(payload) if isinstance(payload, list) else []
        if not records:
            return

        total_records = int(job.get("records", "0") or 0) + len(records)
        job["records"] = str(total_records)
        job["countries"] = str(
            len(
                {
                    record.get("location", "")
                    for record in runtime.get("all_records", []) + records
                    if record.get("location")
                }
            )
        )
        runtime.setdefault("all_records", []).extend(records)
        runtime["recent_records"] = records[-3:]
        job["recent_records"] = self._build_recent_records(records[-3:])
        self.records_extracted.emit(records)
        self._emit_job_update(job_id)

    def _handle_log_line(self, job_id: int, line: str) -> None:
        self._append_log(job_id, line)
        self._emit_job_update(job_id)

    def _handle_status_payload(self, job_id: int, payload: object) -> None:
        job = self._jobs.get(job_id)
        if job is None or not isinstance(payload, dict):
            return
        job.update(payload)
        self._emit_job_update(job_id)

    def _handle_finished(self, job_id: int, result: object) -> None:
        job = self._jobs.get(job_id)
        runtime = self._runtime.get(job_id)
        if job is None or runtime is None:
            return

        status = "completed"
        execution_log = []
        error_summary = ""
        if isinstance(result, dict):
            status = str(result.get("status", "completed")).casefold()
            execution_log = list(result.get("execution_log", []))
            error_summary = str(result.get("error_summary", "")).strip()

        for line in execution_log:
            self._append_log(job_id, line)

        job["last_run"] = datetime.now().strftime("%b %d, %Y %I:%M %p")
        job["progress"] = 100 if status == "completed" else job.get("progress", 0)
        job["status"] = "failed" if status in {"failed", "blocked"} else "idle"
        job["error_summary"] = error_summary
        job["error_type"] = "Zero records" if status == "no results" else ("Blocked" if status == "blocked" else "")
        job["recommended_fix"] = (
            "Use the Selector Tester tool to verify your field mapping."
            if error_summary
            else ""
        )

        self._log_result_to_console(job, result)
        if status in {"failed", "blocked", "no results"}:
            self._emit_error(job_id)

        self._cleanup_runtime(job_id)
        self._emit_job_update(job_id)

    def _handle_failed(self, job_id: int, error_message: str) -> None:
        job = self._jobs.get(job_id)
        if job is None:
            return
        job["status"] = "failed"
        job["last_run"] = datetime.now().strftime("%b %d, %Y %I:%M %p")
        job["error_summary"] = error_message
        job["error_type"] = "Execution error"
        job["recommended_fix"] = "Review the execution log and selector configuration."
        self.last_error = error_message
        self._append_log(job_id, f"ERROR: {error_message}")
        print(f"[Scraper Job Failed] {job.get('name', 'Unnamed Job')}")
        print(error_message)
        self._emit_error(job_id)
        self._cleanup_runtime(job_id)
        self._emit_job_update(job_id)

    def _cleanup_runtime(self, job_id: int) -> None:
        runtime = self._runtime.setdefault(job_id, {})
        runtime["worker"] = None
        runtime["thread"] = None
        runtime["active"] = False
        runtime["paused"] = False

    def _append_log(self, job_id: int, line: str) -> None:
        runtime = self._runtime.setdefault(job_id, {})
        timestamp = datetime.now().strftime("%H:%M:%S")
        formatted = f"[{timestamp}] {line}"
        runtime.setdefault("execution_log", []).append(formatted)
        job = self._jobs.get(job_id)
        if job is not None:
            job["execution_log"] = list(runtime["execution_log"])

    def _emit_job_update(self, job_id: int) -> None:
        job = self._jobs.get(job_id)
        if job is None:
            return
        job["status_color"] = self._status_color(job.get("status"))
        self.job_updated.emit(dict(job))

    def _emit_error(self, job_id: int) -> None:
        job = self._jobs.get(job_id)
        if job is None:
            return
        self.error_logged.emit(
            {
                "job_id": job_id,
                "job_name": job.get("name", "Unnamed Job"),
                "run_date": job.get("last_run", "Never"),
                "records": job.get("records", "0"),
                "error_type": job.get("error_type", "Execution issue"),
                "recommended_fix": job.get("recommended_fix", "Review selectors and retry."),
            }
        )

    def _build_recent_records(self, records: list[dict]) -> list[str]:
        summaries = []
        for record in records:
            summaries.append(
                " | ".join(
                    filter(
                        None,
                        [
                            record.get("company_name", ""),
                            record.get("website_url", ""),
                            record.get("industry", ""),
                        ],
                    )
                )
            )
        return summaries

    def _log_result_to_console(self, job: dict, result: object) -> None:
        print(f"[Scraper Job Completed] {job.get('name', 'Unnamed Job')}")
        print(json.dumps(result, indent=2, default=str, ensure_ascii=False))

    def _has_runnable_target(self, job: dict) -> bool:
        return bool(self._job_urls(job))

    def _find_duplicate_running_job_name(self, job_id: int) -> str:
        job = self._jobs.get(job_id)
        if job is None:
            return ""
        target_urls = set(self._job_urls(job))
        if not target_urls:
            return ""
        for existing_job_id, existing in self._jobs.items():
            if existing_job_id == job_id:
                continue
            if not self._is_running(existing):
                continue
            if target_urls.intersection(self._job_urls(existing)):
                return existing.get("name", "Unnamed Job")
        return ""

    def _job_urls(self, job: dict) -> list[str]:
        batch_urls = job.get("batch_urls", [])
        if isinstance(batch_urls, str):
            urls = [line.strip() for line in batch_urls.splitlines() if line.strip()]
        else:
            urls = [str(url).strip() for url in batch_urls if str(url).strip()]
        if urls:
            return urls
        target_url = str(job.get("target_url", "")).strip()
        return [target_url] if target_url and target_url != "-" else []

    def _is_running(self, job: dict) -> bool:
        return str(job.get("status", "")).casefold() in {"running", "active"}

    def _status_color(self, status: object) -> str:
        normalized = str(status or "").casefold()
        if normalized in {"running", "active"}:
            return "running"
        if normalized == "failed":
            return "failed"
        if normalized in {"queued", "scheduled"}:
            return "queued"
        return "paused"
