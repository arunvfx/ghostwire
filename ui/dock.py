"""
module: _dock.py

description:

"""

# -----------------------------------------------------------
# Built-in modules
# -----------------------------------------------------------
from __future__ import annotations

# -----------------------------------------------------------
# Third-party modules
# -----------------------------------------------------------
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)


# -----------------------------------------------------------
# internal modules
# -----------------------------------------------------------


class DockUI(QWidget):
    """
    Create Dock UI
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        self._layout_main = QVBoxLayout(self)
        header = QLabel("Create a Dock")
        header.setAlignment(Qt.AlignmentFlag.AlignLeft)

        font = QFont()
        font.setPointSize(9)
        font.setBold(True)
        header.setFont(font)

        self._layout_main.addWidget(header)

        self._title_widget = QWidget()
        self.line_edit_title = QLineEdit()
        self.line_edit_tags = QLineEdit()
        self.line_edit_title.setPlaceholderText("Title")
        self.line_edit_tags.setPlaceholderText("add tags")

        self._layout_create = QVBoxLayout()
        self.btn_create_dock = QPushButton("Create Dock")
        self.btn_create_dock_plug = QPushButton("Create Dock and Plug")
        self._layout_create.addWidget(self.btn_create_dock)
        self._layout_create.addWidget(self.btn_create_dock_plug)
        div_spacer = QSpacerItem(
            20, 8, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed
        )
        self._layout_create.addItem(div_spacer)
        create_spacer = QSpacerItem(
            20, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding
        )
        self._layout_create.addItem(create_spacer)

        self._layout_nodes = QVBoxLayout()
        self.btn_self = QPushButton("Self")
        self.btn_dot = QPushButton("Dot")
        self._layout_nodes.addWidget(self.btn_self)
        self._layout_nodes.addWidget(self.btn_dot)
        nodes_spacer = QSpacerItem(
            20, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding
        )
        self._layout_nodes.addItem(nodes_spacer)

        self.btn_group = QButtonGroup()
        self.btn_group.addButton(self.btn_self, id=1)
        self.btn_group.addButton(self.btn_dot, id=2)

        self._h_layout = QHBoxLayout()
        self._h_layout.addLayout(self._layout_create)
        spacer = QSpacerItem(
            20, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed
        )
        self._h_layout.addItem(spacer)
        self._h_layout.addLayout(self._layout_nodes)
        self.line_edit_tags.setFixedHeight(24)
        self.line_edit_title.setFixedHeight(24)

        self._layout_main.addWidget(self.line_edit_title)
        self._layout_main.addWidget(self.line_edit_tags)
        main_spacer = QSpacerItem(
            20, 8, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed
        )
        self._layout_main.addItem(main_spacer)
        self._layout_main.addLayout(self._h_layout)

        self._set_properties()

    def _set_properties(self) -> None:
        """
        set ui properties
        Returns:None

        """
        self.btn_self.setCheckable(True)
        self.btn_dot.setCheckable(True)
        self.btn_self.setChecked(True)
        self._layout_create.setSpacing(0)
        self._layout_nodes.setSpacing(0)
        self.line_edit_title.setFocus()
        self.line_edit_title.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def showEvent(self, event):
        """
        set focus to title by default on show event
        Args:
            event: event

        Returns: None

        """
        super().showEvent(event)
        self.line_edit_title.setFocus()
