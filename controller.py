from __future__ import annotations

from typing import TYPE_CHECKING

from actions import dock_actions, plug_actions
from constants import Identifier

if TYPE_CHECKING:
    from .ui import main_ui


class DPController:
    def __init__(self, view: main_ui.DockAndPlug):
        self.view = view
        self.dock_actions = dock_actions
        self.plug_actions = plug_actions
        self.slots()

    def startup(self):

        selected_node = self.dock_actions.get_selected_node()
        if selected_node:
            if self.dock_actions.is_dock_active(selected_node):
                self.view.set_mode(Identifier.PLUG.value)
            else:
                self.view.set_mode(Identifier.DOCK.value)

        else:
            self.view.set_mode(Identifier.PLUG.value)

        self.view.show()

    def slots(self):
        self.view.dock.btn_create_dock.clicked.connect(self.dock_actions.create_dock)
