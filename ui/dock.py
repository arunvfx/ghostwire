import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, \
    QPushButton, QSpacerItem, QSizePolicy, QButtonGroup


class DockUI(QWidget):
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

        # self._form_layout = QFormLayout(self)
        self._title_widget = QWidget()
        # self._label_tags = QLabel('Tag')
        self.line_edit_title = QLineEdit()
        self.line_edit_tags = QLineEdit()
        self.line_edit_title.setPlaceholderText("Title")

        # self._frame_layout.addRow(self._label_title, self.line_edit_title)
        # self._form_layout.addRow(self._label_tags, self.line_edit_tags)

        self._layout_create = QVBoxLayout()
        self.btn_create_dock = QPushButton('Create Dock')
        self.btn_create_dock_plug = QPushButton('Create Dock and Plug')
        self.btn_remove_dock = QPushButton('Remove Dock')
        self.btn_remove_plug = QPushButton('Remove Plug')
        self._layout_create.addWidget(self.btn_create_dock)
        self._layout_create.addWidget(self.btn_create_dock_plug)
        div_spacer = QSpacerItem(20, 8, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self._layout_create.addItem(div_spacer)
        self._layout_create.addWidget(self.btn_remove_dock)
        self._layout_create.addWidget(self.btn_remove_plug)
        create_spacer = QSpacerItem(20, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        self._layout_create.addItem(create_spacer)

        self._layout_nodes = QVBoxLayout()
        self.btn_self = QPushButton('Self')
        self.btn_noop = QPushButton('NoOp')
        self.btn_dot = QPushButton('Dot')
        self._layout_nodes.addWidget(self.btn_self)
        self._layout_nodes.addWidget(self.btn_noop)
        self._layout_nodes.addWidget(self.btn_dot)
        nodes_spacer = QSpacerItem(20, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        self._layout_nodes.addItem(nodes_spacer)

        self.btn_group = QButtonGroup()
        self.btn_group.addButton(self.btn_self, id=1)
        self.btn_group.addButton(self.btn_noop, id=2)
        self.btn_group.addButton(self.btn_dot, id=3)

        self._h_layout = QHBoxLayout()
        self._h_layout.addLayout(self._layout_create)
        spacer = QSpacerItem(20, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self._h_layout.addItem(spacer)
        self._h_layout.addLayout(self._layout_nodes)
        self.line_edit_tags.setFixedHeight(24)
        self.line_edit_title.setFixedHeight(24)

        self._layout_main.addWidget(self.line_edit_title)
        # self._layout_main.addLayout(self._form_layout)
        main_spacer = QSpacerItem(20, 8, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self._layout_main.addItem(main_spacer)
        self._layout_main.addLayout(self._h_layout)

        self._set_properties()

    def _set_properties(self):
        self.btn_self.setCheckable(True)
        self.btn_dot.setCheckable(True)
        self.btn_noop.setCheckable(True)
        self.btn_self.setChecked(True)
        self._layout_create.setSpacing(0)
        self._layout_nodes.setSpacing(0)
        self.line_edit_title.setFocus()
        # self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Popup)
        # self.move(QPoint(QCursor.pos().x() - 100, QCursor.pos().y() - 20))


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = DockUI()
    window.show()
    sys.exit(app.exec())
