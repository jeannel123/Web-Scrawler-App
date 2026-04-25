import os
import json
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QBoxLayout,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


def _get_country_options():
    import pycountry

    return sorted(country.name for country in pycountry.countries)


def _get_industry_options():
    from pyisic import ISIC4

    return sorted(
        {item["description"] for item in ISIC4.values() if item.get("description")}
    )


def _get_country_name_lookup():
    import pycountry

    return {country.name.casefold(): country.name for country in pycountry.countries}


class DataView(QWidget):
    COUNTRY_PLACEHOLDER = "All Countries"
    INDUSTRY_PLACEHOLDER = "All Industries"
    SOURCE_PLACEHOLDER = "All Sources"
    _country_options = None
    _industry_options = None
    _country_name_lookup = None
    _industry_name_lookup = None

    @classmethod
    def COUNTRY_OPTIONS(cls):
        if cls._country_options is None:
            cls._country_options = _get_country_options()
        return cls._country_options

    @classmethod
    def INDUSTRY_OPTIONS(cls):
        if cls._industry_options is None:
            cls._industry_options = _get_industry_options()
        return cls._industry_options

    @classmethod
    def COUNTRY_NAME_LOOKUP(cls):
        if cls._country_name_lookup is None:
            cls._country_name_lookup = _get_country_name_lookup()
        return cls._country_name_lookup

    @classmethod
    def INDUSTRY_NAME_LOOKUP(cls):
        if cls._industry_name_lookup is None:
            cls._industry_name_lookup = {
                industry.casefold(): industry for industry in cls.INDUSTRY_OPTIONS()
            }
        return cls._industry_name_lookup

    TABLE_COLUMNS = [
        "LinkedIn URL",
        "Company Name",
        "Contact Person",
        "Job Title",
        "Description",
        "Email",
        "Phone Number",
        "Industry",
        "Location",
        "Website URL",
        "Source",
    ]

    def __init__(self):
        super().__init__()
        self.records = []
        self.filtered_records = []
        self.init_ui()
        self.populate_filters()
        self.apply_filters()

    def init_ui(self):
        self.setObjectName("data-view")
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.dashboard_scroll = QScrollArea()
        self.dashboard_scroll.setObjectName("dashboard-scroll")
        self.dashboard_scroll.setWidgetResizable(True)
        self.dashboard_scroll.setFrameShape(QFrame.NoFrame)
        self.dashboard_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.dashboard_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        outer_shell = QWidget()
        outer_shell.setObjectName("dashboard-scroll-content")
        outer_shell.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        outer_layout = QHBoxLayout(outer_shell)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        self.dashboard_card = QFrame()
        self.dashboard_card.setObjectName("dashboard-card")
        self.dashboard_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.dashboard_card.setMinimumHeight(600)

        card_layout = QVBoxLayout(self.dashboard_card)
        card_layout.setContentsMargins(12, 12, 12, 12)
        card_layout.setSpacing(10)

        self.header_widget = QWidget()
        self.header_layout = QBoxLayout(QBoxLayout.LeftToRight, self.header_widget)
        self.header_layout.setContentsMargins(0, 0, 0, 0)
        self.header_layout.setSpacing(18)

        title_block = QWidget()
        title_layout = QVBoxLayout(title_block)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(4)

        self.title_label = QLabel("EXTRACTED DATA")
        self.title_label.setObjectName("dashboard-title")
        self._apply_safe_font(self.title_label, 12)
        title_layout.addWidget(self.title_label)

        self.summary_label = QLabel()
        self.summary_label.setObjectName("summary-label")
        self._apply_safe_font(self.summary_label, 10)
        title_layout.addWidget(self.summary_label)

        self.header_layout.addWidget(title_block, 1)

        self.header_actions = QWidget()
        header_actions_layout = QHBoxLayout(self.header_actions)
        header_actions_layout.setContentsMargins(0, 0, 0, 0)
        header_actions_layout.setSpacing(10)



        self.export_btn = QPushButton("Export Data")
        self.export_btn.setObjectName("header-btn-outline")
        self.export_btn.setMinimumHeight(40)
        self._apply_safe_font(self.export_btn, 10)
        self.export_btn.clicked.connect(self._on_export_clicked)

        header_actions_layout.addWidget(self.export_btn)
        self.header_layout.addWidget(
            self.header_actions, 0, Qt.AlignRight | Qt.AlignVCenter
        )
        card_layout.addWidget(self.header_widget)

        # Modern Control Bar
        self.filter_bar = QWidget()
        self.filter_bar.setObjectName("filter-bar-modern")
        self.filter_layout = QBoxLayout(QBoxLayout.LeftToRight, self.filter_bar)
        self.filter_layout.setContentsMargins(16, 14, 16, 14)
        self.filter_layout.setSpacing(12)

        # Search Input
        self.search_input = QLineEdit()
        self.search_input.setObjectName("search-input")
        self.search_input.setPlaceholderText("🔍 Search by Name, Company, or Email...")
        self.search_input.setMinimumHeight(38)
        self.search_input.setMinimumWidth(280)
        self._apply_safe_font(self.search_input, 10)
        self.search_input.textChanged.connect(self._on_search_text_changed)
        self.filter_layout.addWidget(self.search_input, 1)

        # Filters Group
        self.country_filter = QComboBox()
        self.country_filter.setObjectName("filter-combo-modern")
        self.country_filter.setMinimumHeight(38)
        self.country_filter.setMaximumWidth(150)
        self._apply_safe_font(self.country_filter, 10)
        self.country_filter.currentTextChanged.connect(self.apply_filters)
        self.filter_layout.addWidget(self.country_filter)

        self.industry_filter = QComboBox()
        self.industry_filter.setObjectName("filter-combo-modern")
        self.industry_filter.setMinimumHeight(38)
        self.industry_filter.setMaximumWidth(150)
        self._apply_safe_font(self.industry_filter, 10)
        self.industry_filter.currentTextChanged.connect(self.apply_filters)
        self.filter_layout.addWidget(self.industry_filter)

        self.source_filter = QComboBox()
        self.source_filter.setObjectName("filter-combo-modern")
        self.source_filter.setMinimumHeight(38)
        self.source_filter.setMaximumWidth(150)
        self._apply_safe_font(self.source_filter, 10)
        self.source_filter.currentTextChanged.connect(self.apply_filters)
        self.filter_layout.addWidget(self.source_filter)

        # Action Buttons
        self.delete_btn = QPushButton("Delete Selected")
        self.delete_btn.setObjectName("action-btn-delete")
        self.delete_btn.setMinimumHeight(38)
        self.delete_btn.setMinimumWidth(150)
        self.delete_btn.setMaximumWidth(150)
        self._apply_safe_font(self.delete_btn, 10)
        self.delete_btn.clicked.connect(self._on_delete_selected_clicked)
        self.filter_layout.addWidget(self.delete_btn)

        self.dedup_btn = QPushButton("De-duplicate")
        self.dedup_btn.setObjectName("action-btn-default")
        self.dedup_btn.setMinimumHeight(38)
        self.dedup_btn.setMinimumWidth(150)
        self.dedup_btn.setMaximumWidth(150)
        self._apply_safe_font(self.dedup_btn, 10)
        self.dedup_btn.clicked.connect(self._on_dedup_clicked)
        self.filter_layout.addWidget(self.dedup_btn)

        card_layout.addWidget(self.filter_bar)

        table_shell = QFrame()
        table_shell.setObjectName("table-shell")
        table_shell.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        table_layout = QVBoxLayout(table_shell)
        table_layout.setContentsMargins(0, 0, 0, 0)
        table_layout.setSpacing(0)

        self.table = QTableWidget()
        self.table.setObjectName("data-table")
        self.table.setColumnCount(len(self.TABLE_COLUMNS))
        self.table.setHorizontalHeaderLabels(self.TABLE_COLUMNS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setShowGrid(True)
        self.table.setAlternatingRowColors(False)
        self.table.setWordWrap(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(50)
        self.table.horizontalHeader().setDefaultAlignment(
            Qt.AlignLeft | Qt.AlignVCenter
        )
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._apply_safe_font(self.table, 10)
        self._apply_safe_font(self.table.horizontalHeader(), 10)

        table_layout.addWidget(self.table)

        self.scroll_hint_label = QLabel("↓ Scroll down for more")
        self.scroll_hint_label.setObjectName("scroll-hint-label")
        self.scroll_hint_label.setAlignment(Qt.AlignCenter)
        self._apply_safe_font(self.scroll_hint_label, 9)
        table_layout.addWidget(self.scroll_hint_label)

        card_layout.addWidget(table_shell)

        self.footer_widget = QWidget()
        footer_layout = QHBoxLayout(self.footer_widget)
        footer_layout.setContentsMargins(0, 0, 0, 0)
        footer_layout.setSpacing(12)

        self.result_label = QLabel()
        self.result_label.setObjectName("result-label")
        self._apply_safe_font(self.result_label, 10)
        footer_layout.addWidget(self.result_label)
        footer_layout.addStretch()

        self.page_size_label = QLabel("")
        self.page_size_label.setObjectName("page-size-chip")
        self._apply_safe_font(self.page_size_label, 9)
        footer_layout.addWidget(self.page_size_label)
        card_layout.addWidget(self.footer_widget)

        outer_layout.addWidget(self.dashboard_card)
        self.dashboard_scroll.setWidget(outer_shell)
        root_layout.addWidget(self.dashboard_scroll, 1)

        self._apply_styles()
        self._update_layout_mode()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_layout_mode()

    def _update_layout_mode(self):
        narrow = self.width() < 1120

        self.header_layout.setDirection(
            QBoxLayout.TopToBottom if narrow else QBoxLayout.LeftToRight
        )
        self.filter_layout.setDirection(
            QBoxLayout.TopToBottom if narrow else QBoxLayout.LeftToRight
        )

        self.header_actions.layout().setAlignment(
            Qt.AlignLeft if narrow else Qt.AlignRight
        )

        # Adjust search input width
        if narrow:
            self.dashboard_card.layout().setContentsMargins(20, 20, 20, 20)
            self.dashboard_card.layout().setSpacing(16)
            self.search_input.setMinimumWidth(120)
            self.country_filter.setMaximumWidth(100)
            self.industry_filter.setMaximumWidth(100)
            self.source_filter.setMaximumWidth(100)
            self.delete_btn.setMaximumWidth(120)
            self.dedup_btn.setMaximumWidth(120)
            self.table.horizontalHeader().setSectionResizeMode(
                QHeaderView.ResizeToContents
            )
            self.table.verticalHeader().setDefaultSectionSize(44)
        else:
            self.dashboard_card.layout().setContentsMargins(32, 28, 32, 28)
            self.dashboard_card.layout().setSpacing(20)
            self.search_input.setMinimumWidth(280)
            self.country_filter.setMaximumWidth(150)
            self.industry_filter.setMaximumWidth(150)
            self.source_filter.setMaximumWidth(150)
            self.delete_btn.setMaximumWidth(140)
            self.dedup_btn.setMaximumWidth(140)
            self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            self.table.verticalHeader().setDefaultSectionSize(50)

    def populate_filters(self):
        selected_country = self.country_filter.currentText() or self.COUNTRY_PLACEHOLDER
        selected_industry = (
            self.industry_filter.currentText() or self.INDUSTRY_PLACEHOLDER
        )
        selected_source = (
            self.source_filter.currentText() or self.SOURCE_PLACEHOLDER
        )

        self.country_filter.blockSignals(True)
        self.industry_filter.blockSignals(True)
        self.source_filter.blockSignals(True)

        self.country_filter.clear()
        self.industry_filter.clear()
        self.source_filter.clear()

        self.country_filter.addItem(self.COUNTRY_PLACEHOLDER)
        self.country_filter.addItems(self.COUNTRY_OPTIONS())

        self.industry_filter.addItem(self.INDUSTRY_PLACEHOLDER)
        self.industry_filter.addItems(self.INDUSTRY_OPTIONS())

        sources = sorted(
            {
                str(record.get("source", "")).strip()
                for record in self.records
                if record.get("source")
            }
        )
        self.source_filter.addItem(self.SOURCE_PLACEHOLDER)
        self.source_filter.addItems(sources)

        self._restore_combo_selection(self.country_filter, selected_country)
        self._restore_combo_selection(self.industry_filter, selected_industry)
        self._restore_combo_selection(self.source_filter, selected_source)

        self.country_filter.blockSignals(False)
        self.industry_filter.blockSignals(False)
        self.source_filter.blockSignals(False)

    def apply_filters(self):
        search_text = (
            self.search_input.text().strip().lower()
            if hasattr(self, "search_input")
            else ""
        )
        selected_country = self.country_filter.currentText() or self.COUNTRY_PLACEHOLDER
        selected_industry = (
            self.industry_filter.currentText() or self.INDUSTRY_PLACEHOLDER
        )
        selected_source = (
            self.source_filter.currentText() or self.SOURCE_PLACEHOLDER
        )

        self.filtered_records = []
        for record in self.records:
            if selected_country != self.COUNTRY_PLACEHOLDER:
                record_country = self._normalize_country(
                    record.get("scope_country") or record.get("location", "")
                )
                if record_country != selected_country:
                    continue

            if selected_industry != self.INDUSTRY_PLACEHOLDER:
                record_industry = self._normalize_industry(
                    record.get("scope_industry") or record.get("industry", "")
                )
                if record_industry != selected_industry:
                    continue

            if selected_source != self.SOURCE_PLACEHOLDER:
                record_source = str(record.get("source", "")).strip()
                if record_source != selected_source:
                    continue

            if search_text:
                searchable_fields = [
                    record.get("company_name", ""),
                    record.get("contact_person", ""),
                    record.get("email", ""),
                    record.get("job_title", ""),
                    record.get("industry", ""),
                ]
                if not any(
                    search_text in field.lower() for field in searchable_fields if field
                ):
                    continue

            self.filtered_records.append(record)

        self._populate_table()
        self._update_summary()

    def _update_summary(self):
        if not self.records:
            self.summary_label.setText("No extracted records available yet.")
            self.result_label.setText("")
        else:
            self.summary_label.setText(f"{len(self.filtered_records)} records visible")
            self.result_label.setText(
                f"Showing {len(self.filtered_records)} of {len(self.records)} records"
            )

    def _populate_table(self):
        self.table.clearSpans()
        self.table.setRowCount(0)
        if not self.filtered_records:
            self.scroll_hint_label.setVisible(False)
            return

        self.scroll_hint_label.setVisible(True)
        self.table.setRowCount(len(self.filtered_records))
        for row, record in enumerate(self.filtered_records):
            values = [
                record["linkedin_url"],
                record["company_name"],
                record["contact_person"],
                record["job_title"],
                record.get("description", "-"),
                record["email"],
                record.get("phone_number", record.get("phone", "-")),
                record["industry"],
                record["location"],
                record["website_url"],
                record["source"],
            ]

            for column, value in enumerate(values):
                display_value = value.strip() if isinstance(value, str) else value
                if not display_value:
                    display_value = "-"
                item = QTableWidgetItem(display_value)
                item.setToolTip(display_value)
                self.table.setItem(row, column, item)

    def _on_export_clicked(self):
        if not self.filtered_records:
            QMessageBox.warning(self, "Export", "No records to export.")
            return
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Data",
            "extracted_data.csv",
            "CSV Files (*.csv);;JSON Files (*.json)",
        )
        if file_path:
            self._export_data(file_path)

    def _on_delete_selected_clicked(self):
        selected_row = self.table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "Delete", "Please select a record to delete.")
            return
        reply = QMessageBox.question(
            self,
            "Delete",
            "Are you sure you want to delete the selected record?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            if selected_row < len(self.filtered_records):
                deleted_record = self.filtered_records[selected_row]
                if deleted_record in self.records:
                    self.records.remove(deleted_record)
                self.apply_filters()

    def _on_dedup_clicked(self):
        if not self.records:
            QMessageBox.warning(self, "De-duplicate", "No records to de-duplicate.")
            return
        original_count = len(self.records)
        seen_emails = set()
        unique_records = []
        for record in self.records:
            email = record.get("email", "").strip().lower()
            if email and email not in seen_emails:
                seen_emails.add(email)
                unique_records.append(record)
            elif not email:
                unique_records.append(record)
        self.records = unique_records
        duplicates_removed = original_count - len(self.records)
        self.apply_filters()
        QMessageBox.information(
            self, "De-duplicate", f"Removed {duplicates_removed} duplicate records."
        )

    def _on_search_text_changed(self, text):
        self.apply_filters()

    def _export_data(self, file_path):
        try:
            if file_path.endswith(".json"):
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(self.filtered_records, f, indent=2, ensure_ascii=False)
            else:
                import csv

                with open(file_path, "w", newline="", encoding="utf-8") as f:
                    if self.filtered_records:
                        writer = csv.DictWriter(
                            f, fieldnames=self.filtered_records[0].keys()
                        )
                        writer.writeheader()
                        writer.writerows(self.filtered_records)
            QMessageBox.information(
                self,
                "Export",
                f"Exported {len(self.filtered_records)} records to {os.path.basename(file_path)}",
            )
        except Exception as e:
            QMessageBox.critical(self, "Export Error", f"Failed to export: {str(e)}")

    def load_records(self, records):
        self.records = list(records)
        self.populate_filters()
        self.apply_filters()

    def append_records(self, records):
        if not records:
            return
        self.records.extend(records)
        self.populate_filters()
        self.apply_filters()

    def _apply_safe_font(self, widget, point_size: int) -> None:
        safe_point_size = max(1, int(point_size or 10))
        font = widget.font()
        if font.pointSize() <= 0:
            font.setPointSize(safe_point_size)
            widget.setFont(font)

    def _extract_country(self, location):
        return location.split(",")[-1].strip() if "," in location else location

    def _normalize_country(self, location):
        country = self._extract_country(location)
        if not country:
            return ""

        normalized = self.COUNTRY_NAME_LOOKUP().get(country.casefold())
        if normalized:
            return normalized

        try:
            import pycountry

            match = pycountry.countries.search_fuzzy(country)[0]
            return match.name
        except (LookupError, ImportError):
            return country

    def _normalize_industry(self, industry):
        if not industry:
            return ""
        return self.INDUSTRY_NAME_LOOKUP().get(
            industry.strip().casefold(), industry.strip()
        )

    def _restore_combo_selection(self, combo, value):
        index = combo.findText(value)
        combo.setCurrentIndex(index if index >= 0 else 0)

    def _apply_styles(self):
        self.setStyleSheet(
            """
            QWidget#data-view {
                background-color: #f0f8f3;
            }
            QScrollArea#dashboard-scroll {
                background: transparent;
                border: none;
            }
            QWidget#dashboard-scroll-content {
                background: transparent;
            }
            QFrame#dashboard-card {
                background: #ffffff;
                border: none;
                border-radius: 0px;
            }
            QLabel#dashboard-title {
                font-size: 28px;
                font-weight: 900;
                letter-spacing: 0.5px;
                color: #1a1a1a;
            }
            QLabel#summary-label {
                color: #3e5d41;
                font-size: 12px;
                font-weight: 600;
                background-color: #e6f4ea;
                border: 1px solid #d1e6d4;
                padding: 6px 12px;
                border-radius: 999px;
                min-width: 120px;
                text-align: center;
            }
            QLabel#loading-banner {
                color: #1565c0;
                font-size: 12px;
                font-weight: 600;
                background-color: #e3f2fd;
                border: 1px solid #bbdefb;
                padding: 8px 12px;
                border-radius: 10px;
            }
            
            /* Modern Filter Bar */
            QWidget#filter-bar-modern {
                background-color: #f5f9f7;
                border: 1px solid #d9e8e1;
                border-radius: 12px;
                margin: 0px;
            }
            
            /* Search Input */
            QLineEdit#search-input {
                background: #ffffff;
                border: 1.5px solid #d9e8e1;
                border-radius: 10px;
                color: #333333;
                font-size: 13px;
                padding: 0 12px;
                font-weight: 500;
            }
            QLineEdit#search-input:focus {
                border: 1.5px solid #4CAF50;
                background: #ffffff;
            }
            QLineEdit#search-input::placeholder {
                color: #aaa;
            }
            
            /* Modern Filter Combos */
            QComboBox#filter-combo-modern {
                background: #ffffff;
                border: 1.5px solid #d9e8e1;
                border-radius: 10px;
                color: #555555;
                font-size: 13px;
                padding: 0 10px;
                font-weight: 500;
                min-width: 140px;
            }
            QComboBox#filter-combo-modern:focus {
                border: 1.5px solid #4CAF50;
                background: #ffffff;
            }
            QComboBox#filter-combo-modern::drop-down {
                width: 24px;
                subcontrol-origin: padding;
                subcontrol-position: top right;
                border: none;
            }
            QComboBox#filter-combo-modern::down-arrow {
                image: none;
                color: #999;
            }
            
            /* Action Buttons */
            QPushButton#action-btn-delete {
                background: #ffebee;
                border: 1.5px solid #ffcdd2;
                color: #d32f2f;
                padding: 0 16px;
                border-radius: 10px;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton#action-btn-delete:hover {
                background: #ffcdd2;
                border: 1.5px solid #d32f2f;
            }
            
            QPushButton#action-btn-default {
                background: #e3f2fd;
                border: 1.5px solid #bbdefb;
                color: #1565c0;
                padding: 0 16px;
                border-radius: 10px;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton#action-btn-default:hover {
                background: #bbdefb;
                border: 1.5px solid #1565c0;
            }
            
            /* Table Shell */
            QFrame#table-shell {
                background: #f5f9f7;
                border: 1px solid #d9e8e1;
                border-radius: 0px;
                padding: 0px;
            }
            
            /* Header Button Styles */
            QPushButton#header-btn-outline {
                min-height: 40px;
                padding: 0 20px;
                border-radius: 10px;
                font-size: 14px;
                font-weight: 700;
            }
            QPushButton#header-btn-outline {
                background-color: #e8f5e8;
                border: 1px solid #81c784;
                color: #2e7d32;
            }
            QPushButton#header-btn-outline:hover {
                background-color: #c8e6c9;
            }
            
            /* Table Styling */
            QTableWidget#data-table {
                background: #f5f9f7;
                border: none;
                color: #333333;
                gridline-color: #d9e8e1;
                outline: none;
            }
            QTableWidget#data-table::item {
                padding: 10px 12px;
                border: none;
                border-bottom: 1px solid #e3ece7;
                background: #ffffff;
                font-size: 12px;
                color: #444444;
            }
            QTableWidget#data-table::item[selected="true"] {
                background: #e8f5e8;
                color: #1a1a1a;
            }
            QTableWidget#data-table::item:hover {
                background: #f0f8f3;
            }
            QHeaderView::section {
                background: #e8f5e8;
                color: #2e7d32;
                border: none;
                border-bottom: 2px solid #81c784;
                padding: 10px 12px;
                min-height: 38px;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 0.3px;
            }
            
            /* Scrollbars */
            QScrollBar:vertical {
                background: #e8f5e8;
                width: 12px;
                margin: 0 0 12px 0;
                border-left: 1px solid #d9e8e1;
            }
            QScrollBar::handle:vertical {
                background: #a5d6a7;
                border-radius: 5px;
                min-height: 30px;
                margin: 2px;
            }
            QScrollBar::handle:vertical:hover {
                background: #81c784;
            }
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                background: transparent;
                border: none;
                height: 0px;
            }
            QScrollBar::add-page:vertical,
            QScrollBar::sub-page:vertical {
                background: #e8f5e8;
            }
            
            QScrollBar:horizontal {
                background: #e8f5e8;
                height: 12px;
                margin: 0 12px 0 0;
                border-top: 1px solid #d9e8e1;
            }
            QScrollBar::handle:horizontal {
                background: #a5d6a7;
                border-radius: 5px;
                min-width: 30px;
                margin: 2px;
            }
            QScrollBar::handle:horizontal:hover {
                background: #81c784;
            }
            QScrollBar::add-line:horizontal,
            QScrollBar::sub-line:horizontal {
                background: transparent;
                border: none;
                width: 0px;
            }
            QScrollBar::add-page:horizontal,
            QScrollBar::sub-page:horizontal {
                background: #e8f5e8;
            }

            QTableCornerButton::section {
                background: #e8f5e8;
                border-top: 1px solid #d9e8e1;
                border-left: 1px solid #d9e8e1;
                border-bottom-right-radius: 8px;
            }
            
            /* Results Label */
            QLabel#result-label {
                color: #555555;
                font-size: 12px;
                font-weight: 600;
            }
            
            QLabel#page-size-chip {
                background-color: #e8f5e8;
                color: #2e7d32;
                border: 1px solid #c8e6c9;
                border-radius: 999px;
                padding: 8px 14px;
                font-size: 11px;
                font-weight: 700;
            }

            QLabel#scroll-hint-label {
                color: #6b7f72;
                font-size: 11px;
                font-weight: 700;
                padding: 8px 14px 4px 0;
                background: transparent;
                qproperty-alignment: AlignCenter;
            }
            """
        )

