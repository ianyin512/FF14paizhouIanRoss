import sys
from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget

from views.home import HomePage
from views.planner import PlannerPage
from views.editor import EditorPage


class MainWindow(QMainWindow):
    planner_page: object

    def __init__(self):
        super().__init__()
        self.setWindowTitle("FF14 团队减伤排轴工具")
        self.resize(900, 600)

        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        # 页面实例
        self.home_page = HomePage()
        self.planner_page = PlannerPage()
        self.editor_page = EditorPage()

        # 加入栈
        self.stack.addWidget(self.home_page)    # index 0
        self.stack.addWidget(self.planner_page) # index 1
        self.stack.addWidget(self.editor_page)  # index 2

        # 信号绑定
        def open_planner():
            self.stack.setCurrentIndex(1)
            self.planner_page.refresh_from_disk()  # 进入时读取最新 skill_db.json

        self.home_page.goto_planner.connect(open_planner)

        self.home_page.goto_editor.connect(
            lambda: self.stack.setCurrentIndex(2)
        )

        self.planner_page.go_back.connect(
            lambda: self.stack.setCurrentIndex(0)
        )
        self.editor_page.go_back.connect(
            lambda: self.stack.setCurrentIndex(0)
        )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
