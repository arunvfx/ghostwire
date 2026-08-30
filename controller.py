"""
module: controller.py

description:

"""

# -----------------------------------------------------------
# Built-in modules
# -----------------------------------------------------------
from __future__ import annotations

import actions
from constants import Identifier
# -----------------------------------------------------------
# internal modules
# -----------------------------------------------------------
from ui import main_ui


# -----------------------------------------------------------
# Third-party modules
# -----------------------------------------------------------


class DPController:
    """
    DockPlug controller
    """

    def __init__(self, view: main_ui.DockAndPlug) -> None:
        """
        initializer
        Args:
        view: None
        """
        self.view = view
        self.slots()

    def startup(self) -> None:
        """
        execute on startup
        Returns: None

        """

        selected_nodes = actions.get_selected_nodes()

        if selected_nodes:
            selected_node = selected_nodes[0]

            if actions.is_plug_node(selected_node) or actions.is_dock_node(
                    selected_node
            ):
                self.view.set_mode(Identifier.HELPER.value)

            else:
                self.view.set_mode(Identifier.DOCK.value)
                self.view.dock.btn_dot.setChecked(True)
                self.view.dock.line_edit_title.setText(
                    actions.get_read_name() or selected_node.name()
                )
                self.view.dock.line_edit_tags.setText(
                    actions.tag_by_class(selected_node.Class())
                )

        else:
            self.view.set_mode(Identifier.PLUG.value)
            self.view.plug.load_data(actions.all_docks())

            self.view.plug.dock_selected.connect(self._on_create_plug)

        self.view.show()

    def slots(self):
        self.view.dock.btn_create_dock.clicked.connect(self._on_create_dock)
        self.view.dock.btn_create_dock_plug.clicked.connect(
            self._on_create_dock_and_plug
        )
        self.view.plug.tag_filter_changed.connect(self._on_tag_filter_changed)
        self.view.plug.backdrop_filter_changed.connect(self._on_backdrop_filter_changed)

        self.view.plug.btn_refresh.clicked.connect(actions.rebuild_dock_cache)
        self.view.helper.btn_connect_siblings_by_name.clicked.connect(
            self._on_connect_siblings_by_dock_name
        )
        self.view.helper.btn_connect_all_by_name.clicked.connect(
            self._on_connect_all_by_dock_name
        )
        self.view.helper.btn_connect_by_node_name.clicked.connect(
            self._on_connect_by_node_name
        )
        self.view.helper.btn_convert_to_dot.clicked.connect(self._on_convert_to_dot)
        self.view.helper.btn_convert_all_to_dot.clicked.connect(
            self._on_convert_all_to_dot
        )
        self.view.helper.btn_remove_dock.clicked.connect(self._on_btn_remove_dock)

    def _on_create_dock(self):
        actions.create_dock(
            self.view.dock.line_edit_title.text(),
            self.view.dock.line_edit_tags.text(),
            self.view.dock.btn_group.checkedId(),
        )
        self.view.close()

    def _on_create_dock_and_plug(self):
        actions.create_dock_and_plug(
            self.view.dock.line_edit_title.text(),
            self.view.dock.line_edit_tags.text(),
            self.view.dock.btn_group.checkedId(),
        )
        self.view.close()

    def _on_create_plug(self, dock_node):
        actions.create_plug(dock_node)
        self.view.close()

    def _on_connect_siblings_by_dock_name(self):
        actions.connect_siblings_by_dock_name()
        self.view.close()

    def _on_connect_all_by_dock_name(self):
        actions.connect_all_by_dock_name()
        self.view.close()

    def _on_tag_filter_changed(self, tag_to_filter: str) -> None:
        self.view.plug.set_docks(actions.all_docks(tag=tag_to_filter))

    def _on_backdrop_filter_changed(self, backdrop_filter: str) -> None:
        self.view.plug.set_docks(actions.all_docks(backdrop=backdrop_filter))

    def _on_connect_by_node_name(self):
        actions.connect_by_node_name()
        self.view.close()

    def _on_convert_to_dot(self):
        actions.convert_to_dot()
        self.view.close()

    def _on_convert_all_to_dot(self):
        actions.convert_all_to_dot()
        self.view.close()

    def _on_btn_remove_dock(self):
        actions.remove_dock()
        self.view.close()
