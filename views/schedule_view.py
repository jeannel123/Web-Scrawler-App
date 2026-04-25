from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QPushButton, QTableWidget, QTableWidgetItem
)

class ScheduleView(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 24, 20)
        layout.setSpacing(20)

        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)

        title = QLabel("Scheduler")
        title.setObjectName("section-title")
        header_layout.addWidget(title)
        header_layout.addStretch()

        new_schedule_btn = QPushButton("+ New Schedule")
        new_schedule_btn.setObjectName("btn-primary-small")
        header_layout.addWidget(new_schedule_btn)

        layout.addWidget(header)

        stats_card = QFrame()
        stats_card.setObjectName("section-card")
        stats_layout = QHBoxLayout(stats_card)
        stats_layout.setContentsMargins(16, 16, 16, 16)
        stats_layout.setSpacing(12)

        stats = [
            ("Total Scheduled Jobs", "8"),
            ("Next Run", "Today 01:30 PM"),
            ("Active Workers", "4"),
            ("Missed Runs", "1")
        ]

        for label_text, value_text in stats:
            card = QFrame()
            card.setObjectName("metric-card")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(12, 12, 12, 12)

            label = QLabel(label_text)
            label.setObjectName("metric-label")
            value = QLabel(value_text)
            value.setObjectName("metric-value")

            card_layout.addWidget(label)
            card_layout.addWidget(value)
            stats_layout.addWidget(card)

        layout.addWidget(stats_card)

        schedule_table = QTableWidget()
        schedule_table.setColumnCount(5)
        schedule_table.setHorizontalHeaderLabels(["Job", "Frequency", "Next Run", "Status", "Actions"])
        schedule_table.horizontalHeader().setStretchLastSection(True)
        schedule_table.setAlternatingRowColors(True)

        sample_data = [
            ["LinkedIn Global Lead Extractor", "Daily", "Today 01:30 PM", "Scheduled", "Edit"],
            ["APAC Company Directory", "Weekly", "Tomorrow 08:00 AM", "Queued", "Edit"],
            ["EMEA Industry Portal", "Custom", "Today 03:15 PM", "Running", "Edit"]
        ]

        schedule_table.setRowCount(len(sample_data))
        for row, row_values in enumerate(sample_data):
            for col, value in enumerate(row_values):
                schedule_table.setItem(row, col, QTableWidgetItem(value))

        layout.addWidget(schedule_table)
        footer = QLabel("Manage recurring job schedules and monitor task timing for static and dynamic scraping.")
        footer.setObjectName("metric-sub")
        layout.addWidget(footer)
