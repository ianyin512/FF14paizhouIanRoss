from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton
from PySide6.QtCore import Signal, Qt


class HomePage(QWidget):
    goto_planner = Signal()
    goto_editor = Signal()

    def __init__(self):
        super().__init__()

        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignCenter)

        title = QLabel("FF14 团队减伤排轴工具")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 24px; font-weight: bold;")

        planner_btn = QPushButton("🧩 排轴使用者")
        planner_btn.setFixedHeight(50)

        editor_btn = QPushButton("🛠 减伤技能编辑者")
        editor_btn.setFixedHeight(50)

        layout.addWidget(title)
        layout.addSpacing(40)
        layout.addWidget(planner_btn)
        layout.addSpacing(20)
        layout.addWidget(editor_btn)

        self.setLayout(layout)

        planner_btn.clicked.connect(self.goto_planner.emit)
        editor_btn.clicked.connect(self.goto_editor.emit)
