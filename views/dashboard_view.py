from PySide6.QtCore import Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QLinearGradient,
)
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QFrame,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QScrollArea,
    QBoxLayout,
    QSizePolicy,
    QGraphicsDropShadowEffect,
)


class DashboardView(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()

    def init_ui(self):
        self.setObjectName("dashboard-view")
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.dashboard_scroll = QScrollArea()
        self.dashboard_scroll.setObjectName("dashboard-scroll")
        self.dashboard_scroll.setWidgetResizable(True)
        self.dashboard_scroll.setFrameShape(QFrame.NoFrame)
        self.dashboard_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.dashboard_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        scroll_content = QWidget()
        scroll_content.setObjectName("dashboard-scroll-content")
        scroll_content.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        content_layout = QVBoxLayout(scroll_content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        self.dashboard_card = QFrame()
        self.dashboard_card.setObjectName("dashboard-card")
        self.dashboard_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.dashboard_card.setMinimumHeight(600)
        card_shadow = QGraphicsDropShadowEffect(self)
        card_shadow.setBlurRadius(15)
        card_shadow.setOffset(0, 3)
        card_shadow.setColor(QColor(0, 0, 0, 20))
        self.dashboard_card.setGraphicsEffect(card_shadow)

        card_layout = QVBoxLayout(self.dashboard_card)
        card_layout.setContentsMargins(12, 12, 12, 12)
        card_layout.setSpacing(10)

        metrics_section = self.create_metrics_section()
        card_layout.addWidget(metrics_section)

        jobs_section = self.create_jobs_section()
        card_layout.addWidget(jobs_section)

        preview_section = self.create_preview_section()
        self.preview_section = preview_section
        card_layout.addWidget(preview_section)

        self.metrics_section = metrics_section
        self.jobs_section = jobs_section

        content_layout.addWidget(self.dashboard_card)
        self.dashboard_scroll.setWidget(scroll_content)
        main_layout.addWidget(self.dashboard_scroll)

        self._populate_preview_table()
        self._update_responsive_layout()
        self.apply_styles()

    def _populate_preview_table(self):
        table = self.findChild(QTableWidget, "preview-table")
        if table:
            table.setRowCount(5)
            linkedin_data = [
                "No data yet",
                "No data yet",
                "No data yet",
                "No data yet",
                "No data yet",
            ]
            for row in range(5):
                for col in range(table.columnCount()):
                    if col == 0:
                        item = QTableWidgetItem(linkedin_data[row])
                    elif col >= 1 and col <= 4:
                        item = QTableWidgetItem("-")
                    else:
                        item = QTableWidgetItem("-")
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    table.setItem(row, col, item)

    def create_metrics_section(self):
        section = QFrame()
        section.setObjectName("metrics-section")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)

        title = QLabel("Overview")
        title.setObjectName("section-header-title")
        header.addWidget(title)
        header.addStretch()

        layout.addLayout(header)

        cards_container = QFrame()
        cards_container.setObjectName("metrics-cards-container")
        cards_layout = QBoxLayout(QBoxLayout.LeftToRight, cards_container)
        cards_layout.setContentsMargins(0, 12, 0, 0)
        cards_layout.setSpacing(16)

        self.metric_cards = []
        cards_data = [
            ("Total Records", "0", "No data yet", "#2e7d32", "#f5f9f7"),
            ("Active Jobs", "0", "No active jobs", "#2e7d32", "#f5f9f7"),
            ("Success Rate", "0%", "No data", "#2e7d32", "#f5f9f7"),
            ("Failed Jobs", "0", "No data", "#c62828", "#faf3f3"),
        ]

        for label, value, subtitle, color, bg_color in cards_data:
            card = self.create_metric_card(label, value, subtitle, color, bg_color)
            self.metric_cards.append(card)
            cards_layout.addWidget(card)

        layout.addWidget(cards_container)
        return section

    def create_metric_card(self, label, value, subtitle, accent_color, bg_color):
        card = QFrame()
        card.setObjectName("metric-card")
        card.setStyleSheet(f"""
            QFrame#metric-card {{
                background-color: {bg_color};
                border: 1px solid {accent_color}40;
                border-radius: 14px;
            }}
        """)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(6)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)

        label_widget = QLabel(label)
        label_widget.setObjectName("metric-label")
        top_row.addWidget(label_widget)
        top_row.addStretch()

        icon = QFrame()
        icon.setFixedSize(10, 10)
        icon.setStyleSheet(f"background-color: {accent_color}; border-radius: 5px;")

        top_row.addWidget(icon)

        layout.addLayout(top_row)

        value_label = QLabel(value)
        value_label.setObjectName("metric-value")
        value_label.setStyleSheet(f"color: {accent_color};")
        layout.addWidget(value_label)

        subtitle_label = QLabel(subtitle)
        subtitle_label.setObjectName("metric-subtitle")
        layout.addWidget(subtitle_label)

        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        card.setMinimumHeight(90)
        return card

    def create_jobs_section(self):
        section = QFrame()
        section.setObjectName("jobs-section")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("section-header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(12)

        title = QLabel("Active Scraper Jobs")
        title.setObjectName("section-header-title")
        header_layout.addWidget(title)

        header_layout.addStretch()

        view_all_btn = QPushButton("View All")
        view_all_btn.setObjectName("btn-view-all")
        header_layout.addWidget(view_all_btn)

        layout.addWidget(header)

        jobs_container = QFrame()
        jobs_container.setObjectName("jobs-container")
        jobs_layout = QBoxLayout(QBoxLayout.LeftToRight, jobs_container)
        jobs_layout.setContentsMargins(0, 16, 0, 0)
        jobs_layout.setSpacing(16)

        self.job_cards = []
        jobs_data = [
            (
                "No active jobs",
                "Waiting",
                "0/0 records",
                "0%",
                "#4CAF50",
                "#f5f9f7",
            ),
            (
                "No active jobs",
                "Waiting",
                "0/0 records",
                "0%",
                "#4CAF50",
                "#f5f9f7",
            ),
            (
                "No active jobs",
                "Waiting",
                "0/0 records",
                "0%",
                "#4CAF50",
                "#f5f9f7",
            ),
            (
                "No active jobs",
                "Waiting",
                "0/0 records",
                "0%",
                "#4CAF50",
                "#f5f9f7",
            ),
        ]

        for name, status, records, progress, accent, bg in jobs_data:
            card = self.create_job_card(name, status, records, progress, accent, bg)
            self.job_cards.append(card)
            jobs_layout.addWidget(card)

        layout.addWidget(jobs_container)
        return section

    def create_job_card(self, name, status, records, progress, accent_color, bg_color):
        card = QFrame()
        card.setObjectName("job-card")
        card.setStyleSheet(f"""
            QFrame#job-card {{
                background-color: {bg_color};
                border: 1px solid {accent_color}40;
                border-radius: 14px;
            }}
            QFrame#job-card:hover {{
                border-color: {accent_color};
            }}
        """)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)

        info_col = QVBoxLayout()
        info_col.setSpacing(4)

        name_label = QLabel(name)
        name_label.setObjectName("job-name")
        name_label.setWordWrap(True)
        info_col.addWidget(name_label)

        status_label = QLabel(status)
        status_label.setObjectName("job-status")
        status_label.setStyleSheet(f"color: {accent_color};")
        info_col.addWidget(status_label)

        top_row.addLayout(info_col)
        top_row.addStretch()

        actions_btn = QPushButton("•••")
        actions_btn.setObjectName("btn-actions")
        actions_btn.setFixedWidth(32)
        top_row.addWidget(actions_btn)

        layout.addLayout(top_row)

        divider = QFrame()
        divider.setObjectName("card-divider")
        divider.setFixedHeight(1)
        divider.setStyleSheet("background-color: #d9e8e1;")
        layout.addWidget(divider)

        records_label = QLabel(records)
        records_label.setObjectName("job-records")
        layout.addWidget(records_label)

        hide_progress = progress == "0%" or progress == "0"

        progress_container = QFrame()
        progress_container.setObjectName("progress-container")
        progress_layout = QVBoxLayout(progress_container)
        progress_layout.setContentsMargins(0, 10, 0, 0)
        progress_layout.setSpacing(8)

        if not hide_progress:
            progress_bar_bg = QFrame()
            progress_bar_bg.setObjectName("progress-bar-bg")
            progress_bar_bg.setFixedHeight(10)
            progress_bar_bg.setStyleSheet(
                "background-color: #d9e8e1; border-radius: 5px;"
            )

            progress_fill = QFrame(progress_bar_bg)
            progress_fill.setObjectName("progress-fill")
            progress_fill.setFixedHeight(10)
            progress_fill.setStyleSheet(f"""
                background-color: {accent_color};
                border-radius: 5px;
            """)

            progress_layout.addWidget(progress_bar_bg)

            progress_text = QLabel(f"Progress: {progress}")
            progress_text.setObjectName("job-progress")
            layout.addWidget(progress_text)
        else:
            progress_container.setFixedHeight(0)
            progress_container.setVisible(False)

        layout.addWidget(progress_container)

        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        card.setMinimumHeight(120)
        return card

    def create_preview_section(self):
        section = QFrame()
        section.setObjectName("preview-section")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("section-header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(12)

        title = QLabel("Recent Extractions")
        title.setObjectName("section-header-title")
        header_layout.addWidget(title)

        header_layout.addStretch()

        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(10)

        full_table_btn = QPushButton("Full Table")
        full_table_btn.setObjectName("btn-secondary")
        actions_layout.addWidget(full_table_btn)

        header_layout.addLayout(actions_layout)

        layout.addWidget(header)

        table_container = QFrame()
        table_container.setObjectName("table-container")
        table_layout = QVBoxLayout(table_container)
        table_layout.setContentsMargins(0, 12, 0, 0)
        table_layout.setSpacing(0)

        preview_table = QTableWidget()
        preview_table.setObjectName("preview-table")
        preview_table.setColumnCount(11)
        preview_table.setHorizontalHeaderLabels(
            [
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
        )
        preview_table.setRowCount(0)
        preview_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        preview_table.setSelectionMode(QAbstractItemView.SingleSelection)
        preview_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        preview_table.setFocusPolicy(Qt.NoFocus)
        preview_table.setShowGrid(True)
        preview_table.setAlternatingRowColors(False)
        preview_table.setWordWrap(False)
        preview_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        preview_table.horizontalHeader().setDefaultAlignment(
            Qt.AlignLeft | Qt.AlignVCenter
        )
        preview_table.verticalHeader().setVisible(False)
        preview_table.verticalHeader().setDefaultSectionSize(50)
        preview_table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        preview_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        table_layout.addWidget(preview_table)
        layout.addWidget(table_container)
        return section

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_responsive_layout()

    def _update_responsive_layout(self):
        width = self.width()

        metrics_container = self.metrics_section.findChild(
            QFrame, "metrics-cards-container"
        )
        if metrics_container:
            layout = metrics_container.layout()
            if width < 800:
                layout.setDirection(QBoxLayout.TopToBottom)
                layout.setSpacing(12)
            else:
                layout.setDirection(QBoxLayout.LeftToRight)
                layout.setSpacing(16)

        jobs_container = self.jobs_section.findChild(QFrame, "jobs-container")
        if jobs_container:
            layout = jobs_container.layout()
            if width < 900:
                layout.setDirection(QBoxLayout.TopToBottom)
                layout.setSpacing(12)
            else:
                layout.setDirection(QBoxLayout.LeftToRight)
                layout.setSpacing(16)

        scroll_content = self.findChild(QWidget, "dashboard-scroll-content")
        if scroll_content:
            layout = scroll_content.layout()
            if width < 800:
                layout.setSpacing(16)
            else:
                layout.setSpacing(20)

        preview_table = self.findChild(QTableWidget, "preview-table")
        if preview_table:
            header = preview_table.horizontalHeader()
            if width < 900:
                header.setSectionResizeMode(QHeaderView.ResizeToContents)
            else:
                header.setSectionResizeMode(QHeaderView.Stretch)

    def apply_styles(self):
        self.setStyleSheet("""
            QWidget#dashboard-view {
                background-color: #f0f8f3;
            }
            QScrollArea#dashboard-scroll {
                background: #f5f5f5;
                border: none;
            }
            QWidget#dashboard-scroll-content {
                background: transparent;
            }
            QFrame#dashboard-card {
                background-color: #ffffff;
                border: none;
                border-radius: 0px;
            }
            QFrame#metrics-section {
                background: transparent;
                border: none;
                padding: 0;
            }
            QFrame#jobs-section {
                background: transparent;
                border: none;
                padding: 0;
            }
            QFrame#preview-section {
                background: transparent;
                border: none;
                padding: 0;
            }
            QFrame#table-container {
                background: transparent;
                border: none;
                padding: 0;
            }
            QFrame#section-header {
                background: transparent;
                padding: 0;
            }
            QLabel#section-header-title {
                font-size: 13px;
                font-weight: 700;
                color: #1a1a1a;
            }
            QLabel#metric-label {
                font-size: 10px;
                font-weight: 600;
                color: #3e5d41;
                text-transform: uppercase;
                letter-spacing: 0.5px;
            }
            QLabel#metric-value {
                font-size: 20px;
                font-weight: 700;
                color: #1a1a1a;
            }
            QLabel#metric-subtitle {
                font-size: 10px;
                color: #5d725d;
            }
            QLabel#job-name {
                font-size: 12px;
                font-weight: 600;
                color: #1a1a1a;
            }
            QLabel#job-status {
                font-size: 10px;
                font-weight: 600;
            }
            QLabel#job-records {
                font-size: 10px;
                color: #5d725d;
            }
            QLabel#job-progress {
                font-size: 9px;
                color: #5d725d;
            }
            QPushButton#btn-view-all {
                padding: 5px 12px;
                background-color: #4CAF50;
                color: white;
                border: none;
                border-radius: 5px;
                font-size: 10px;
                font-weight: 600;
            }
            QPushButton#btn-view-all:hover {
                background-color: #45a049;
            }
            QPushButton#btn-secondary {
                padding: 5px 12px;
                background-color: #e8f5e8;
                color: #2e7d32;
                border: 1px solid #81c784;
                border-radius: 5px;
                font-size: 10px;
                font-weight: 500;
            }
            QPushButton#btn-secondary:hover {
                background-color: #c8e6c9;
            }
            QPushButton#btn-actions {
                background: transparent;
                border: 1px solid #d9e8e1;
                border-radius: 5px;
                color: #5d725d;
                font-size: 10px;
            }
            QPushButton#btn-actions:hover {
                background-color: #e8f5e8;
                border-color: #4CAF50;
            }
            QFrame#card-divider {
                background-color: #d9e8e1;
            }
            QFrame#progress-bar-bg {
                background-color: #d9e8e1;
                border-radius: 5px;
            }
            QTableWidget#preview-table {
                background: #ffffff;
                border: 1px solid #d9e8e1;
                border-radius: 8px;
                color: #333333;
                gridline-color: #d9e8e1;
                outline: none;
            }
            QTableWidget#preview-table::item {
                padding: 8px 10px;
                border: none;
                border-bottom: 1px solid #e3ece7;
                background: #ffffff;
                font-size: 12px;
                color: #444444;
            }
            QTableWidget#preview-table::item:selected {
                background-color: #e8f5e8;
                color: #1a1a1a;
            }
            QTableWidget#preview-table::item:hover {
                background-color: #f0f8f3;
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
        """)


if __name__ == "__main__":
    import sys
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    window = DashboardView()
    window.show()
    sys.exit(app.exec())
