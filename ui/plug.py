import sys

from PySide6.QtCore import (
    QAbstractListModel,
    QModelIndex,
    QPoint,
    QRect,
    QSize,
    QSortFilterProxyModel,
    Qt,
)
from PySide6.QtGui import QColor, QCursor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QPushButton,
    QScrollArea,
    QSpacerItem,
    QStyle,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)


class DockListModel(QAbstractListModel):
    """Model holding the list of Dock items."""

    NameRole = Qt.ItemDataRole.UserRole + 1
    NodeTypeRole = Qt.ItemDataRole.UserRole + 2
    TagsRole = Qt.ItemDataRole.UserRole + 3
    LinkedCountRole = Qt.ItemDataRole.UserRole + 4

    def __init__(self, docks=None, parent=None):
        super().__init__(parent)
        self._docks = docks or []

    def add_docks(self, docks):
        self._docks = docks

    def rowCount(self, parent=QModelIndex()):
        return len(self._docks)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not (0 <= index.row() < len(self._docks)):
            return None

        dock = self._docks[index.row()]

        if role == self.NameRole or role == Qt.ItemDataRole.DisplayRole:
            return dock.name
        elif role == self.NodeTypeRole:
            return dock.node_type
        elif role == self.TagsRole:
            return dock.tags
        elif role == self.LinkedCountRole:
            return dock.linked_count

        return None


# ----------------------------------------------------------------------
# PROXY MODEL (FILTERING)
# ----------------------------------------------------------------------
class DockFilterProxyModel(QSortFilterProxyModel):
    """Handles dual-filtering via search text, explicit #tag search, and tag ribbon."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._search_text = ""
        self._active_tag = "All"

    def set_search_text(self, text: str):
        # self.beginFilterChange()
        self._search_text = text.lower().strip()
        # self.endFilterChange()
        self.invalidateFilter()

    def set_active_tag(self, tag: str):
        # self.beginFilterChange()
        self._active_tag = tag
        # self.endFilterChange()
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row, source_parent):
        model = self.sourceModel()
        index = model.index(source_row, 0, source_parent)

        name = str(model.data(index, DockListModel.NameRole) or "").lower()
        node_class = str(model.data(index, DockListModel.NodeTypeRole) or "").lower()
        tags = [t.lower() for t in (model.data(index, DockListModel.TagsRole) or [])]

        # 1. Filter by Selected Ribbon Tag Button
        if self._active_tag != "All" and self._active_tag.lower() not in tags:
            return False

        # 2. Filter by Search Bar Input
        if self._search_text:
            # Mode A: Explicit Tag Search via "#" Prefix (e.g., "#cam" or "#3d")
            if self._search_text.startswith("#"):
                tag_query = self._search_text[1:]
                return any(tag_query in tag for tag in tags)

            # Mode B: Universal Search (Matches Name, Node Class, OR Tags)
            matches_name = self._search_text in name
            matches_class = self._search_text in node_class
            matches_tag = any(self._search_text in tag for tag in tags)

            return matches_name or matches_class or matches_tag

        return True


# ----------------------------------------------------------------------
# CUSTOM ITEM DELEGATE (CUSTOM DRAWING)
# ----------------------------------------------------------------------
class DockDelegate(QStyledItemDelegate):
    """Custom painter to render multi-line text, tags, and link counts."""

    def sizeHint(self, option, index):
        return QSize(option.rect.width(), 44)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = option.rect
        is_selected = option.state & QStyle.StateFlag.State_Selected
        is_hovered = option.state & QStyle.StateFlag.State_MouseOver

        # Draw Background
        bg_color = (
            QColor("#2a2a2a")
            if is_selected
            else (QColor("#222222") if is_hovered else QColor("#1e1e1e"))
        )
        painter.fillRect(rect, bg_color)

        # if is_selected:
        #     painter.setPen(QPen(QColor("#4a90e2"), 2))
        # painter.drawRect(rect.adjusted(1, 1, -1, -1))

        # Fetch Data
        name = index.data(DockListModel.NameRole)
        node_type = index.data(DockListModel.NodeTypeRole)
        tags = ", ".join(index.data(DockListModel.TagsRole))
        linked_count = index.data(DockListModel.LinkedCountRole)

        # Draw Title (Bold White)
        painter.setPen(QColor("#ffffff"))
        font = painter.font()
        # font.setBold(True)
        # font.setPointSize(10)
        # painter.setFont(font)
        painter.drawText(
            rect.adjusted(10, 6, -80, -20),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            name,
        )

        # Draw Subtitle (Node Type & Tags)
        painter.setPen(QColor("#888888"))
        font.setBold(False)
        font.setPointSize(8)
        painter.setFont(font)
        subtitle = f"{node_type}  •  {tags}"
        painter.drawText(
            rect.adjusted(10, 22, -80, -4),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            subtitle,
        )

        # Draw Linked Badge (Right Aligned)
        badge_text = f"{linked_count} linked"
        badge_rect = QRect(rect.right() - 75, rect.top() + 12, 65, 20)
        painter.setBrush(QColor("#141414"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(badge_rect, 10, 10)

        painter.setPen(QColor("#aaaaaa"))
        painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, badge_text)

        painter.restore()


class PlugUI(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout_main = QVBoxLayout(self)
        header = QLabel("Select a Dock")
        header.setAlignment(Qt.AlignmentFlag.AlignLeft)

        font = QFont()
        font.setPointSize(9)
        font.setBold(True)
        header.setFont(font)

        self._layout_main.addWidget(header)

        self._layout_filter = QHBoxLayout()

        self._search = QLineEdit(self)
        self._search.setPlaceholderText("Search")

        self.btn_filter = QPushButton("Filter")
        self._layout_filter.addWidget(self._search)
        self._layout_filter.addWidget(self.btn_filter)

        self._layout_main.addLayout(self._layout_filter)

        self.tag_scroll = QScrollArea()
        # self.tag_scroll.setFixedHeight(32)
        self.tag_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.tag_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.tag_scroll.setWidgetResizable(True)
        self.tag_scroll.setStyleSheet(
            "QScrollArea { border: none; background: transparent; }"
        )
        tag_widget = QWidget()
        self.tag_scroll.setWidget(tag_widget)

        self._layout_tags = QHBoxLayout(tag_widget)
        self._layout_main.addWidget(self.tag_scroll)

        self.list_view = QListView()
        self.list_view.setItemDelegate(DockDelegate(self))
        self.list_view.setUniformItemSizes(True)
        self._layout_main.addWidget(self.list_view)

        self._set_properties()
        self._set_stylesheet()
        self._search.textChanged.connect(self.on_search_text_changed)
        self.list_view.doubleClicked.connect(self.on_item_selected)

        self.tag_buttons = []

    def _set_properties(self):
        self.resize(480, 350)
        self._search.setFocus()
        self._search.setPlaceholderText("Search dock title or type #tag ...")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Popup)
        self.move(QPoint(QCursor.pos().x() - 100, QCursor.pos().y() - 20))

    def _set_stylesheet(self):
        self.setStyleSheet(
            "QDialog{border: 1px solid #ffffff;border-radius: 5px;} "
            "QListView {background-color: #1e1e1e; border: 1px solid #2a2a2a;"
            "border-radius: 6px;outline: none;}"
        )

    def load_data(self, data):
        self._set_model(data)
        self.set_tags(data)
        pass

    def set_tags(self, raw_docks):
        # Populate Tag Ribbon
        unique_tags = ["All"] + sorted({tag for item in raw_docks for tag in item.tags})

        for tag in unique_tags:
            btn = QPushButton(tag)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet("""
                        QPushButton {
                            background-color: #242424;
                            color: #888888;
                            border-radius: 10px;
                            padding: 3px 10px;
                            font-size: 11px;
                            border: 1px solid transparent;
                        }
                        QPushButton:hover { color: #ffffff; }
                        QPushButton:checked {
                            background-color: #4a90e2;
                            color: #ffffff;
                            font-weight: bold;
                        }
                    """)
            btn.clicked.connect(lambda checked=False, t=tag: self.filter_by_tag(t))
            self._layout_tags.addWidget(btn)
            self.tag_buttons.append(btn)

        # Set "All" as default active tag
        self.tag_buttons[0].setChecked(True)

    def _set_model(self, data):
        # set model
        self._base_model = DockListModel(data, parent=self)
        self._proxy_model = DockFilterProxyModel(self)
        self._proxy_model.setSourceModel(self._base_model)
        self.list_view.setModel(self._proxy_model)

    def filter_by_tag(self, selected_tag: str):
        # Uncheck all other buttons
        for btn in self.tag_buttons:
            btn.setChecked(btn.text() == selected_tag)

        self._proxy_model.set_active_tag(selected_tag)

    def on_search_text_changed(self, text: str):
        self._proxy_model.set_search_text(text)

    def on_item_selected(self, index):
        name = index.data(DockListModel.NameRole)
        print(f"Connecting Wired to Anchor: {name}")
        self.accept()


class AnchorItem:
    """Data object representing an Anchor node."""

    def __init__(self, name: str, node_type: str, tags: list[str], linked_count: int):
        self.name = name
        self.node_type = node_type
        self.tags = tags
        self.linked_count = linked_count


if __name__ == "__main__":
    raw_docks = [
        AnchorItem("beauty_pass", "Merge2", ["Foreground Comp", "Cleanup"], 3),
        AnchorItem("cam_main", "Camera2", ["Camera", "Setup"], 5),
        AnchorItem("specular", "Grade", ["Color", "Foreground Comp"], 2),
        AnchorItem("crypto_matte", "Cryptomatte", ["Channel", "Cleanup"], 4),
        AnchorItem("deep_holdout", "DeepMerge", ["Deep", "Cleanup"], 1),
        AnchorItem("geo_scene", "Scene", ["3D", "Setup"], 2),
        AnchorItem("grade_final", "ColorCorrect", ["Color", "Grade"], 6),
    ]

    app = QApplication(sys.argv)
    window = PlugUI()
    window.load_data(raw_docks)
    window.show()

    sys.exit(app.exec())
