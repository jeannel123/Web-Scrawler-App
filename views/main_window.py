from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QFrame,
    QScrollArea,
    QGraphicsDropShadowEffect,
    QSizePolicy,
    QBoxLayout,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
import sys

from views.dashboard_view import DashboardView
from views.data_view_ui_only import DataView
from views.scraper_view import ScraperView
from views.schedule_view import ScheduleView
from views.proxy_view import ProxyView
from views.export_view import ExportView
from views.error_log_view import ErrorLogView


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        from controllers.main_controller import MainController

        self.controller = MainController(self)
        self.init_ui()
        self.controller.attach_views()
        self.apply_styles()

    def init_ui(self):
        self.setWindowTitle("DataScrape - Web Scraper v2.0")
        self.setGeometry(100, 100, 1400, 900)
        self.setMinimumSize(800, 600)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        central_layout = QVBoxLayout(central_widget)
        central_layout.setContentsMargins(4, 4, 4, 4)
        central_layout.setSpacing(0)

        self.app_container = QFrame()
        self.app_container.setObjectName("app-container")
        self.app_container.setFrameShape(QFrame.NoFrame)
        self.app_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        main_layout = QHBoxLayout(self.app_container)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.sidebar = self.create_sidebar()
        main_layout.addWidget(self.sidebar, 0)

        self.main_content = QWidget()
        self.main_content.setObjectName("main-content")
        main_layout.addWidget(self.main_content, 1)
        main_layout_inner = QVBoxLayout(self.main_content)
        main_layout_inner.setContentsMargins(0, 0, 0, 0)
        main_layout_inner.setSpacing(0)

        central_layout.addWidget(self.app_container, 1)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 30))
        self.app_container.setGraphicsEffect(shadow)

        self.topbar = self.create_topbar()
        main_layout_inner.addWidget(self.topbar, 0)

        self.content_area = QScrollArea()
        self.content_area.setObjectName("content-area")
        self.content_area.setWidgetResizable(True)
        self.content_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.content_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.content_area.setFrameShape(QFrame.NoFrame)
        main_layout_inner.addWidget(self.content_area, 1)

        self.stacked_widget = QStackedWidget()
        self.stacked_widget.setObjectName("content-stack")
        self.content_area.setWidget(self.stacked_widget)

        self.dashboard_view = DashboardView()
        self.dashboard_view.apply_styles()
        self.data_view = DataView()
        self.scraper_view = ScraperView()
        self.schedule_view = ScheduleView()
        self.proxy_view = ProxyView()
        self.export_view = ExportView()
        self.error_log_view = ErrorLogView()

        self.stacked_widget.addWidget(self.dashboard_view)
        self.stacked_widget.addWidget(self.data_view)
        self.stacked_widget.addWidget(self.scraper_view)
        self.stacked_widget.addWidget(self.schedule_view)
        self.stacked_widget.addWidget(self.proxy_view)
        self.stacked_widget.addWidget(self.export_view)
        self.stacked_widget.addWidget(self.error_log_view)

        self.navigate("dashboard")

    def create_sidebar(self):
        sidebar = QWidget()
        sidebar.setFixedWidth(220)
        sidebar.setObjectName("sidebar")

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        logo = QWidget()
        logo.setObjectName("logo")
        logo_layout = QVBoxLayout(logo)
        logo_layout.setContentsMargins(18, 18, 20, 14)

        logo_title = QLabel("DataScrape")
        logo_title.setObjectName("logo-title")
        logo_sub = QLabel("Web Scraper v2.0")
        logo_sub.setObjectName("logo-sub")

        logo_layout.addWidget(logo_title)
        logo_layout.addWidget(logo_sub)
        layout.addWidget(logo)

        nav = QWidget()
        nav.setObjectName("nav")
        nav_layout = QVBoxLayout(nav)
        nav_layout.setContentsMargins(0, 12, 0, 0)

        nav_sec_main = QLabel("Main")
        nav_sec_main.setObjectName("nav-sec")
        nav_layout.addWidget(nav_sec_main)

        self.nav_buttons = []
        nav_items = [
            ("Dashboard", "dashboard"),
            ("Extracted Data", "data"),
            ("Scraper Jobs", "scraper"),
        ]

        for name, view in nav_items:
            btn = QPushButton(name)
            btn.setObjectName("nav-item")
            btn.setProperty("active", False)
            btn.clicked.connect(lambda checked, v=view: self.controller.navigate(v))
            nav_layout.addWidget(btn)
            self.nav_buttons.append((btn, view))

        nav_sec_config = QLabel("Config")
        nav_sec_config.setObjectName("nav-sec")
        nav_layout.addWidget(nav_sec_config)

        config_items = [
            ("Scheduler", "schedule"),
            ("Proxy & Anti-Block", "proxy"),
            ("Export Data", "export"),
            ("Error Log", "errors"),
        ]

        for name, view in config_items:
            btn = QPushButton(name)
            btn.setObjectName("nav-item")
            btn.setProperty("active", False)
            btn.clicked.connect(lambda checked, v=view: self.controller.navigate(v))
            nav_layout.addWidget(btn)
            self.nav_buttons.append((btn, view))

        nav_layout.addStretch()
        layout.addWidget(nav)

        status_widget = QWidget()
        status_layout = QVBoxLayout(status_widget)
        status_layout.setContentsMargins(12, 12, 20, 12)

        status_label = QLabel("System Status")
        status_label.setObjectName("status-label")
        status_layout.addWidget(status_label)

        statuses = [
            ("Engine running", "green"),
            ("3 jobs active", "blue"),
            ("IP rotation ON", "green"),
        ]

        for text, color in statuses:
            item = QWidget()
            item_layout = QHBoxLayout(item)
            item_layout.setContentsMargins(0, 0, 0, 0)

            dot = QLabel()
            dot.setFixedSize(7, 7)
            dot.setObjectName(f"dot-{color}")
            item_layout.addWidget(dot)

            label = QLabel(text)
            label.setObjectName("status-text")
            item_layout.addWidget(label)
            item_layout.addStretch()

            status_layout.addWidget(item)

        layout.addWidget(status_widget)
        return sidebar

    def create_topbar(self):
        topbar = QWidget()
        topbar.setObjectName("topbar")
        topbar.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

        self.topbar_layout = QBoxLayout(QBoxLayout.LeftToRight, topbar)
        self.topbar_layout.setContentsMargins(24, 20, 24, 18)
        self.topbar_layout.setSpacing(16)

        left_widget = QWidget()
        left_layout = QHBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(12)

        self.page_title = QLabel("Dashboard")
        self.page_title.setObjectName("page-title")

        self.page_badge = QLabel("Live")
        self.page_badge.setObjectName("badge")

        left_layout.addWidget(self.page_title)
        left_layout.addWidget(self.page_badge)
        left_layout.addStretch()

        self.topbar_layout.addWidget(left_widget, 1)

        self.topbar_actions = QWidget()
        right_layout = QHBoxLayout(self.topbar_actions)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(12)

        # Topbar actions are intentionally empty for now.

        self.topbar_actions.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Minimum)

        self.topbar_layout.addWidget(
            self.topbar_actions, 0, Qt.AlignRight | Qt.AlignVCenter
        )
        self.update_responsive_layout(self.width())
        return topbar

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_responsive_layout(event.size().width())

    def update_responsive_layout(self, width):
        actions_layout = self.topbar_actions.layout()
        if width < 1080:
            self.topbar_layout.setDirection(QBoxLayout.TopToBottom)
            self.topbar_layout.setSpacing(14)
            actions_layout.setAlignment(Qt.AlignLeft)
        else:
            self.topbar_layout.setDirection(QBoxLayout.LeftToRight)
            self.topbar_layout.setSpacing(16)
            actions_layout.setAlignment(Qt.AlignRight)

    def apply_styles(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
            }
            QFrame#app-container {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-radius: 24px;
            }
            #sidebar {
                background-color: #ffffff;
                border-right: 1px solid #e0e0e0;
                border-top-left-radius: 24px;
                border-bottom-left-radius: 24px;
            }
            #logo {
                border-bottom: 1px solid #e0e0e0;
            }
            QLabel#logo-title {
                font-size: 17px;
                font-weight: 700;
                color: #333333;
            }
            QLabel#logo-sub {
                font-size: 11px;
                color: #666666;
                margin-top: 2px;
            }
            QLabel#nav-sec {
                font-size: 10px;
                font-weight: 600;
                color: #888888;
                padding: 10px 20px 4px;
                text-transform: uppercase;
                letter-spacing: 0.05em;
            }
            QPushButton#nav-item {
                padding: 12px 18px;
                border: none;
                background: none;
                text-align: left;
                color: #333333;
                font-size: 13px;
                border-left: 3px solid transparent;
                border-top-right-radius: 12px;
                border-bottom-right-radius: 12px;
            }
            QPushButton#nav-item:hover {
                background-color: #f0f0f0;
                color: #333333;
            }
            QPushButton#nav-item[active="true"] {
                background-color: #e0e0e0;
                color: #000000;
                border-left-color: #333333;
            }
            #topbar {
                background-color: #ffffff;
                border-bottom: 1px solid #e0e0e0;
                border-top-right-radius: 24px;
            }
            QWidget#main-content {
                background-color: #ffffff;
            }
            QScrollArea#content-area {
                background-color: #ffffff;
                border: none;
            }
            QStackedWidget#content-stack {
                background-color: #ffffff;
            }
            QLabel#page-title {
                font-size: 24px;
                font-weight: 700;
                color: #333333;
            }
            QLabel#badge {
                font-size: 12px;
                padding: 6px 12px;
                border-radius: 999px;
                background-color: #f0f0f0;
                color: #333333;
                border: 1px solid #cccccc;
                font-weight: 600;
                min-width: 60px;
                text-align: center;
            }
            QPushButton#btn {
                padding: 10px 18px;
                border-radius: 999px;
                font-size: 13px;
                font-weight: 600;
                border: 1px solid #333333;
                background: #333333;
                color: #ffffff;
            }
            QPushButton#btn:hover {
                background-color: #555555;
                border-color: #555555;
            }
            QPushButton#btn-primary {
                padding: 10px 18px;
                border-radius: 999px;
                font-size: 13px;
                font-weight: 600;
                background-color: #333333;
                color: #ffffff;
                border: 1px solid #333333;
            }
            QPushButton#btn-primary:hover {
                background-color: #555555;
                border-color: #555555;
            }
            QPushButton#btn-danger {
                padding: 10px 18px;
                border-radius: 999px;
                background-color: #c62828;
                color: #ffffff;
                border: 1px solid #c62828;
            }
            QPushButton#btn-danger:hover {
                background-color: #b71c1c;
            }
            QFrame#section-card {
                background-color: #f5f5f5;
                border: 1px solid #e0e0e0;
                border-radius: 18px;
            }
            QFrame#green-section {
                background-color: #f0f0f0;
                border: 1px solid #d0d0d0;
                border-radius: 18px;
            }
            QFrame#metric-card {
                background-color: #f0f0f0;
                border: 1px solid #d0d0d0;
                border-radius: 16px;
            }
            QFrame#job-card {
                background-color: #f0f0f0;
                border: 1px solid #d0d0d0;
                border-radius: 16px;
            }
            QLabel#metric-label {
                font-size: 11px;
                color: #666666;
                text-transform: uppercase;
                letter-spacing: 0.05em;
                margin-bottom: 6px;
            }
            QLabel#metric-value {
                font-size: 26px;
                font-weight: 700;
                color: #333333;
            }
            QLabel#metric-sub, QLabel#job-meta {
                font-size: 12px;
                color: #666666;
            }
            QLabel#section-title {
                font-size: 16px;
                font-weight: 700;
                color: #333333;
            }
            QLabel#job-name {
                font-size: 14px;
                font-weight: 700;
                color: #333333;
            }
            QLabel#status-label {
                font-size: 10px;
                color: #888888;
            }
            QLabel#status-text {
                font-size: 12px;
                color: #666666;
            }
            QLabel#dot-green {
                background-color: #4caf50;
                border-radius: 50%;
            }
            QLabel#dot-blue {
                background-color: #1976d2;
                border-radius: 50%;
            }
            QPushButton#btn-small {
                padding: 6px 14px;
                font-size: 12px;
                border-radius: 999px;
                background-color: #f0f0f0;
                border: 1px solid #cccccc;
                color: #333333;
            }
            QPushButton#btn-small:hover {
                background-color: #e0e0e0;
            }
            QPushButton#btn-primary-small {
                padding: 6px 14px;
                font-size: 12px;
                border-radius: 999px;
                background-color: #333333;
                color: #ffffff;
                border: 1px solid #333333;
            }
            QPushButton#btn-danger-small {
                padding: 6px 14px;
                font-size: 12px;
                border-radius: 999px;
                background-color: #c62828;
                color: #ffffff;
                border: 1px solid #c62828;
            }
            QFrame#dashboard-card {
                background-color: #f5f5f5;
                border: 1px solid #e0e0e0;
                border-radius: 24px;
                padding: 0px;
            }
            QWidget#filter-bar {
                background-color: #f5f5f5;
                border: 1px solid #e0e0e0;
                border-radius: 16px;
                padding: 12px;
            }
            QLineEdit#search-input {
                border: 1px solid #cccccc;
                border-radius: 12px;
                background-color: #ffffff;
                padding: 10px 14px;
                color: #333333;
            }
            QLineEdit#search-input:focus {
                border-color: #333333;
                background-color: #ffffff;
            }
            QComboBox#filter-select {
                border: 1px solid #cccccc;
                border-radius: 12px;
                padding: 10px 12px;
                min-width: 170px;
                background-color: #ffffff;
                color: #333333;
            }
            QComboBox#filter-select::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 30px;
                border-left: 1px solid #cccccc;
            }
            QPushButton#btn-new-job,
            QPushButton#btn-run-all,
            QPushButton#btn-export-data {
                padding: 10px 18px;
                border-radius: 12px;
                font-size: 13px;
                font-weight: 700;
                min-height: 40px;
            }
            QPushButton#btn-new-job {
                background-color: #f0f0f0;
                color: #333333;
                border: 1px solid #cccccc;
            }
            QPushButton#btn-new-job:hover {
                background-color: #e0e0e0;
            }
            QPushButton#btn-run-all {
                background-color: #333333;
                color: #ffffff;
                border: 1px solid #333333;
            }
            QPushButton#btn-run-all:hover {
                background-color: #555555;
                border-color: #555555;
            }
            QPushButton#btn-export-data {
                background-color: transparent;
                color: #333333;
                border: 1px solid #cccccc;
            }
            QPushButton#btn-export-data:hover {
                background-color: #f0f0f0;
            }
            QPushButton#action-btn {
                min-width: 34px;
                min-height: 34px;
                border-radius: 12px;
                background-color: #f0f0f0;
                border: 1px solid #cccccc;
                color: #333333;
                font-size: 14px;
            }
            QPushButton#action-btn:hover {
                background-color: #e0e0e0;
            }
            QPushButton#action-btn:pressed {
                background-color: #d0d0d0;
            }
            QTableWidget#data-table {
                background-color: #ffffff;
            }
            QTableWidget::item {
                padding: 12px 10px;
                border: none;
            }
            QTableWidget::item:selected {
                background-color: #e0e0e0;
                color: #333333;
            }
            QTableWidget::item:hover {
                background-color: #f0f0f0;
            }
            QLabel#tag {
                padding: 6px 12px;
                border-radius: 999px;
                background-color: #f0f0f0;
                font-size: 11px;
                font-weight: 600;
                color: #333333;
            }
            QLabel#progress-caption {
                font-size: 12px;
                color: #666666;
            }
            QTableWidget {
                background-color: #f5f5f5;
                border: none;
                gridline-color: #e0e0e0;
                color: #333333;
                selection-background-color: #d0d0d0;
                selection-color: #333333;
            }
            QHeaderView::section {
                background-color: #f0f0f0;
                border: none;
                border-bottom: 1px solid #d0d0d0;
                padding: 10px 12px;
                color: #333333;
                font-size: 12px;
                font-weight: 600;
            }
            QFrame#metrics-section {
                background: transparent;
            }
            QFrame#jobs-section {
                background: transparent;
            }
            QFrame#preview-section {
                background: transparent;
            }
            QFrame#section-header {
                background: transparent;
                padding: 0;
            }
            QFrame#table-container {
                background: #f5f5f5;
                border: 1px solid #e0e0e0;
                border-radius: 12px;
                padding: 16px;
            }
        """)

    def navigate(self, view_name):
        for btn, view in self.nav_buttons:
            is_active = view == view_name
            btn.setProperty("active", is_active)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        if view_name == "dashboard":
            self.stacked_widget.setCurrentWidget(self.dashboard_view)
            self.dashboard_view.apply_styles()
            self.page_title.setText("Dashboard")
            self.page_badge.setText("Live")
            self.topbar_actions.show()
        elif view_name == "data":
            self.stacked_widget.setCurrentWidget(self.data_view)
            self.page_title.setText("Extracted Data")
            self.page_badge.setText(f"{len(self.data_view.records)} records")
            self.topbar_actions.hide()
        elif view_name == "scraper":
            self.stacked_widget.setCurrentWidget(self.scraper_view)
            self.page_title.setText("Scraper Jobs")
            total_jobs = self.scraper_view.get_total_jobs_count()
            self.page_badge.setText(
                f"{total_jobs} Job" if total_jobs == 1 else f"{total_jobs} Jobs"
            )
            self.topbar_actions.show()
        elif view_name == "schedule":
            self.stacked_widget.setCurrentWidget(self.schedule_view)
            self.page_title.setText("Scheduler")
            self.page_badge.setText("Next run: 01:30 PM")
            self.topbar_actions.show()
        elif view_name == "proxy":
            self.stacked_widget.setCurrentWidget(self.proxy_view)
            self.page_title.setText("Proxy & Anti-Block")
            self.page_badge.setText("Rotation ON")
            self.topbar_actions.show()
        elif view_name == "export":
            self.stacked_widget.setCurrentWidget(self.export_view)
            self.page_title.setText("Export Data")
            self.page_badge.setText("Ready")
            self.topbar_actions.show()
        elif view_name == "errors":
            self.stacked_widget.setCurrentWidget(self.error_log_view)
            self.page_title.setText("Execution Errors")
            error_count = len(self.error_log_view.error_rows)
            self.page_badge.setText(
                f"{error_count} Issue" if error_count == 1 else f"{error_count} Issues"
            )
            self.topbar_actions.show()

        for btn, v in self.nav_buttons:
            btn.setProperty("active", v == view_name)
            btn.style().unpolish(btn)
            btn.style().polish(btn)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
