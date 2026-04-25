from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QComboBox, QTextEdit
)

class ProxyView(QWidget):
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

        title = QLabel("Proxy & Anti-Block")
        title.setObjectName("section-title")
        header_layout.addWidget(title)
        header_layout.addStretch()

        save_btn = QPushButton("Save Settings")
        save_btn.setObjectName("btn-primary-small")
        header_layout.addWidget(save_btn)

        layout.addWidget(header)

        status_card = QFrame()
        status_card.setObjectName("section-card")
        status_layout = QHBoxLayout(status_card)
        status_layout.setContentsMargins(16, 16, 16, 16)
        status_layout.setSpacing(12)

        items = [
            ("Proxy Mode", "Rotating"),
            ("Active Proxy Pools", "3"),
            ("Captcha Guard", "Enabled"),
            ("Request Delay", "2.5s")
        ]

        for label_text, value_text in items:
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
            status_layout.addWidget(card)

        layout.addWidget(status_card)

        settings_card = QFrame()
        settings_card.setObjectName("section-card")
        settings_layout = QVBoxLayout(settings_card)
        settings_layout.setContentsMargins(16, 16, 16, 16)
        settings_layout.setSpacing(12)

        settings_title = QLabel("Active Anti-Blocking Configuration")
        settings_title.setObjectName("section-title")
        settings_layout.addWidget(settings_title)

        proxy_label = QLabel("Proxy Provider")
        proxy_label.setObjectName("metric-label")
        proxy_select = QComboBox()
        proxy_select.addItems(["Auto rotate", "Custom proxy list", "No proxy"])
        proxy_select.setObjectName("filter-select")

        ua_label = QLabel("User-Agent Rotation")
        ua_label.setObjectName("metric-label")
        ua_select = QComboBox()
        ua_select.addItems(["Enabled", "Disabled"])
        ua_select.setObjectName("filter-select")

        settings_layout.addWidget(proxy_label)
        settings_layout.addWidget(proxy_select)
        settings_layout.addWidget(ua_label)
        settings_layout.addWidget(ua_select)

        layout.addWidget(settings_card)

        list_card = QFrame()
        list_card.setObjectName("section-card")
        list_layout = QVBoxLayout(list_card)
        list_layout.setContentsMargins(16, 16, 16, 16)
        list_layout.setSpacing(8)

        list_title = QLabel("Proxy List / Custom Headers")
        list_title.setObjectName("section-title")
        list_text = QTextEdit()
        list_text.setPlaceholderText("http://username:password@proxy1:3128\nhttp://proxy2:3128")
        list_text.setFixedHeight(120)

        list_layout.addWidget(list_title)
        list_layout.addWidget(list_text)

        layout.addWidget(list_card)
