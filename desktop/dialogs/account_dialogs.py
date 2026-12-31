from PyQt6.QtWidgets import QComboBox, QLineEdit

from dialogs.form_dialog import FormDialog
from services.api_client import APIError

ROLES = ["responder", "subscriber", "dispatcher", "admin"]


def password_input():
    field = QLineEdit()
    field.setEchoMode(QLineEdit.EchoMode.Password)

    return field


def role_input(role=ROLES[0]):
    field = QComboBox()
    field.addItems(ROLES)
    field.setCurrentText(role)

    return field


class PasswordFormDialog(FormDialog):
    """A form that asks for a new password twice."""

    def add_password_rows(self):
        self.password = password_input()
        self.password.setPlaceholderText("At least 8 characters")
        self.repeat = password_input()

        self.form.addRow("New password:", self.password)
        self.form.addRow("Repeat password:", self.repeat)

    def new_password(self):
        if self.password.text() != self.repeat.text():
            raise APIError("The passwords do not match.")

        return self.password.text()


class NewAccountDialog(PasswordFormDialog):

    def __init__(self, save, parent=None):
        super().__init__("New Account", save, parent)

        self.username = QLineEdit()
        self.email = QLineEdit()
        self.role = role_input()

        self.form.addRow("Username:", self.username)
        self.form.addRow("Email:", self.email)
        self.form.addRow("Role:", self.role)
        self.add_password_rows()

    def data(self):
        return {
            "username": self.username.text().strip(),
            "email": self.email.text().strip(),
            "role": self.role.currentText(),
            "password": self.new_password(),
        }


class ResetPasswordDialog(PasswordFormDialog):

    def __init__(self, save, username, parent=None):
        super().__init__(f"Reset Password for {username}", save, parent)

        self.add_password_rows()

    def data(self):
        return {"password": self.new_password()}


class ChangePasswordDialog(PasswordFormDialog):

    def __init__(self, save, parent=None):
        super().__init__("Change My Password", save, parent)

        self.current = password_input()

        self.form.addRow("Current password:", self.current)
        self.add_password_rows()

    def data(self):
        return {
            "current_password": self.current.text(),
            "new_password": self.new_password(),
        }


class RoleDialog(FormDialog):

    def __init__(self, save, user, parent=None):
        super().__init__(f"Change Role of {user['username']}", save, parent)

        self.role = role_input(user["role"])
        self.form.addRow("Role:", self.role)

    def data(self):
        return {"role": self.role.currentText()}
