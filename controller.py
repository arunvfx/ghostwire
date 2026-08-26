from __future__ import annotations

from typing import TYPE_CHECKING

from actions import model
from constants import Identifier

if TYPE_CHECKING:
    from .ui import main_ui


class DPController:
    def __init__(self, view: main_ui.DockAndPlug):
        self.view = view
        self.actions = model
        self.slots()

    def startup(self):

        selected_node = self.actions.get_selected_node()
        if selected_node:
            if self.actions.is_dock_active(selected_node):
                self.view.set_mode(Identifier.PLUG.value)
            else:
                self.view.set_mode(Identifier.DOCK.value)
                self.view.dock.btn_dot.setChecked(True)
                self.view.dock.line_edit_title.setText(selected_node.name())
                self.view.dock.line_edit_tags.setText(
                    model.tag_by_class(selected_node.Class())
                )

        else:
            self.view.set_mode(Identifier.PLUG.value)

        self.view.show()

    def slots(self):
        self.view.dock.btn_create_dock.clicked.connect(self._on_create_dock)
        self.view.dock.btn_create_dock_plug.clicked.connect(
            self._on_create_dock_and_plug
        )

    def _on_create_dock(self):
        self.actions.create_dock(
            self.view.dock.line_edit_title.text(),
            self.view.dock.line_edit_tags.text(),
            self.view.dock.btn_group.checkedId(),
        )
        self.view.close()

    def _on_create_dock_and_plug(self):
        self.actions.create_dock_and_plug(
            self.view.dock.line_edit_title.text(),
            self.view.dock.line_edit_tags.text(),
            self.view.dock.btn_group.checkedId(),
        )
