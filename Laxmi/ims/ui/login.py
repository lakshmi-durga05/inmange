from PyQt5 import QtWidgets
from PyQt5.QtWidgets import QDialog, QVBoxLayout, QLineEdit, QLabel, QPushButton, QMessageBox
from ims.services.auth_service import AuthService


class LoginDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Login - Inventory Management")
        self.authenticated_user = None
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout()
        self.username = QLineEdit()
        self.username.setPlaceholderText("Username")
        self.password = QLineEdit()
        self.password.setPlaceholderText("Password")
        self.password.setEchoMode(QLineEdit.Password)

        self.login_btn = QPushButton("Login")
        self.login_btn.clicked.connect(self._on_login)

        layout.addWidget(QLabel("Please login"))
        layout.addWidget(self.username)
        layout.addWidget(self.password)
        layout.addWidget(self.login_btn)
        self.setLayout(layout)

    def _on_login(self):
        username = self.username.text().strip()
        password = self.password.text()
        if not username or not password:
            QMessageBox.warning(self, "Validation", "Enter username and password")
            return
        ok, user, token, msg = AuthService().authenticate(username, password)
        if ok:
            self.authenticated_user = user
            self.accept()
        else:
            QMessageBox.critical(self, "Login failed", msg)
