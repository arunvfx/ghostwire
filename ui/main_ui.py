import sys

from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QStackedWidget, QDialog, QVBoxLayout, QApplication

import constants
from . import dock, plug


class AnchorItem:
    """Data object representing an Anchor node."""

    def __init__(self, name: str, node_type: str, tags: list[str], linked_count: int):
        self.name = name
        self.node_type = node_type
        self.tags = tags
        self.linked_count = linked_count


raw_docks = [
    AnchorItem("beauty_pass", "Merge2", ["Foreground Comp", "Cleanup"], 3),
    AnchorItem("cam_main", "Camera2", ["Camera", "Setup"], 5),
    AnchorItem("specular", "Grade", ["Color", "Foreground Comp"], 2),
    AnchorItem("crypto_matte", "Cryptomatte", ["Channel", "Cleanup"], 4),
    AnchorItem("deep_holdout", "DeepMerge", ["Deep", "Cleanup"], 1),
    AnchorItem("geo_scene", "Scene", ["3D", "Setup"], 2),
    AnchorItem("grade_final", "ColorCorrect", ["Color", "Grade"], 6),
]


class DockAndPlug(QDialog):
    def __init__(self, parent=None):
        super(DockAndPlug, self).__init__(parent)
        self.resize(400, 220)
        self.current_mode = constants.Identifier.DOCK.value

        self._layout = QVBoxLayout(self)

        self.stacked = QStackedWidget(self)

        self.dock = dock.DockUI()
        self.plug = plug.PlugUI()
        self.stacked.addWidget(self.dock)
        self.stacked.addWidget(self.plug)

        self._layout.addWidget(self.stacked)

        self._set_properties()
        self._set_stylesheet()

        self.plug.load_data(raw_docks)

    def _set_properties(self):
        # self.resize(400, 300)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Popup)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Popup)
        self.move(QPoint(QCursor.pos().x() - 100, QCursor.pos().y() - 40))

    def set_mode(self, mode_type: str):
        self.current_mode = mode_type
        if mode_type == constants.Identifier.DOCK:

            self.stacked.setCurrentWidget(self.dock)
            self.resize(400, 220)
        else:
            self.stacked.setCurrentWidget(self.plug)
            self.resize(400, 480)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_F8:
            new_mode = constants.Identifier.PLUG.value \
                if self.current_mode == constants.Identifier.DOCK \
                else constants.Identifier.DOCK.value
            self.set_mode(new_mode)
            event.accept()
        else:
            super().keyPressEvent(event)

    def _set_stylesheet(self):
        self.setStyleSheet("QDialog{border: 1px solid #ffffff;border-radius: 5px;}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = DockAndPlug()
    window.show()

    sys.exit(app.exec())
