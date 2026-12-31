from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem

import theme

# Columns shown as badges, wherever they appear
HEADINGS = ("Priority", "Status", "Duty")

MARGIN = 8
DOT_RADIUS = 4


class BadgeDelegate(QStyledItemDelegate):
    """Shows a priority as a coloured label, and a status with a coloured dot.

    The words always stay visible, so nothing depends on seeing the colour.
    """

    def paint(self, painter, option, index):
        cell = QStyleOptionViewItem(option)
        self.initStyleOption(cell, index)
        text, cell.text = cell.text, ""

        # The normal cell first, for its background and selection
        cell.widget.style().drawControl(
            QStyle.ControlElement.CE_ItemViewItem, cell, painter, cell.widget
        )

        area = QRectF(cell.rect).adjusted(MARGIN, 0, -MARGIN, 0)
        color = QColor(theme.TEXT)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setFont(cell.font)

        if text in theme.PRIORITIES:
            background, foreground = theme.PRIORITIES[text]
            color = QColor(foreground)
            height = cell.fontMetrics.height() + 6
            width = cell.fontMetrics.horizontalAdvance(text) + 20
            label = QRectF(
                area.left(), area.center().y() - height / 2,
                min(width, area.width()), height,
            )
            painter.setBrush(QColor(background))
            painter.drawRoundedRect(label, 8, 8)
            area = label.adjusted(10, 0, 0, 0)

        elif text in theme.STATUSES:
            painter.setBrush(QColor(theme.STATUSES[text]))
            painter.drawEllipse(
                QPointF(area.left() + DOT_RADIUS, area.center().y()),
                DOT_RADIUS, DOT_RADIUS,
            )
            area.adjust(DOT_RADIUS * 2 + 7, 0, 0, 0)

        painter.setPen(color)
        painter.drawText(
            area, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text
        )
        painter.restore()
