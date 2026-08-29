"""
module: main_ui.py

description:

"""

# -----------------------------------------------------------
# Built-in modules
# -----------------------------------------------------------

# -----------------------------------------------------------
# Third-party modules
# -----------------------------------------------------------
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QCursor, QFont
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

import constants

# -----------------------------------------------------------
# internal modules
# -----------------------------------------------------------
from .dock import DockUI
from .plug import PlugUI


class DockAndPlug(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.resize(300, 220)
        self.current_mode = None

        self._layout = QVBoxLayout(self)
        self.dock = DockUI()
        self.plug = PlugUI()
        self.helper = ConnectorHelper()
        self.stacked = QStackedWidget(self)
        self.stacked.addWidget(self.dock)
        self.stacked.addWidget(self.plug)
        self.stacked.addWidget(self.helper)

        self._layout.addWidget(self.stacked)
        self._set_properties()
        self._set_stylesheet()

    def _set_properties(self):
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Popup)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.move(QPoint(QCursor.pos().x() - 100, QCursor.pos().y() - 40))
        self._layout.setContentsMargins(0, 0, 0, 0)

    def set_mode(self, mode_type: str):
        self.current_mode = mode_type
        if mode_type == constants.Identifier.DOCK:
            self.resize(300, 220)
            self.stacked.setCurrentWidget(self.dock)

        elif mode_type == constants.Identifier.PLUG:
            self.resize(450, 400)
            self.stacked.setCurrentWidget(self.plug)

        elif mode_type == constants.Identifier.HELPER:
            self.resize(300, 220)
            self.stacked.setCurrentWidget(self.helper)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Tab:
            if self.current_mode == constants.Identifier.DOCK:
                new_mode = constants.Identifier.PLUG.value
            elif self.current_mode == constants.Identifier.PLUG:
                new_mode = constants.Identifier.HELPER.value
            else:
                new_mode = constants.Identifier.DOCK.value

            self.set_mode(new_mode)
            event.accept()
        else:
            super().keyPressEvent(event)

    def _set_stylesheet(self):
        self.setStyleSheet("QDialog{border: 1px solid #ffffff;border-radius: 5px;}")


class ConnectorHelper(QWidget):
    def __init__(self):
        super().__init__()
        self._layout_main = QVBoxLayout(self)
        header = QLabel("Plug Helpers")
        header.setAlignment(Qt.AlignmentFlag.AlignLeft)

        font = QFont()
        font.setPointSize(9)
        font.setBold(True)
        header.setFont(font)

        self._layout_header = QHBoxLayout()
        self._layout_header.addWidget(header)

        self._layout_main.addLayout(self._layout_header)

        self.btn_connect_siblings_by_name = QPushButton("Connect Siblings by Dock Name")
        self._layout_main.addWidget(self.btn_connect_siblings_by_name)

        self.btn_connect_all_by_name = QPushButton("Connect all by Dock Name")
        self._layout_main.addWidget(self.btn_connect_all_by_name)

        self.btn_connect_by_node_name = QPushButton("Connect by Node Name")
        self._layout_main.addWidget(self.btn_connect_by_node_name)

        self.btn_convert_to_dot = QPushButton("Convert to Dot")
        self._layout_main.addWidget(self.btn_convert_to_dot)

        self.btn_convert_all_to_dot = QPushButton("Convert all to Dot")
        self._layout_main.addWidget(self.btn_convert_all_to_dot)

        self.btn_remove_dock = QPushButton("Remove Dock")
        self._layout_main.addWidget(self.btn_remove_dock)

        self._layout_main.addStretch()
