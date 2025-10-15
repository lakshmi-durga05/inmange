from PyQt5 import QtWidgets
import sys
from ims.common.db import init_db, SessionLocal
from ims.services.auth_service import AuthService
from ims.ui.login import LoginDialog
from ims.ui.main_window import MainWindow
from ims.common.outbox import OutboxDispatcher


def main():
    init_db()
    app = QtWidgets.QApplication(sys.argv)
    app.setApplicationName("Inventory Management System")

    # Global stylesheet for improved UI/UX (light theme)
    app.setStyleSheet(
        """
        QWidget { font-family: 'Segoe UI', Arial; font-size: 11pt; }
        QMainWindow { background: #f8f9fb; }
        QTabWidget::pane { border: 1px solid #d0d5dd; border-radius: 6px; background: white; }
        QTabBar::tab { padding: 8px 16px; margin: 2px; border: 1px solid #d0d5dd; border-bottom: none; border-top-left-radius: 6px; border-top-right-radius: 6px; background: #f3f4f6; }
        QTabBar::tab:selected { background: white; color: #111827; }
        QTabBar::tab:!selected { color: #475467; }
        QStatusBar { background: #ffffff; border-top: 1px solid #e5e7eb; }
        QPushButton { background: #2563eb; color: white; border: none; padding: 8px 14px; border-radius: 6px; }
        QPushButton:hover { background: #1e4fd6; }
        QPushButton:disabled { background: #93c5fd; }
        QLineEdit, QSpinBox { background: white; border: 1px solid #d0d5dd; border-radius: 6px; padding: 6px 8px; }
        QLineEdit:focus, QSpinBox:focus { border: 1px solid #2563eb; }
        QTableView { background: white; gridline-color: #e5e7eb; }
        QHeaderView::section { background: #f3f4f6; padding: 6px; border: none; border-right: 1px solid #e5e7eb; }
        QTableView::item:selected { background: #e0ecff; color: #0f172a; }
        QLabel { color: #111827; }
        """
    )

    session = SessionLocal()
    try:
        auth_service = AuthService(session)
        auth_service.ensure_default_admin()
    finally:
        session.close()

    login = LoginDialog()
    if login.exec_() == QtWidgets.QDialog.Accepted:
        user = login.authenticated_user
        # Start the Outbox dispatcher (daemon thread); it will stop with process exit
        dispatcher = OutboxDispatcher()
        dispatcher.start()
        window = MainWindow(user)
        window.show()
        sys.exit(app.exec_())


if __name__ == "__main__":
    main()
