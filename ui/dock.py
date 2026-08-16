import sys

from PySide6.QtWidgets import QApplication, QWidget, QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit, \
    QPushButton, QSpacerItem, QSizePolicy, QButtonGroup
from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QCursor


class DockUI(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        # self.resize(400, 300)

        self._layout_main = QVBoxLayout(self)



        self._frame_layout = QFormLayout(self)

        # self._label_title = QLabel('Title')
        self._label_tags = QLabel('Tag')
        self._line_edit_title = QLineEdit()
        self._line_edit_tags = QLineEdit()

        # self._frame_layout.addRow(self._label_title, self._line_edit_title)
        self._frame_layout.addRow(self._label_tags, self._line_edit_tags)

        self._layout_create = QVBoxLayout()
        self._btn_create_dock = QPushButton('Create Dock')
        self._btn_create_dock_plug = QPushButton('Create Dock and Plug')
        self._btn_remove_dock = QPushButton('Remove Dock')
        self._btn_remove_plug = QPushButton('Remove Plug')
        self._layout_create.addWidget(self._btn_create_dock)
        self._layout_create.addWidget(self._btn_create_dock_plug)
        div_spacer = QSpacerItem(20, 8, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self._layout_create.addItem(div_spacer)
        self._layout_create.addWidget(self._btn_remove_dock)
        self._layout_create.addWidget(self._btn_remove_plug)
        create_spacer = QSpacerItem(20, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self._layout_create.addItem(create_spacer)

        self._layout_nodes = QVBoxLayout()
        self._btn_self = QPushButton('Self')
        self._btn_noop = QPushButton('NoOp')
        self._btn_dot = QPushButton('Dot')
        self._layout_nodes.addWidget(self._btn_self)
        self._layout_nodes.addWidget(self._btn_noop)
        self._layout_nodes.addWidget(self._btn_dot)
        nodes_spacer = QSpacerItem(20, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        self._layout_nodes.addItem(nodes_spacer)

        self._btn_group = QButtonGroup()
        self._btn_group.addButton(self._btn_self, id=1)
        self._btn_group.addButton(self._btn_noop, id=2)
        self._btn_group.addButton(self._btn_dot, id=3)

        self._h_layout = QHBoxLayout()
        self._h_layout.addLayout(self._layout_create)
        spacer = QSpacerItem(20, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self._h_layout.addItem(spacer)
        self._h_layout.addLayout(self._layout_nodes)
        self._line_edit_tags.setFixedHeight(24)
        self._line_edit_title.setFixedHeight(24)

        self._layout_main.addWidget(self._line_edit_title)
        self._layout_main.addLayout(self._frame_layout)
        main_spacer = QSpacerItem(20, 8, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self._layout_main.addItem(main_spacer)
        self._layout_main.addLayout(self._h_layout)

        self._set_properties()

    def _set_properties(self):
        self._btn_self.setCheckable(True)
        self._btn_dot.setCheckable(True)
        self._btn_noop.setCheckable(True)
        self._btn_self.setChecked(True)
        self._layout_create.setSpacing(0)
        self._layout_nodes.setSpacing(0)
        self._line_edit_title.setFocus()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Popup)
        # self._label_title.setAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
        self._label_tags.setAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
        self.move(QPoint(QCursor.pos().x() - 100, QCursor.pos().y() - 20))


if __name__ == '__main__':

    app = QApplication(sys.argv)
    window = DockUI()
    window.show()
    sys.exit(app.exec())