"""
module: _plug.py

description: Plug UI

"""

# -----------------------------------------------------------
# Built-in modules
# -----------------------------------------------------------
from __future__ import annotations

# -----------------------------------------------------------
# Third-party modules
# -----------------------------------------------------------
from PySide6.QtCore import (
    QAbstractListModel,
    QModelIndex,
    QRect,
    QSize,
    QSortFilterProxyModel,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QPushButton,
    QScrollArea,
    QStyle,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)
# -----------------------------------------------------------
# internal modules
# -----------------------------------------------------------
from constants import ALL_FILTER
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from smartwire.actions import Dock


class DockListModel(QAbstractListModel):
    """
    Construct list model.
    """

    # custom user roles.
    NameRole = Qt.ItemDataRole.UserRole + 1
    NodeTypeRole = Qt.ItemDataRole.UserRole + 2
    TagsRole = Qt.ItemDataRole.UserRole + 3
    LinkedCountRole = Qt.ItemDataRole.UserRole + 4
    DockNodeRole = Qt.ItemDataRole.UserRole + 5
    BackdropsRole = Qt.ItemDataRole.UserRole + 6

    def __init__(self, docks=None, parent=None):
        super().__init__(parent)
        self._docks = docks or []

    def add_docks(self, docks):
        self.beginResetModel()
        self._docks = docks
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return len(self._docks)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not (0 <= index.row() < len(self._docks)):
            return None

        dock = self._docks[index.row()]

        if role == self.NameRole or role == Qt.ItemDataRole.DisplayRole:
            return dock.dock_name
        elif role == self.NodeTypeRole:
            return dock.node_type
        elif role == self.TagsRole:
            return dock.tags
        elif role == self.LinkedCountRole:
            return dock.linked_count
        elif role == self.DockNodeRole:
            return dock.node
        elif role == self.BackdropsRole:
            return [backdrop.strip() for backdrop in (dock.backdrop or "").split(",") if backdrop.strip()]

        return None


class DockFilterProxyModel(QSortFilterProxyModel):
    """
    Proxy Model to filter by tag/backdrop
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._search_text = ""
        self._active_tag = ALL_FILTER

    def set_search_text(self, text: str) -> None:
        """
        set search text
        Args:
            text: text to search

        Returns: None

        """
        self._search_text = text.lower().strip()
        self.invalidateFilter()

    def set_active_tag(self, tag: str) -> None:
        """
        set active tag
        Args:
            tag: active tag

        Returns: None

        """
        self._active_tag = tag
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row, source_parent) -> bool:
        """
        filter by name / tag / backdrop

        Returns: is match found by name/class/tag/backdrop

        """
        model = self.sourceModel()
        index = model.index(source_row, 0, source_parent)

        name = str(model.data(index, DockListModel.NameRole) or "").lower()
        node_class = str(model.data(index, DockListModel.NodeTypeRole) or "").lower()
        tags = [
            tag.lower() for tag in (model.data(index, DockListModel.TagsRole) or [])
        ]
        backdrops = [
            backdrop.lower() for backdrop in (model.data(index, DockListModel.BackdropsRole) or [])
        ]

        if self._active_tag != ALL_FILTER and self._active_tag.lower() not in tags:
            return False

        if self._search_text:
            if self._search_text.startswith("#"):
                tag_query = self._search_text[1:]
                return any(tag_query in tag for tag in tags)

            if self._search_text.startswith("@"):
                backdrop_query = self._search_text[1:]
                return any(backdrop_query in bd for bd in backdrops)

            matches_name = self._search_text in name
            matches_class = self._search_text in node_class
            matches_tag = any(self._search_text in tag for tag in tags)
            matches_backdrop = any(self._search_text in bd for bd in backdrops)

            return matches_name or matches_class or matches_tag or matches_backdrop

        return True


class DockDelegate(QStyledItemDelegate):
    """
    Customize the style for the listview
    """

    def sizeHint(self, option, index):
        backdrops = index.data(DockListModel.BackdropsRole)
        return QSize(option.rect.width(), 58 if backdrops else 44)

    def paint(self, painter, option, index):
        """
        paint the name, tag, backdrop and linked count.
        Args:
            painter: QPainter
            option: QStyleOptionViewItem
            index: current index

        Returns: None

        """
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = option.rect
        is_selected = option.state & QStyle.StateFlag.State_Selected
        is_hovered = option.state & QStyle.StateFlag.State_MouseOver

        bg_color = (
            QColor("#de841a")
            if is_selected
            else (QColor("#989898") if is_hovered else QColor("#222222"))
        )
        painter.fillRect(rect, bg_color)

        name = index.data(DockListModel.NameRole)
        node_type = index.data(DockListModel.NodeTypeRole)
        tags = ", ".join(index.data(DockListModel.TagsRole))
        backdrops = index.data(DockListModel.BackdropsRole)
        linked_count = index.data(DockListModel.LinkedCountRole)

        painter.setPen(QColor("#ffffff"))
        painter.drawText(
            rect.adjusted(10, 6, -80, -20),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            name,
        )

        painter.setPen(QColor("#888888"))
        font = painter.font()
        font.setPointSize(8)
        painter.setFont(font)
        subtitle = f"{node_type} • {tags}" if tags else node_type
        painter.drawText(
            rect.adjusted(10, 22, -80, -4 if not backdrops else -16),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            subtitle,
        )

        if backdrops:
            painter.setPen(QColor("#de841a"))
            font.setItalic(True)
            painter.setFont(font)
            painter.drawText(
                rect.adjusted(10, 38, -80, -2),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                "⌂ " + ", ".join(backdrops),
            )
            font.setItalic(False)
            painter.setFont(font)

        badge_text = f"{linked_count} linked"
        badge_rect = QRect(rect.right() - 75, rect.top() + 12, 65, 20)
        painter.setBrush(QColor("#141414"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(badge_rect, 10, 10)

        painter.setPen(QColor("#aaaaaa"))
        painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, badge_text)

        painter.restore()


class PlugUI(QWidget):
    """
    plug search UI
    """

    dock_selected = Signal(object)
    tag_filter_changed = Signal(str)
    backdrop_filter_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout_main = QVBoxLayout(self)
        header = QLabel("Select a Dock")
        header.setAlignment(Qt.AlignmentFlag.AlignLeft)

        font = QFont()
        font.setPointSize(9)
        font.setBold(True)
        header.setFont(font)

        self._layout_header = QHBoxLayout()
        self._layout_header.addWidget(header)

        self._layout_main.addLayout(self._layout_header)

        self._layout_filter = QHBoxLayout()

        self._search = QLineEdit(self)
        self._search.setPlaceholderText("Search")
        self.btn_refresh = QPushButton("Refresh")

        self._layout_filter.addWidget(self._search)
        self._layout_filter.addWidget(self.btn_refresh)
        self._layout_main.addLayout(self._layout_filter)

        self._layout_backdrop = QHBoxLayout()
        backdrop_label = QLabel("Backdrop:")
        backdrop_label.setStyleSheet("color: #888888;")
        self.cmb_backdrop = QComboBox()
        self._layout_backdrop.addWidget(backdrop_label)
        self._layout_backdrop.addWidget(self.cmb_backdrop, 1)
        self._layout_main.addLayout(self._layout_backdrop)

        self.tag_scroll = QScrollArea()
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
        self.tag_scroll.setFixedHeight(50)

        self._layout_tags = QHBoxLayout(tag_widget)
        self._layout_main.addWidget(self.tag_scroll)

        self.list_view = QListView()
        self.list_view.setItemDelegate(DockDelegate(self))
        self.list_view.setUniformItemSizes(False)
        self._layout_main.addWidget(self.list_view)

        self._set_properties()
        self._set_stylesheet()
        self._search.textChanged.connect(self.on_search_text_changed)
        self.list_view.doubleClicked.connect(self.on_item_selected)
        self.cmb_backdrop.currentTextChanged.connect(self.on_backdrop_changed)

        self.tag_buttons = []

    def _set_properties(self) -> None:
        """
        set ui properties
        Returns: None

        """
        self._search.setPlaceholderText(
            "Search dock title, type #tag or @backdrop ..."
        )
        self._layout_tags.setContentsMargins(0, 0, 0, 0)
        self._layout_filter.setContentsMargins(0, 0, 0, 0)
        self._layout_backdrop.setContentsMargins(0, 4, 0, 4)
        self._layout_main.setSpacing(0)
        self._layout_header.setContentsMargins(0, 0, 0, 10)
        self._search.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def _set_stylesheet(self) -> None:
        """
        set stylesheet for dialog and listview
        Returns: None

        """
        self.setStyleSheet(
            "QDialog{border: 1px solid #ffffff;border-radius: 5px;} "
            "QListView {background-color: #1e1e1e; border: 1px solid #2a2a2a;"
            "border-radius: 6px;outline: none;}"
        )

    def load_data(self, docks, tags=None, backdrops=None):
        """
        populate dock, tags and backdrop data
        Args:
            docks: docks
            tags: tags
            backdrops: backdrop

        Returns:

        """
        self._set_model(docks)
        self.set_tags(tags if tags is not None else sorted({tag for dock in docks for tag in dock.tags}))
        self.set_backdrops(
            backdrops if backdrops is not None else sorted(
                {bd for dock in docks for bd in
                 [bds.strip() for bds in (dock.backdrop or "").split(",") if bds.strip()]})
        )

    def set_docks(self, docks: Dock) -> None:
        """
        add docks to the model.
        Args:
            docks:  Docks

        Returns: None

        """
        self._base_model.add_docks(docks)

    def set_tags(self, tags) -> None:
        """
        load and add tags button
        Args:
            tags: tags

        Returns: None

        """
        for btn in self.tag_buttons:
            btn.setParent(None)
        self.tag_buttons = []

        unique_tags = [ALL_FILTER] + list(tags)

        for tag in unique_tags:
            btn = QPushButton(tag)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._set_tag_stylesheet(btn)
            btn.clicked.connect(lambda checked=False, t=tag: self.filter_by_tag(t))
            self._layout_tags.addWidget(btn)
            self.tag_buttons.append(btn)

        self.tag_buttons[0].setChecked(True)

    @staticmethod
    def _set_tag_stylesheet(btn) -> None:
        """
        add stylesheet for the tags
        Args:
            btn: btn to add style

        Returns: NOne

        """
        btn.setStyleSheet("""
            QPushButton {
                background-color: #434343;
                color: #888888;
                border-radius: 10px;
                padding: 3px 10px;
                border: 1px solid transparent;
            }
            QPushButton:hover { color: #ffffff; }
            QPushButton:checked {
                background-color: #de841a;
                color: #ffffff;
            }
        """)

    def set_backdrops(self, backdrops):
        self.cmb_backdrop.blockSignals(True)
        self.cmb_backdrop.clear()
        self.cmb_backdrop.addItem(ALL_FILTER)
        self.cmb_backdrop.addItems(list(backdrops))
        self.cmb_backdrop.blockSignals(False)
        has_backdrops = bool(backdrops)
        self.cmb_backdrop.setEnabled(has_backdrops)

    def _set_model(self, data):
        self._base_model = DockListModel(data, parent=self)
        self._proxy_model = DockFilterProxyModel(self)
        self._proxy_model.setSourceModel(self._base_model)
        self.list_view.setModel(self._proxy_model)

    def filter_by_tag(self, selected_tag: str):
        for btn in self.tag_buttons:
            btn.setChecked(btn.text() == selected_tag)

        self._proxy_model.set_active_tag(selected_tag)

        if selected_tag != ALL_FILTER:
            self.cmb_backdrop.blockSignals(True)
            self.cmb_backdrop.setCurrentIndex(0)
            self.cmb_backdrop.blockSignals(False)

        self.tag_filter_changed.emit(selected_tag)

    def on_backdrop_changed(self, selected_backdrop: str):
        if selected_backdrop and selected_backdrop != ALL_FILTER:
            self.filter_by_tag(ALL_FILTER)
        self.backdrop_filter_changed.emit(selected_backdrop)

    def on_search_text_changed(self, text: str):
        self._proxy_model.set_search_text(text)

    def on_item_selected(self, index):
        self.dock_selected.emit(index.data(DockListModel.DockNodeRole))

    def showEvent(self, event):
        super().showEvent(event)
        self._search.setFocus()
