from __future__ import annotations

from services.job_runner_service import JobRunnerService


class MainController:
    def __init__(self, main_window):
        self.main_window = main_window
        self.job_runner = JobRunnerService(parent=main_window)

    def attach_views(self):
        """Attach backend services to views without changing the existing UI structure."""
        self.main_window.scraper_view.set_job_runner(self.job_runner)
        self.job_runner.records_extracted.connect(self.main_window.data_view.append_records)
        self.job_runner.error_logged.connect(self.main_window.error_log_view.add_error)
        self.main_window.error_log_view.load_errors(self.job_runner.get_error_rows())
        self.main_window.error_log_view.reconfigure_requested.connect(
            self.main_window.scraper_view.open_configuration_by_job_id
        )

    def navigate(self, view_name: str):
        self.main_window.navigate(view_name)
