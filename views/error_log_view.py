from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class ErrorLogView(QWidget):
    reconfigure_requested = Signal(int)

    def __init__(self):
        super().__init__()
        self.error_rows: list[dict] = []
        self._init_ui()

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        shell = QWidget()
        shell_layout = QVBoxLayout(shell)
        shell_layout.setContentsMargins(24, 24, 24, 24)
        shell_layout.setSpacing(16)

        header = QVBoxLayout()
        title = QLabel("Execution Errors")
        title.setObjectName("error-log-title")
        subtitle = QLabel("Failed runs and zero-record jobs across scraper executions.")
        subtitle.setObjectName("error-log-subtitle")
        self.summary_label = QLabel("No execution issues recorded.")
        self.summary_label.setObjectName("error-log-summary")
        header.addWidget(title)
        header.addWidget(subtitle)
        header.addWidget(self.summary_label, 0, Qt.AlignLeft)
        shell_layout.addLayout(header)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(
            [
                "Job Name",
                "Run Date",
                "Records",
                "Error Type",
                "Recommended Fix",
                "Action",
            ]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        shell_layout.addWidget(self.table)

        scroll.setWidget(shell)
        root.addWidget(scroll)

        self.setStyleSheet(
            """
            QLabel#error-log-title {
                font-size: 22px;
                font-weight: 800;
                color: #1d1d1d;
            }
            QLabel#error-log-subtitle {
                font-size: 12px;
                color: #5e6b73;
            }
            QLabel#error-log-summary {
                font-size: 12px;
                font-weight: 700;
                color: #96611b;
                background: #fff6df;
                border: 1px solid #f0d48b;
                border-radius: 999px;
                padding: 6px 12px;
            }
            QTableWidget {
                background: #ffffff;
                border: 1px solid #d9e8e1;
                border-radius: 12px;
                gridline-color: #e5efe6;
            }
            QTableWidget::item {
                padding: 8px 10px;
            }
            QPushButton#error-log-action {
                min-height: 32px;
                padding: 0 12px;
                border-radius: 8px;
                background: #edf7ee;
                border: 1px solid #bdd8c3;
                color: #2f6a38;
                font-weight: 700;
            }
            QPushButton#error-log-action:hover {
                background: #dff0e2;
            }
            """
        )

    def add_error(self, payload: dict) -> None:
        self.error_rows.insert(0, dict(payload))
        self._render()

    def load_errors(self, payloads: list[dict]) -> None:
        self.error_rows = list(payloads)
        self._render()

    def _render(self) -> None:
        self.table.setRowCount(len(self.error_rows))
        self.summary_label.setText(
            "No execution issues recorded."
            if not self.error_rows
            else f"{len(self.error_rows)} issue(s) logged"
        )

        for row, payload in enumerate(self.error_rows):
            values = [
                payload.get("job_name", "-"),
                payload.get("run_date", "-"),
                str(payload.get("records", 0)),
                payload.get("error_type", "-"),
                payload.get("recommended_fix", "-"),
            ]
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(str(value)))

            action_btn = QPushButton("Re-configure")
            action_btn.setObjectName("error-log-action")
            job_id = payload.get("job_id")
            action_btn.clicked.connect(
                lambda checked=False, current_job_id=job_id: self.reconfigure_requested.emit(
                    current_job_id
                )
            )
            self.table.setCellWidget(row, 5, action_btn)
