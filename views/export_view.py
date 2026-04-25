from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QComboBox,
    QPushButton
)

class ExportView(QWidget):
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

        title = QLabel("Export Data")
        title.setObjectName("section-title")
        header_layout.addWidget(title)
        header_layout.addStretch()

        layout.addWidget(header)

        export_card = QFrame()
        export_card.setObjectName("section-card")
        export_layout = QVBoxLayout(export_card)
        export_layout.setContentsMargins(16, 16, 16, 16)
        export_layout.setSpacing(12)

        export_label = QLabel("Choose export format")
        export_label.setObjectName("metric-label")
        export_select = QComboBox()
        export_select.addItems(["CSV", "Excel", "JSON"])
        export_select.setObjectName("filter-select")

        range_label = QLabel("Export range")
        range_label.setObjectName("metric-label")
        range_select = QComboBox()
        range_select.addItems(["All records", "Selected records", "Last 7 days", "Last 30 days"])
        range_select.setObjectName("filter-select")

        export_btn = QPushButton("Export Now")
        export_btn.setObjectName("btn-primary-small")

        export_layout.addWidget(export_label)
        export_layout.addWidget(export_select)
        export_layout.addWidget(range_label)
        export_layout.addWidget(range_select)
        export_layout.addWidget(export_btn)

        layout.addWidget(export_card)

        summary_card = QFrame()
        summary_card.setObjectName("section-card")
        summary_layout = QVBoxLayout(summary_card)
        summary_layout.setContentsMargins(16, 16, 16, 16)
        summary_layout.setSpacing(8)

        summary_title = QLabel("Export History")
        summary_title.setObjectName("section-title")
        summary_layout.addWidget(summary_title)
        summary_layout.addWidget(QLabel("Last export: 1,250 records to CSV on April 12, 2026"))
        summary_layout.addWidget(QLabel("Export path: C:/Users/jeann/Documents/exports/scrape-data.csv"))

        layout.addWidget(summary_card)
