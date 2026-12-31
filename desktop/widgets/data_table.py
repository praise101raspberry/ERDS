from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHeaderView, QTableWidget, QTableWidgetItem

from widgets import badge

# Columns whose text has a known length. The others share the remaining space
WIDTHS = {
    "Incident": 175,
    "Incident No": 175,
    **dict.fromkeys(badge.HEADINGS, 125),
}


class DataTable(QTableWidget):
    """A read-only table that shows one record (a dict) per row."""

    def __init__(self, columns, multi_select=False):
        """columns: list of (heading, function that turns a record into text)"""

        super().__init__(0, len(columns))

        self.columns = columns

        self.setHorizontalHeaderLabels([heading for heading, _ in columns])
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.horizontalHeader().setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.horizontalHeader().setHighlightSections(False)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(40)
        self.setShowGrid(False)
        self.setAlternatingRowColors(True)

        for column, (heading, _) in enumerate(columns):
            if heading in badge.HEADINGS:
                self.setItemDelegateForColumn(column, badge.BadgeDelegate(self))

            if heading in WIDTHS:
                self.horizontalHeader().setSectionResizeMode(
                    column, QHeaderView.ResizeMode.Fixed
                )
                self.setColumnWidth(column, WIDTHS[heading])

        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setSelectionMode(
            QTableWidget.SelectionMode.MultiSelection
            if multi_select
            else QTableWidget.SelectionMode.SingleSelection
        )
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

    def show_records(self, records):
        """Replace the rows, keeping the same records selected."""

        selected = {self.identity(record) for record in self.selected()}

        self.clearSelection()
        self.setRowCount(len(records))

        for row, record in enumerate(records):
            for column, (_, to_text) in enumerate(self.columns):
                self.setItem(row, column, QTableWidgetItem(to_text(record)))

            # The record travels with its row, so the two cannot get out of step
            self.item(row, 0).setData(Qt.ItemDataRole.UserRole, record)

            if self.identity(record) in selected:
                self.selectRow(row)

    @staticmethod
    def identity(record):
        # Summary rows have no id, but their names are unique
        return record["id"] if "id" in record else record["name"]

    def record(self, row):
        return self.item(row, 0).data(Qt.ItemDataRole.UserRole)

    def selected(self):
        return [
            self.record(index.row())
            for index in self.selectionModel().selectedRows()
        ]
