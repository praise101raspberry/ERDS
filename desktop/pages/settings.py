from PyQt6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QVBoxLayout,
)

from dialogs.account_dialogs import (
    ChangePasswordDialog,
    NewAccountDialog,
    ResetPasswordDialog,
    RoleDialog,
)
from widgets.data_table import DataTable
from widgets.page import Page


class SettingsPage(Page):

    def __init__(self, api, user, alarm=None):
        super().__init__(api, "Settings", "settings")

        self.user_label = QLabel()
        password_row = QHBoxLayout()
        self.add_button(password_row, "Change my password", self.change_password)

        if alarm:
            self.add_button(password_row, "Test the alarm sound", alarm.test)

        password_row.addStretch()

        mine = QGroupBox("My account")
        form = QFormLayout(mine)
        form.addRow("Logged in as:", self.user_label)
        form.addRow("Server:", QLabel(api.base_url))
        form.addRow(password_row)

        self.table = DataTable([
            ("Username", lambda u: u["username"]),
            ("Email", lambda u: u["email"]),
            ("Role", lambda u: u["role"]),
        ])

        buttons = QHBoxLayout()
        self.add_button(buttons, "New account", self.new_account, "add")
        self.add_button(buttons, "Change role", self.change_role)
        self.add_button(buttons, "Reset password", self.reset_password)
        buttons.addStretch()

        self.accounts = QGroupBox("Accounts")
        layout = QVBoxLayout(self.accounts)
        layout.addWidget(self.table)
        layout.addLayout(buttons)

        self.content.addWidget(mine)
        self.content.addWidget(self.accounts, 1)
        self.content.addStretch()

        self.set_user(user)

    def set_user(self, user):
        self.is_admin = user["role"] == "admin"
        self.user_label.setText(f"{user['username']} ({user['role']})")
        self.accounts.setVisible(self.is_admin)

    def load(self):
        if self.is_admin:
            self.table.show_records(self.api.get_users())

    def change_password(self):
        if ChangePasswordDialog(self.api.change_password, self).exec():
            QMessageBox.information(self, "Success", "Your password was changed.")

    def new_account(self):
        if NewAccountDialog(self.api.create_user, self).exec():
            self.refresh()

    def selected_user(self):
        users = self.table.selected()

        if not users:
            self.show_error("Select an account first.")
            return None

        return users[0]

    def change_role(self):
        user = self.selected_user()

        if user is None:
            return

        def save(data):
            self.api.change_role(user["id"], data)

        if RoleDialog(save, user, self).exec():
            self.refresh()

    def reset_password(self):
        user = self.selected_user()

        if user is None:
            return

        def save(data):
            self.api.reset_password(user["id"], data)

        if ResetPasswordDialog(save, user["username"], self).exec():
            self.refresh()
            QMessageBox.information(
                self, "Success", f"The password of {user['username']} was reset."
            )
