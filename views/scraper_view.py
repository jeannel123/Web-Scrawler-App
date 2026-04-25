from __future__ import annotations

from copy import deepcopy
import json

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QBoxLayout,
    QButtonGroup,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from services.scraping_service import ScrapingService
from services.site_profiles import detect_site_profile, get_site_profile, list_site_profiles


class JobConfigurationDialog(QDialog):
    def __init__(self, job=None, parent=None):
        super().__init__(parent)
        self.job = job or {}
        self.scraping_service = ScrapingService()
        self.setModal(True)
        self.setWindowTitle("Edit Scraping Job")
        self.setMinimumWidth(860)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        shell = QFrame()
        shell.setObjectName("config-shell")
        shell_layout = QVBoxLayout(shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)

        header = QFrame()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(24, 20, 20, 18)
        header_layout.setSpacing(12)

        title = QLabel("Edit Scraping Job")
        title.setObjectName("config-title")
        header_layout.addWidget(title)
        header_layout.addStretch()

        close_btn = QPushButton("×")
        close_btn.setObjectName("config-close-btn")
        close_btn.setFixedSize(32, 32)
        close_btn.clicked.connect(self.reject)
        header_layout.addWidget(close_btn)
        shell_layout.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        shell_layout.addWidget(scroll)

        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(24, 22, 24, 22)
        body_layout.setSpacing(18)
        scroll.setWidget(body)

        self.job_name_input = self._line_edit(
            self.job.get("raw_name", self.job.get("name", "APAC Company Directory"))
        )
        body_layout.addWidget(self._field("Job Name *", self.job_name_input))

        profile_grid = QGridLayout()
        profile_grid.setHorizontalSpacing(18)
        profile_grid.setVerticalSpacing(14)

        self.site_profile_combo = self._combo(
            list_site_profiles(),
            self.job.get(
                "site_profile",
                detect_site_profile(self.job.get("target_url", "")),
            ),
        )
        self.site_profile_combo.currentTextChanged.connect(self._apply_site_profile)
        profile_grid.addWidget(self._field("Site Profile", self.site_profile_combo), 0, 0)

        self.url_mode_combo = self._combo(
            ["Single URL", "Batch URL"],
            self.job.get("url_mode", "Single URL"),
        )
        self.url_mode_combo.currentTextChanged.connect(self._update_url_mode)
        profile_grid.addWidget(self._field("URL Input Mode", self.url_mode_combo), 0, 1)
        body_layout.addLayout(profile_grid)

        self.target_url_input = self._line_edit(self.job.get("target_url", ""))
        body_layout.addWidget(self._field("Target URL *", self.target_url_input))

        self.batch_urls_input = QTextEdit()
        self.batch_urls_input.setObjectName("config-textarea")
        self.batch_urls_input.setMinimumHeight(96)
        self.batch_urls_input.setPlainText(
            "\n".join(self.job.get("batch_urls", []))
            if isinstance(self.job.get("batch_urls"), list)
            else str(self.job.get("batch_urls", "")).strip()
        )
        body_layout.addWidget(self._field("Batch URLs", self.batch_urls_input))

        batch_actions = QHBoxLayout()
        batch_actions.setSpacing(10)
        self.discover_categories_btn = QPushButton("Auto-Discover Categories")
        self.discover_categories_btn.setObjectName("config-secondary-btn")
        self.discover_categories_btn.clicked.connect(self._discover_categories)
        batch_actions.addWidget(self.discover_categories_btn)
        batch_actions.addStretch()
        body_layout.addLayout(batch_actions)

        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(14)

        self.technique_combo = self._combo(
            ["HTML Parsing (Static)", "JS Rendering (Dynamic)", "API-based"],
            self.job.get("scraping_technique", "JS Rendering (Dynamic)"),
        )
        grid.addWidget(self._field("Scraping Technique", self.technique_combo), 0, 0)

        self.depth_spin = self._spinbox(
            minimum=1,
            maximum=3,
            value=int(self.job.get("crawl_depth", 1) or 1),
        )
        grid.addWidget(self._field("Crawl Depth", self.depth_spin), 0, 1)

        self.selector_combo = self._combo(
            ["CSS Selector", "XPath", "API Endpoint"],
            self.job.get("selector_type", "CSS Selector"),
        )
        grid.addWidget(self._field("Selector Type", self.selector_combo), 1, 0)

        self.schedule_combo = self._combo(
            ["Daily", "Weekly", "Monthly", "Custom CRON", "Manual"],
            self.job.get("schedule", "Manual"),
        )
        grid.addWidget(self._field("Schedule", self.schedule_combo), 1, 1)

        self.rate_limit_spin = self._doublespinbox(
            minimum=0.1,
            maximum=30.0,
            value=float(self.job.get("rate_limit_rps", 2.0) or 2.0),
            decimals=1,
            suffix=" req/sec",
        )
        grid.addWidget(self._field("Rate Limit", self.rate_limit_spin), 2, 0)

        retry_shell = QWidget()
        retry_layout = QHBoxLayout(retry_shell)
        retry_layout.setContentsMargins(0, 0, 0, 0)
        retry_layout.setSpacing(10)
        self.retry_attempts_spin = self._spinbox(
            minimum=0,
            maximum=20,
            value=int(self.job.get("retry_attempts", 3) or 3),
        )
        self.retry_delay_spin = self._spinbox(
            minimum=0,
            maximum=60,
            value=int(self.job.get("retry_delay_minutes", 5) or 5),
        )
        retry_layout.addWidget(self.retry_attempts_spin)
        retry_layout.addWidget(self.retry_delay_spin)
        grid.addWidget(self._field("Retry Attempts / Delay", retry_shell), 2, 1)

        body_layout.addLayout(grid)

        pagination_frame = QFrame()
        pagination_frame.setObjectName("pagination-frame")
        pagination_layout = QGridLayout(pagination_frame)
        pagination_layout.setContentsMargins(16, 16, 16, 16)
        pagination_layout.setHorizontalSpacing(18)
        pagination_layout.setVerticalSpacing(14)

        self.pagination_type_combo = self._combo(
            ["Auto-detect", "URL Pattern", "Infinite Scroll", "None"],
            self.job.get("pagination_type", "Auto-detect"),
        )
        self.pagination_type_combo.currentTextChanged.connect(self._update_pagination_inputs)
        pagination_layout.addWidget(self._field("Pagination Type", self.pagination_type_combo), 0, 0)

        self.pagination_pattern_input = self._line_edit(
            self.job.get("pagination_url_pattern", "")
        )
        pagination_layout.addWidget(self._field("URL Pattern", self.pagination_pattern_input), 0, 1)

        self.max_pages_spin = self._spinbox(
            minimum=1,
            maximum=500,
            value=int(self.job.get("max_pages", 10) or 10),
        )
        pagination_layout.addWidget(self._field("Max Pages", self.max_pages_spin), 1, 0)

        self.page_delay_spin = self._doublespinbox(
            minimum=1.0,
            maximum=30.0,
            value=float(self.job.get("page_delay_seconds", 2.0) or 2.0),
            decimals=1,
            suffix=" sec",
        )
        pagination_layout.addWidget(self._field("Page Delay", self.page_delay_spin), 1, 1)
        body_layout.addWidget(pagination_frame)

        mapping_label = QLabel("Field Mapping (JSON) *")
        mapping_label.setObjectName("config-label")
        body_layout.addWidget(mapping_label)

        mapping_actions = QHBoxLayout()
        mapping_actions.setSpacing(10)
        self.format_json_btn = QPushButton("Format JSON")
        self.format_json_btn.setObjectName("config-secondary-btn")
        self.format_json_btn.clicked.connect(self._format_json)
        mapping_actions.addWidget(self.format_json_btn)

        self.analyze_page_btn = QPushButton("Analyze Page")
        self.analyze_page_btn.setObjectName("config-secondary-btn")
        self.analyze_page_btn.clicked.connect(self._analyze_page)
        mapping_actions.addWidget(self.analyze_page_btn)

        self.test_selectors_btn = QPushButton("Test Selectors")
        self.test_selectors_btn.setObjectName("config-secondary-btn")
        self.test_selectors_btn.clicked.connect(self._test_selectors)
        mapping_actions.addWidget(self.test_selectors_btn)
        mapping_actions.addStretch()
        body_layout.addLayout(mapping_actions)

        self.field_mapping_input = QTextEdit()
        self.field_mapping_input.setObjectName("config-textarea")
        self.field_mapping_input.setMinimumHeight(140)
        self.field_mapping_input.setPlainText(
            self._stringify_mapping(
                self.job.get(
                    "field_mapping",
                    {},
                )
            )
        )
        self.field_mapping_input.textChanged.connect(self._validate_json)
        body_layout.addWidget(self.field_mapping_input)

        self.json_error_label = QLabel("")
        self.json_error_label.setObjectName("config-error")
        body_layout.addWidget(self.json_error_label)

        self.selector_results = QTextEdit()
        self.selector_results.setObjectName("config-results")
        self.selector_results.setReadOnly(True)
        self.selector_results.setMinimumHeight(180)
        body_layout.addWidget(self.selector_results)

        footer = QFrame()
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(24, 18, 24, 18)
        footer_layout.setSpacing(12)
        footer_layout.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("config-secondary-btn")
        cancel_btn.clicked.connect(self.reject)
        footer_layout.addWidget(cancel_btn)

        self.save_btn = QPushButton("Save Changes")
        self.save_btn.setObjectName("config-primary-btn")
        self.save_btn.clicked.connect(self._save_if_valid)
        footer_layout.addWidget(self.save_btn)

        shell_layout.addWidget(footer)
        layout.addWidget(shell)

        self._apply_styles()
        self._update_url_mode()
        self._update_pagination_inputs()
        self._validate_json()

    def _apply_styles(self):
        self.setStyleSheet(
            """
            QDialog {
                background: #e6f4ea;
            }
            QFrame#config-shell {
                background: #ffffff;
                border: 1px solid #d7e9da;
                border-radius: 16px;
            }
            QFrame#pagination-frame {
                background: #f7fbf8;
                border: 1px solid #dce8df;
                border-radius: 12px;
            }
            QLabel#config-title {
                font-size: 16px;
                font-weight: 700;
                color: #16301d;
            }
            QLabel#config-label {
                font-size: 12px;
                font-weight: 700;
                color: #24382c;
                padding-bottom: 4px;
            }
            QLabel#config-error {
                font-size: 12px;
                font-weight: 600;
                color: #c74646;
            }
            QLineEdit#config-input, QComboBox#config-combo, QTextEdit#config-textarea,
            QTextEdit#config-results, QSpinBox#config-spin, QDoubleSpinBox#config-spin {
                background: #ffffff;
                border: 1px solid #d4ddd6;
                border-radius: 10px;
                color: #1d1d1d;
                font-size: 13px;
                padding: 10px 12px;
            }
            QTextEdit#config-results {
                background: #f7fbf8;
            }
            QPushButton#config-close-btn {
                background: transparent;
                border: none;
                border-radius: 16px;
                color: #36543c;
                font-size: 20px;
            }
            QPushButton#config-close-btn:hover {
                background: #edf7ef;
            }
            QPushButton#config-secondary-btn, QPushButton#config-primary-btn {
                min-height: 38px;
                padding: 0 18px;
                border-radius: 10px;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton#config-secondary-btn {
                background: #ffffff;
                border: 1px solid #c9d9cc;
                color: #1f3225;
            }
            QPushButton#config-secondary-btn:hover {
                background: #f4faf5;
            }
            QPushButton#config-primary-btn {
                background: #d7ecd9;
                border: 1px solid #a8cfad;
                color: #1f3225;
            }
            QPushButton#config-primary-btn:hover {
                background: #c8e6c9;
            }
            """
        )

    def _field(self, label_text, widget):
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        label = QLabel(label_text)
        label.setObjectName("config-label")
        layout.addWidget(label)
        layout.addWidget(widget)
        return container

    def _line_edit(self, value):
        widget = QLineEdit(str(value))
        widget.setObjectName("config-input")
        return widget

    def _combo(self, options, value):
        widget = QComboBox()
        widget.setObjectName("config-combo")
        widget.addItems(options)
        index = widget.findText(str(value))
        widget.setCurrentIndex(index if index >= 0 else 0)
        return widget

    def _spinbox(self, *, minimum, maximum, value):
        widget = QSpinBox()
        widget.setObjectName("config-spin")
        widget.setRange(minimum, maximum)
        widget.setValue(value)
        return widget

    def _doublespinbox(self, *, minimum, maximum, value, decimals, suffix=""):
        widget = QDoubleSpinBox()
        widget.setObjectName("config-spin")
        widget.setRange(minimum, maximum)
        widget.setDecimals(decimals)
        widget.setValue(value)
        if suffix:
            widget.setSuffix(suffix)
        return widget

    def _stringify_mapping(self, mapping):
        if isinstance(mapping, str):
            try:
                parsed = json.loads(mapping)
                return json.dumps(parsed, indent=2, ensure_ascii=False)
            except json.JSONDecodeError:
                return mapping
        return json.dumps(mapping or {}, indent=2, ensure_ascii=False)

    def _update_url_mode(self):
        batch_mode = self.url_mode_combo.currentText() == "Batch URL"
        self.target_url_input.parentWidget().setVisible(not batch_mode)
        self.batch_urls_input.parentWidget().setVisible(batch_mode)
        self.discover_categories_btn.setVisible(batch_mode)

    def _update_pagination_inputs(self):
        show_pattern = self.pagination_type_combo.currentText() == "URL Pattern"
        self.pagination_pattern_input.parentWidget().setVisible(show_pattern)

    def _validate_json(self):
        content = self.field_mapping_input.toPlainText().strip()
        if not content:
            self.json_error_label.setText("Field Mapping JSON is required.")
            self.field_mapping_input.setStyleSheet(
                "border: 1.5px solid #c74646; border-radius: 10px;"
            )
            self.save_btn.setEnabled(False)
            return False
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            self.json_error_label.setText(f"Invalid JSON: {exc.msg}")
            self.field_mapping_input.setStyleSheet(
                "border: 1.5px solid #c74646; border-radius: 10px;"
            )
            self.save_btn.setEnabled(False)
            return False
        if not isinstance(parsed, dict):
            self.json_error_label.setText("Field Mapping must be a JSON object.")
            self.field_mapping_input.setStyleSheet(
                "border: 1.5px solid #c74646; border-radius: 10px;"
            )
            self.save_btn.setEnabled(False)
            return False
        self.json_error_label.setText("JSON looks good.")
        self.field_mapping_input.setStyleSheet("")
        self.save_btn.setEnabled(True)
        return True

    def _format_json(self):
        if not self._validate_json():
            return
        parsed = json.loads(self.field_mapping_input.toPlainText())
        self.field_mapping_input.setPlainText(
            json.dumps(parsed, indent=2, ensure_ascii=False)
        )

    def _apply_site_profile(self, profile_name):
        profile = get_site_profile(profile_name)
        if profile_name == "Custom":
            return
        self.technique_combo.setCurrentText(profile["scraping_technique"])
        self.selector_combo.setCurrentText(profile["selector_type"])
        self.rate_limit_spin.setValue(float(profile["rate_limit_rps"]))
        self.retry_attempts_spin.setValue(int(profile["retry_attempts"]))
        self.retry_delay_spin.setValue(int(profile["retry_delay_minutes"]))
        self.pagination_type_combo.setCurrentText(profile["pagination_type"])
        self.pagination_pattern_input.setText(profile["pagination_url_pattern"])
        self.max_pages_spin.setValue(int(profile["max_pages"]))
        self.page_delay_spin.setValue(float(profile["page_delay_seconds"]))
        if profile.get("field_mapping"):
            self.field_mapping_input.setPlainText(
                json.dumps(profile["field_mapping"], indent=2, ensure_ascii=False)
            )
        self.selector_results.setPlainText(
            "Profile applied.\n\nKnown CAPTCHA points:\n- "
            + "\n- ".join(profile.get("known_captcha_points", []) or ["None"])
        )
        self._update_pagination_inputs()
        self._validate_json()

    def _analyze_page(self):
        target_url = self._primary_analysis_url()
        if not target_url:
            QMessageBox.warning(self, "Analyze Page", "Enter a target URL first.")
            return
        result = self.scraping_service.suggest_selectors(
            target_url,
            technique=self.technique_combo.currentText(),
            selector_type=self.selector_combo.currentText(),
        )
        if result.get("mapping"):
            self.field_mapping_input.setPlainText(
                json.dumps(result["mapping"], indent=2, ensure_ascii=False)
            )
        lines = ["Smart Selector Suggester"]
        for field_name, samples in result.get("samples", {}).items():
            lines.append(f"\n{field_name}:")
            for sample in samples[:3]:
                lines.append(f"  • {sample}")
        if len(lines) == 1:
            lines.append("\nNo selector suggestions were found.")
        self.selector_results.setPlainText("\n".join(lines))
        self._validate_json()

    def _test_selectors(self):
        target_url = self._primary_analysis_url()
        if not target_url:
            QMessageBox.warning(self, "Test Selectors", "Enter a target URL first.")
            return
        if not self._validate_json():
            QMessageBox.warning(self, "Test Selectors", "Fix the field mapping JSON first.")
            return
        result = self.scraping_service.test_selectors(
            target_url,
            technique=self.technique_combo.currentText(),
            selector_type=self.selector_combo.currentText(),
            field_mapping=self.field_mapping_input.toPlainText().strip(),
        )
        lines = [f"Selector Tester — {result.get('page_title', 'Untitled Page')}"]
        for entry in result.get("results", []):
            marker = "✓ Found" if entry.get("found") else "✗ Not found"
            sample = entry.get("sample", "")
            suffix = f" — {sample}" if sample else " — selector does not match any element"
            lines.append(f"{marker}: {entry.get('field')}{suffix}")
        if len(lines) == 1:
            lines.append("No selectors were tested.")
        self.selector_results.setPlainText("\n".join(lines))

    def _discover_categories(self):
        base_url = self.target_url_input.text().strip()
        if not base_url:
            QMessageBox.warning(self, "Category Discovery", "Enter a base URL first.")
            return
        suggestions = self.scraping_service.suggest_selectors(base_url)
        discovered = []
        if "clutch.co" in base_url.casefold():
            discovered = [
                base_url.rstrip("/"),
                f"{base_url.rstrip('/')}/digital-marketing",
                f"{base_url.rstrip('/')}/developers",
            ]
        if not discovered:
            QMessageBox.information(
                self,
                "Category Discovery",
                "No supported category discovery pattern was found for this URL yet.",
            )
            return
        self.batch_urls_input.setPlainText("\n".join(discovered))
        self.selector_results.setPlainText(
            "Category Auto-Discovery prepared the following URLs:\n\n- "
            + "\n- ".join(discovered)
        )
        self.url_mode_combo.setCurrentText("Batch URL")
        self._update_url_mode()

    def _primary_analysis_url(self):
        if self.url_mode_combo.currentText() == "Batch URL":
            urls = [line.strip() for line in self.batch_urls_input.toPlainText().splitlines() if line.strip()]
            return urls[0] if urls else ""
        return self.target_url_input.text().strip()

    def _save_if_valid(self):
        if not self._validate_json():
            QMessageBox.warning(self, "Invalid JSON", "Fix the field mapping JSON before saving.")
            return
        if self.url_mode_combo.currentText() == "Single URL" and not self.target_url_input.text().strip():
            QMessageBox.warning(self, "Missing URL", "Target URL is required.")
            return
        if self.url_mode_combo.currentText() == "Batch URL" and not self.batch_urls_input.toPlainText().strip():
            QMessageBox.warning(self, "Missing URLs", "Enter at least one batch URL.")
            return
        self.accept()

    def get_job(self):
        batch_urls = [
            line.strip()
            for line in self.batch_urls_input.toPlainText().splitlines()
            if line.strip()
        ]
        field_mapping_text = self.field_mapping_input.toPlainText().strip()
        parsed_mapping = json.loads(field_mapping_text) if field_mapping_text else {}
        return {
            "id": self.job.get("id"),
            "raw_name": self.job_name_input.text().strip(),
            "name": self.job_name_input.text().strip(),
            "site_profile": self.site_profile_combo.currentText(),
            "url_mode": self.url_mode_combo.currentText(),
            "target_url": self.target_url_input.text().strip(),
            "batch_urls": batch_urls,
            "scraping_technique": self.technique_combo.currentText(),
            "crawl_depth": int(self.depth_spin.value()),
            "selector_type": self.selector_combo.currentText(),
            "schedule": self.schedule_combo.currentText(),
            "rate_limit_rps": float(self.rate_limit_spin.value()),
            "retry_attempts": int(self.retry_attempts_spin.value()),
            "retry_delay_minutes": int(self.retry_delay_spin.value()),
            "field_mapping": parsed_mapping,
            "pagination_type": self.pagination_type_combo.currentText(),
            "pagination_url_pattern": self.pagination_pattern_input.text().strip(),
            "max_pages": int(self.max_pages_spin.value()),
            "page_delay_seconds": float(self.page_delay_spin.value()),
        }


class NewJobConfigurationDialog(JobConfigurationDialog):
    def __init__(self, parent=None):
        super().__init__(job=None, parent=parent)
        self.setWindowTitle("New Scraping Job")
        self.save_btn.setText("Create Job")
        title = self.findChild(QLabel, "config-title")
        if title is not None:
            title.setText("New Scraping Job")


class ScraperView(QWidget):
    TAB_ORDER = ["All Jobs", "Active", "Scheduled", "Idle", "Failed"]

    def __init__(self):
        super().__init__()
        self.setObjectName("scraper-view")
        self.job_runner = None
        self.all_job_records = []
        self.jobs_by_tab = {tab: [] for tab in self.TAB_ORDER}
        self.current_tab = "All Jobs"
        self.filter_buttons = {}
        self.init_ui()

    def init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("scraper-scroll")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        scroll_content = QWidget()
        scroll_content.setObjectName("scraper-scroll-content")
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.setSpacing(0)

        self.dashboard_card = QFrame()
        self.dashboard_card.setObjectName("dashboard-card")
        self.dashboard_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(15)
        shadow.setOffset(0, 3)
        shadow.setColor(QColor(0, 0, 0, 20))
        self.dashboard_card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(self.dashboard_card)
        card_layout.setContentsMargins(12, 12, 12, 12)
        card_layout.setSpacing(14)
        card_layout.addWidget(self._build_header())
        card_layout.addWidget(self._build_filter_tabs())

        self.jobs_list = QWidget()
        self.jobs_list_layout = QVBoxLayout(self.jobs_list)
        self.jobs_list_layout.setContentsMargins(0, 0, 0, 0)
        self.jobs_list_layout.setSpacing(12)
        card_layout.addWidget(self.jobs_list)

        scroll_layout.addWidget(self.dashboard_card)
        self.scroll_area.setWidget(scroll_content)
        root_layout.addWidget(self.scroll_area)

        self._apply_styles()
        self.load_job_records([])

    def _build_header(self):
        header = QWidget()
        self.header_layout = QBoxLayout(QBoxLayout.LeftToRight, header)
        self.header_layout.setContentsMargins(0, 0, 0, 0)
        self.header_layout.setSpacing(16)

        title_block = QWidget()
        title_layout = QVBoxLayout(title_block)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(6)
        title = QLabel("Job Configuration")
        title.setObjectName("jobs-page-title")
        self.jobs_count_label = QLabel("0 Jobs")
        self.jobs_count_label.setObjectName("jobs-count-label")
        title_layout.addWidget(title)
        title_layout.addWidget(self.jobs_count_label, 0, Qt.AlignLeft)

        self.header_layout.addWidget(title_block)
        self.header_layout.addStretch()

        self.new_job_btn = QPushButton("+ New Job")
        self.new_job_btn.setObjectName("jobs-new-btn")
        self.new_job_btn.clicked.connect(self._on_new_job_clicked)
        self.header_layout.addWidget(self.new_job_btn)

        self.merge_btn = QPushButton("Merge Duplicates")
        self.merge_btn.setObjectName("jobs-new-btn")
        self.merge_btn.clicked.connect(self.merge_duplicate_jobs)
        self.header_layout.addWidget(self.merge_btn)

        self.run_all_btn = QPushButton("▶ Run All")
        self.run_all_btn.setObjectName("jobs-run-all-btn")
        self.run_all_btn.clicked.connect(self.run_all_jobs)
        self.header_layout.addWidget(self.run_all_btn)
        return header

    def _build_filter_tabs(self):
        shell = QFrame()
        shell.setObjectName("jobs-tabs-shell")
        layout = QHBoxLayout(shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.filter_group = QButtonGroup(self)
        self.filter_group.setExclusive(True)

        for index, label in enumerate(self.TAB_ORDER):
            button = QPushButton(label)
            button.setObjectName("jobs-filter-tab")
            button.setCheckable(True)
            button.setProperty("isLast", index == len(self.TAB_ORDER) - 1)
            button.clicked.connect(lambda checked=False, tab_label=label: self._handle_tab_change(tab_label))
            self.filter_group.addButton(button, index)
            self.filter_buttons[label] = button
            layout.addWidget(button, 1)

        self.filter_buttons["All Jobs"].setChecked(True)
        return shell

    def _build_job_card(self, job):
        card = QFrame()
        card.setObjectName("job-card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(12)

        top = QBoxLayout(QBoxLayout.LeftToRight)
        top.setSpacing(16)
        top.addLayout(self._build_info_column("JOB NAME", job["name"], job["target_meta"], value_object="job-name"), 3)
        top.addLayout(self._build_info_column("TARGET URL", job["display_target"], job["pagination_summary"], value_object="job-link"), 4)
        top.addLayout(self._build_info_column("SCHEDULE", job["schedule"], job["schedule_meta"], chip=True, chip_role="schedule"), 2)
        top.addLayout(self._build_info_column("TECHNIQUE", job["scraping_technique"], job["technique_meta"], chip=True, chip_role="technique"), 2)
        layout.addLayout(top)

        badge_row = QHBoxLayout()
        badge_row.setSpacing(10)
        for text, role in [
            (job["config_status"], job["config_role"]),
            (f"Depth {job['crawl_depth']}", "detail"),
            (job["selector_type"], "detail"),
            (f"{job['pagination_type']} / {job['max_pages']} pages", "detail"),
            (job["site_profile"], "profile"),
        ]:
            badge_row.addWidget(self._chip(text, role))
        badge_row.addStretch()
        layout.addLayout(badge_row)

        stats = QHBoxLayout()
        stats.setSpacing(28)
        stats.addWidget(self._build_stat_label("Records extracted:", job["records"]))
        stats.addWidget(self._build_stat_label("Countries:", job["countries"]))
        stats.addWidget(self._build_stat_label("Last run:", job["last_run"]))
        stats.addStretch()
        layout.addLayout(stats)

        progress_title = QLabel("Progress")
        progress_title.setObjectName("job-progress-label")
        layout.addWidget(progress_title)
        progress_layout = QHBoxLayout()
        progress_bar = QFrame()
        progress_bar.setObjectName("job-progress-track")
        progress_bar_layout = QHBoxLayout(progress_bar)
        progress_bar_layout.setContentsMargins(0, 0, 0, 0)
        progress_fill = QFrame()
        progress_fill.setStyleSheet(f"background-color: {job['progress_color']}; border-radius: 3px;")
        progress_fill.setFixedHeight(6)
        progress_fill.setFixedWidth(max(0, int(job["progress"] * 5.5)))
        progress_bar_layout.addWidget(progress_fill)
        progress_bar_layout.addStretch()
        progress_layout.addWidget(progress_bar, 1)
        progress_value = QLabel(f"{job['progress']}%")
        progress_value.setObjectName("job-progress-value")
        progress_layout.addWidget(progress_value)
        layout.addLayout(progress_layout)

        live_panel = QFrame()
        live_panel.setObjectName("job-live-panel")
        live_layout = QVBoxLayout(live_panel)
        live_layout.setContentsMargins(12, 12, 12, 12)
        live_layout.setSpacing(6)
        for line in [
            f"Status indicator: {job.get('status_indicator', 'waiting')}",
            f"Current action: {job['current_action']}",
            f"Records found this page: {job['records_found_this_page']}",
            f"Total records so far: {job['records']}",
            f"Pages completed: {job['pages_completed']} / {job['total_pages']}",
            f"Estimated time remaining: ~{job['estimated_minutes_remaining']} minute(s)",
            f"Current URL: {job['current_url'] or job['display_target']}",
            job.get("url_progress_text", "URL 0: waiting"),
            job["page_counter_text"],
        ]:
            label = QLabel(line)
            label.setObjectName("job-live-line")
            label.setWordWrap(True)
            live_layout.addWidget(label)

        if job["recent_records"]:
            recent_header = QLabel("Records Stream")
            recent_header.setObjectName("job-stream-title")
            live_layout.addWidget(recent_header)
            for record_line in job["recent_records"][-3:]:
                recent = QLabel(f"→ {record_line}")
                recent.setObjectName("job-live-line")
                recent.setWordWrap(True)
                live_layout.addWidget(recent)
        layout.addWidget(live_panel)

        if job.get("error_summary"):
            error_box = QLabel(job["error_summary"])
            error_box.setObjectName("job-error-summary")
            error_box.setWordWrap(True)
            layout.addWidget(error_box)

        if job.get("show_log") or job["execution_log"]:
            log_header = QLabel("Execution Log")
            log_header.setObjectName("job-stream-title")
            layout.addWidget(log_header)
            log_box = QTextEdit()
            log_box.setObjectName("job-log-box")
            log_box.setReadOnly(True)
            log_box.setMinimumHeight(120)
            log_box.setPlainText("\n".join(job["execution_log"][-20:]))
            layout.addWidget(log_box)

        divider = QFrame()
        divider.setObjectName("job-divider")
        divider.setFixedHeight(1)
        layout.addWidget(divider)

        footer = QWidget()
        footer_layout = QBoxLayout(QBoxLayout.LeftToRight, footer)
        footer_layout.setContentsMargins(0, 0, 0, 0)
        footer_layout.setSpacing(12)
        status = QLabel(job["status"])
        status.setObjectName("job-status-chip")
        status.setProperty("statusType", job["status_color"])
        footer_layout.addWidget(status)
        footer_layout.addStretch()

        for label, variant, handler in [
            (self._primary_action_label(job), self._primary_action_variant(job), lambda checked=False, job_id=job.get("id"): self._toggle_run_state(job_id)),
            ("Configure", "neutral", lambda checked=False, payload=deepcopy(job): self.open_configuration(payload)),
            ("View Log" if not job.get("show_log") else "Hide Log", "neutral", lambda checked=False, job_id=job.get("id"): self._toggle_log(job_id)),
            ("Delete", "danger", lambda checked=False, job_id=job.get("id"): self._delete_job(job_id)),
        ]:
            btn = QPushButton(label)
            btn.setObjectName("job-action-btn")
            btn.setProperty("variant", variant)
            btn.clicked.connect(handler)
            footer_layout.addWidget(btn)
        layout.addWidget(footer)
        return card

    def _build_info_column(self, label_text, value_text, helper_text, value_object="job-value", chip=False, chip_role="default"):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        label = QLabel(label_text)
        label.setObjectName("job-meta-label")
        layout.addWidget(label)
        if chip:
            value = QLabel(value_text)
            value.setObjectName("job-meta-chip")
            value.setProperty("chipRole", chip_role)
            layout.addWidget(value)
        else:
            value = QLabel(value_text)
            value.setObjectName(value_object)
            value.setWordWrap(True)
            layout.addWidget(value)
        helper = QLabel(helper_text)
        helper.setObjectName("job-helper-text")
        helper.setWordWrap(True)
        layout.addWidget(helper)
        return layout

    def _chip(self, text, role):
        label = QLabel(text)
        label.setObjectName("job-chip")
        label.setProperty("chipRole", role)
        return label

    def _build_stat_label(self, prefix, value):
        wrapper = QWidget()
        layout = QHBoxLayout(wrapper)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        prefix_label = QLabel(prefix)
        prefix_label.setObjectName("job-stat-prefix")
        value_label = QLabel(str(value))
        value_label.setObjectName("job-stat-value")
        layout.addWidget(prefix_label)
        layout.addWidget(value_label)
        return wrapper

    def set_job_runner(self, job_runner):
        if self.job_runner is not None:
            try:
                self.job_runner.job_updated.disconnect(self._apply_job_update)
            except (RuntimeError, TypeError):
                pass
        self.job_runner = job_runner
        if self.job_runner is None:
            return
        self.job_runner.job_updated.connect(self._apply_job_update)
        self._sync_job_runner()

    def _handle_tab_change(self, tab_label):
        self.current_tab = tab_label
        self._render_jobs_for_current_tab()

    def load_job_records(self, records):
        self.all_job_records = [
            self._normalize_job_record(record, index)
            for index, record in enumerate(records, start=1)
        ]
        self._sync_job_runner()
        self._refresh_jobs_ui()

    def get_total_jobs_count(self):
        return len(self.all_job_records)

    def open_configuration(self, job=None):
        dialog = JobConfigurationDialog(job=job, parent=self)
        if dialog.exec() != QDialog.Accepted:
            return
        self._save_job(dialog.get_job(), existing_id=job.get("id") if job else None)

    def open_configuration_by_job_id(self, job_id):
        for job in self.all_job_records:
            if job.get("id") == job_id:
                self.open_configuration(deepcopy(job))
                return

    def _on_new_job_clicked(self):
        dialog = NewJobConfigurationDialog(parent=self)
        if dialog.exec() != QDialog.Accepted:
            return
        self._save_job(dialog.get_job(), existing_id=None)

    def _save_job(self, job_data, existing_id=None):
        duplicate = self._find_duplicate_job(job_data, exclude_id=existing_id)
        if duplicate is not None and existing_id != duplicate.get("id"):
            choice = QMessageBox(self)
            choice.setWindowTitle("Duplicate Job Detected")
            choice.setText(
                f"A job already exists for this URL: {duplicate.get('name', 'Unnamed Job')}.\n"
                "Do you want to create another job anyway, update the existing job, or cancel?"
            )
            create_anyway = choice.addButton("Create Anyway", QMessageBox.AcceptRole)
            update_existing = choice.addButton("Update Existing", QMessageBox.YesRole)
            cancel_btn = choice.addButton("Cancel", QMessageBox.RejectRole)
            choice.exec()
            clicked = choice.clickedButton()
            if clicked == cancel_btn:
                return
            if clicked == update_existing:
                existing_id = duplicate.get("id")
            elif clicked != create_anyway:
                return

        if existing_id is not None:
            for index, existing in enumerate(self.all_job_records):
                if existing.get("id") == existing_id:
                    preserved = {
                        "execution_log": existing.get("execution_log", []),
                        "recent_records": existing.get("recent_records", []),
                        "show_log": existing.get("show_log", False),
                    }
                    merged = self._normalize_job_record({**existing, **job_data, **preserved}, existing_id)
                    self.all_job_records[index] = merged
                    break
        else:
            new_index = len(self.all_job_records) + 1
            self.all_job_records.append(self._normalize_job_record(job_data, new_index))

        self._sync_job_runner()
        self._refresh_jobs_ui()

    def _find_duplicate_job(self, job_data, exclude_id=None):
        candidate_urls = set(self._job_urls(job_data))
        if not candidate_urls:
            return None
        for existing in self.all_job_records:
            if existing.get("id") == exclude_id:
                continue
            if candidate_urls.intersection(self._job_urls(existing)):
                return existing
        return None

    def _job_urls(self, job):
        batch_urls = job.get("batch_urls", [])
        if isinstance(batch_urls, str):
            urls = [line.strip() for line in batch_urls.splitlines() if line.strip()]
        else:
            urls = [str(url).strip() for url in batch_urls if str(url).strip()]
        target = str(job.get("target_url", "")).strip()
        if target:
            urls.append(target)
        return [url for url in urls if url and url != "-"]

    def merge_duplicate_jobs(self):
        groups = {}
        for job in self.all_job_records:
            for url in self._job_urls(job):
                groups.setdefault(url, []).append(job)
        duplicate_groups = {url: jobs for url, jobs in groups.items() if len(jobs) > 1}
        if not duplicate_groups:
            self._show_action_message("Merge Duplicates", "No duplicate jobs were found.")
            return
        target_url, jobs = next(iter(duplicate_groups.items()))
        options = [job["name"] for job in jobs]
        keep_name, ok = QInputDialog.getItem(
            self,
            "Merge Duplicate Jobs",
            f"Choose which job to keep for {target_url}:",
            options,
            editable=False,
        )
        if not ok:
            return
        survivor = next(job for job in jobs if job["name"] == keep_name)
        merged_records = sum(int(job.get("records", "0") or 0) for job in jobs)
        merged_logs = []
        for job in jobs:
            merged_logs.extend(job.get("execution_log", []))
        survivor["records"] = str(merged_records)
        survivor["execution_log"] = merged_logs[-30:]
        survivor["show_log"] = True
        survivor_id = survivor["id"]
        self.all_job_records = [
            job
            for job in self.all_job_records
            if job.get("id") == survivor_id or not set(self._job_urls(job)).intersection({target_url})
        ]
        self._refresh_ids()
        self._sync_job_runner()
        self._refresh_jobs_ui()

    def _delete_job(self, job_id):
        self.all_job_records = [job for job in self.all_job_records if job.get("id") != job_id]
        self._refresh_ids()
        self._sync_job_runner()
        self._refresh_jobs_ui()

    def _refresh_ids(self):
        for index, job in enumerate(self.all_job_records, start=1):
            job["id"] = index

    def _toggle_log(self, job_id):
        for job in self.all_job_records:
            if job.get("id") == job_id:
                job["show_log"] = not bool(job.get("show_log"))
                break
        self._refresh_jobs_ui()

    def _normalize_job_record(self, record, index):
        job = dict(record)
        job["id"] = index if job.get("id") is None else job.get("id")
        job.setdefault("raw_name", job.get("name", "Untitled Job"))
        job.setdefault("name", job["raw_name"])
        job.setdefault("site_profile", detect_site_profile(job.get("target_url", "")))
        job.setdefault("url_mode", "Batch URL" if job.get("batch_urls") else "Single URL")
        job.setdefault("target_url", "")
        job.setdefault("batch_urls", [])
        job.setdefault("scraping_technique", "JS Rendering (Dynamic)")
        job.setdefault("crawl_depth", 1)
        job.setdefault("selector_type", "CSS Selector")
        job.setdefault("schedule", "Manual")
        job.setdefault("rate_limit_rps", 2.0)
        job.setdefault("retry_attempts", 3)
        job.setdefault("retry_delay_minutes", 5)
        field_mapping = job.get("field_mapping", {})
        if isinstance(field_mapping, str):
            try:
                field_mapping = json.loads(field_mapping)
            except json.JSONDecodeError:
                field_mapping = {}
        job["field_mapping"] = field_mapping
        job.setdefault("pagination_type", "Auto-detect")
        job.setdefault("pagination_url_pattern", "")
        job.setdefault("max_pages", 10)
        job.setdefault("page_delay_seconds", 2.0)
        job.setdefault("records", "0")
        job.setdefault("countries", "0")
        job.setdefault("last_run", "Never")
        job.setdefault("progress", 0)
        job.setdefault("status", "idle")
        job.setdefault("execution_log", [])
        job.setdefault("error_summary", "")
        job.setdefault("error_type", "")
        job.setdefault("recommended_fix", "")
        job.setdefault("current_action", "Ready to start")
        job.setdefault("records_found_this_page", 0)
        job.setdefault("pages_completed", 0)
        job.setdefault("total_pages", max(1, int(job.get("max_pages", 10) or 10)))
        job.setdefault("estimated_minutes_remaining", 0)
        job.setdefault("current_url", "")
        job.setdefault("url_progress_text", "URL 0: waiting")
        job.setdefault("status_indicator", "waiting")
        job.setdefault("page_counter_text", "Page 0 of 0 | 0 records collected so far")
        job.setdefault("recent_records", [])
        job.setdefault("show_log", False)
        job["display_target"] = (
            job["target_url"] if job["url_mode"] == "Single URL" else f"{len(job['batch_urls'])} batch URL(s)"
        )
        job["target_meta"] = f"Depth {job['crawl_depth']} • {job['selector_type']}"
        job["pagination_summary"] = (
            f"{job['pagination_type']} • delay {job['page_delay_seconds']}s • max {job['max_pages']} pages"
        )
        job["schedule_meta"] = f"{job['rate_limit_rps']:.1f} req/sec"
        job["technique_meta"] = f"Retry {job['retry_attempts']} / {job['retry_delay_minutes']} min"
        job["config_status"], job["config_role"] = self._configuration_status(job)
        job["status_color"] = self._status_color(job["status"])
        job["progress_color"] = self._progress_color(job["status"])
        return job

    def _configuration_status(self, job):
        has_urls = bool(self._job_urls(job))
        has_mapping = bool(job.get("field_mapping"))
        if not has_urls or not has_mapping:
            return "Not Configured", "incomplete"
        optional_missing = any(
            not job.get(key)
            for key in ("pagination_type", "rate_limit_rps", "selector_type")
        )
        if optional_missing:
            return "Partially Configured", "partial"
        return "Fully Configured", "complete"

    def _build_tab_datasets(self):
        all_jobs = list(self.all_job_records)
        self.jobs_by_tab = {
            "All Jobs": all_jobs,
            "Active": [job for job in all_jobs if str(job.get("status", "")).casefold() == "running"],
            "Scheduled": [job for job in all_jobs if str(job.get("status", "")).casefold() in {"queued", "scheduled"}],
            "Idle": [job for job in all_jobs if str(job.get("status", "")).casefold() in {"idle", "paused"}],
            "Failed": [job for job in all_jobs if str(job.get("status", "")).casefold() == "failed"],
        }

    def _refresh_tab_buttons(self):
        for label in self.TAB_ORDER:
            button = self.filter_buttons.get(label)
            if button is not None:
                button.setText(f"{label}  {len(self.jobs_by_tab.get(label, []))}")
        total = len(self.jobs_by_tab.get("All Jobs", []))
        self.jobs_count_label.setText(f"{total} Job" if total == 1 else f"{total} Jobs")

    def _clear_jobs_list(self):
        while self.jobs_list_layout.count():
            item = self.jobs_list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _render_jobs_for_current_tab(self):
        self._clear_jobs_list()
        visible = self.jobs_by_tab.get(self.current_tab, [])
        if not visible:
            placeholder = QLabel("No scraper jobs configured for this filter yet.")
            placeholder.setObjectName("job-helper-text")
            self.jobs_list_layout.addWidget(placeholder)
        else:
            for job in visible:
                self.jobs_list_layout.addWidget(self._build_job_card(job))
        self.jobs_list_layout.addStretch()

    def _toggle_run_state(self, job_id):
        if self.job_runner is None:
            self._show_action_message("Run", "The scraper job runner is not available right now.")
            return
        if not self.job_runner.toggle_job(job_id):
            self._show_action_message("Run", self.job_runner.last_error or "Could not toggle this job.")

    def run_all_jobs(self):
        if not self.all_job_records:
            self._show_action_message("Run All", "No scraper jobs available to run.")
            return
        if self.job_runner is None:
            self._show_action_message("Run All", "The scraper job runner is not available right now.")
            return
        started = self.job_runner.start_all_jobs()
        if started == 0:
            self._show_action_message("Run All", self.job_runner.last_error or "No jobs could be started.")
            return
        self._show_action_message("Run All", f"Started {started} scraping job(s).")

    def _apply_job_update(self, updated_job):
        job_id = updated_job.get("id")
        for index, job in enumerate(self.all_job_records):
            if job.get("id") == job_id:
                merged = self._normalize_job_record({**job, **updated_job}, job_id)
                self.all_job_records[index] = merged
                break
        self._refresh_jobs_ui()

    def _refresh_jobs_ui(self):
        self._build_tab_datasets()
        self._refresh_tab_buttons()
        self._render_jobs_for_current_tab()

    def _sync_job_runner(self):
        if self.job_runner is not None:
            self.job_runner.register_jobs(self.all_job_records)

    def _primary_action_label(self, job):
        return "Pause" if str(job.get("status", "")).casefold() == "running" else "Run"

    def _primary_action_variant(self, job):
        return "running" if str(job.get("status", "")).casefold() == "running" else "neutral"

    def _status_color(self, status):
        normalized = str(status or "").casefold()
        if normalized == "running":
            return "running"
        if normalized == "failed":
            return "failed"
        if normalized in {"queued", "scheduled"}:
            return "queued"
        return "paused"

    def _progress_color(self, status):
        normalized = str(status or "").casefold()
        if normalized == "failed":
            return "#c74646"
        if normalized == "running":
            return "#2f72bb"
        return "#99611a"

    def _show_action_message(self, title, description):
        QMessageBox.information(self, title, description)

    def _apply_styles(self):
        self.setStyleSheet(
            """
            QWidget#scraper-view { background: #ffffff; }
            QScrollArea#scraper-scroll { background: #ffffff; border: none; }
            QWidget#scraper-scroll-content, QFrame#dashboard-card { background: #ffffff; border: none; }
            QLabel#jobs-page-title {
                font-size: 13px;
                font-weight: 700;
                color: #67737b;
            }
            QLabel#jobs-count-label {
                font-size: 12px;
                font-weight: 700;
                color: #2e7d32;
                background: #edf7ee;
                border: 1px solid #d9e8e1;
                border-radius: 999px;
                padding: 5px 12px;
            }
            QPushButton#jobs-new-btn, QPushButton#jobs-run-all-btn {
                min-height: 38px;
                padding: 0 18px;
                background: #ffffff;
                color: #5e6b73;
                border: 1px solid #d9e8e1;
                border-radius: 10px;
                font-size: 14px;
                font-weight: 600;
            }
            QPushButton#jobs-new-btn:hover, QPushButton#jobs-run-all-btn:hover {
                background: #dff0e2;
                border-color: #b9d5c3;
                color: #2e7d32;
            }
            QFrame#jobs-tabs-shell {
                background: #e7f3e8;
                border: 1px solid #d9e8e1;
                border-radius: 12px;
            }
            QPushButton#jobs-filter-tab {
                background: transparent;
                border: none;
                border-right: 1px solid #d9e8e1;
                font-size: 13px;
                font-weight: 600;
                padding: 12px 16px;
            }
            QPushButton#jobs-filter-tab[isLast="true"] { border-right: none; }
            QPushButton#jobs-filter-tab:checked { background: #dff0e2; }
            QFrame#job-card {
                background: #f1f8f1;
                border: 1px solid #d9e8e1;
                border-radius: 12px;
            }
            QLabel#job-meta-label {
                font-size: 11px;
                font-weight: 800;
                color: #29323a;
            }
            QLabel#job-name {
                font-size: 14px;
                font-weight: 700;
                color: #111111;
            }
            QLabel#job-link, QLabel#job-helper-text, QLabel#job-live-line {
                font-size: 12px;
                color: #304038;
            }
            QLabel#job-meta-chip, QLabel#job-chip {
                padding: 4px 10px;
                border-radius: 999px;
                font-size: 11px;
                font-weight: 700;
            }
            QLabel#job-meta-chip[chipRole="schedule"] { background: #dceef8; color: #22577a; }
            QLabel#job-meta-chip[chipRole="technique"] { background: #e6ddfa; color: #5a47a2; }
            QLabel#job-chip[chipRole="complete"] { background: #edf7ee; color: #2e7d32; }
            QLabel#job-chip[chipRole="partial"] { background: #fff6df; color: #96611b; }
            QLabel#job-chip[chipRole="incomplete"] { background: #fff0f0; color: #c74646; }
            QLabel#job-chip[chipRole="detail"] { background: #eef1f2; color: #46545c; }
            QLabel#job-chip[chipRole="profile"] { background: #e7eefc; color: #335fa8; }
            QLabel#job-progress-label, QLabel#job-stat-prefix { font-size: 12px; color: #30353a; }
            QLabel#job-stat-value { font-size: 12px; font-weight: 800; color: #111111; }
            QFrame#job-progress-track {
                background: #dfdfdf;
                border-radius: 3px;
                min-height: 6px;
                max-height: 6px;
            }
            QLabel#job-progress-value {
                font-size: 12px;
                font-weight: 700;
                min-width: 36px;
            }
            QFrame#job-live-panel {
                background: #ffffff;
                border: 1px solid #dfe8e1;
                border-radius: 10px;
            }
            QLabel#job-stream-title {
                font-size: 12px;
                font-weight: 800;
                color: #22342b;
            }
            QLabel#job-error-summary {
                background: #fff7e3;
                border: 1px solid #ecd18a;
                border-radius: 10px;
                padding: 10px 12px;
                color: #7d5f18;
                font-size: 12px;
                font-weight: 600;
            }
            QTextEdit#job-log-box {
                background: #ffffff;
                border: 1px solid #dfe8e1;
                border-radius: 10px;
                font-size: 12px;
                color: #2b3a31;
            }
            QFrame#job-divider { background: #d9e8e1; }
            QLabel#job-status-chip {
                padding: 4px 12px;
                border-radius: 999px;
                font-size: 12px;
                font-weight: 700;
            }
            QLabel#job-status-chip[statusType="running"] { background: #eef6dd; color: #4f7f11; }
            QLabel#job-status-chip[statusType="queued"] { background: #f9edd8; color: #96611b; }
            QLabel#job-status-chip[statusType="paused"] { background: #eef1f2; color: #5d6870; }
            QLabel#job-status-chip[statusType="failed"] { background: #fff0f0; color: #c74646; }
            QPushButton#job-action-btn {
                min-height: 36px;
                padding: 0 18px;
                border-radius: 10px;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton#job-action-btn[variant="neutral"] {
                background: #f8fcf8;
                color: #111111;
                border: 1px solid #c9d7cf;
            }
            QPushButton#job-action-btn[variant="running"] {
                background: #fff1cf;
                color: #7b5b14;
                border: 1px solid #e3cc86;
            }
            QPushButton#job-action-btn[variant="danger"] {
                background: #fff5f5;
                color: #c74646;
                border: 1px solid #f2b7b7;
            }
            """
        )
