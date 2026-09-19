"""
module: controller.py

description:

"""

# -----------------------------------------------------------
# Built-in modules
# -----------------------------------------------------------
from __future__ import annotations

# -----------------------------------------------------------
# internal modules
# -----------------------------------------------------------
import actions
from constants import Identifier
from ui import main_ui


# -----------------------------------------------------------
# Third-party modules
# -----------------------------------------------------------


class GhostwireWireController:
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
            selected_node = selected_nodes[-1]

            if actions.is_plug_node(selected_node) or actions.is_dock_node(
                    selected_node
            ):
                docks, plugs = actions.segregate_selection(selected_nodes)
                self.view.set_mode(Identifier.HELPER.value)
                self.view.helper.update_ui(
                    has_plug_and_dock=bool(docks) and bool(plugs)
                )

            else:
                self.view.set_mode(Identifier.DOCK.value)
                self.view.dock.btn_dot.setChecked(True)
                self.view.dock.line_edit_title.setText(
                    actions.get_read_name() or selected_node.name()
                )
                self.view.dock.line_edit_tags.setText(
                    actions.get_tag_by_class(selected_node.Class())
                )

        else:
            self.view.set_mode(Identifier.PLUG.value)
            self.view.plug.load_data(actions.get_all_docks())

            self.view.plug.dock_selected.connect(self._on_create_plug)

        self.view.exec()

    def slots(self):
        self.view.dock.btn_create_dock.clicked.connect(self._on_create_dock)
        self.view.dock.btn_create_dock_plug.clicked.connect(
            self._on_create_dock_and_plug
        )
        self.view.plug.btn_refresh.clicked.connect(self._on_refresh_docks)
        self.view.plug.tag_filter_changed.connect(self._on_tag_filter_changed)
        self.view.plug.backdrop_filter_changed.connect(self._on_backdrop_filter_changed)

        self.view.helper.btn_connect_siblings_by_name.clicked.connect(
            self._on_connect_siblings_by_dock_name
        )
        self.view.helper.btn_connect_all_by_name.clicked.connect(
            self._on_connect_all_by_dock_name
        )
        self.view.helper.btn_connect_by_node_name.clicked.connect(
            self._on_connect_by_node_name
        )
        self.view.helper.btn_redirect_plug_to_dock.clicked.connect(self._on_redirect_plug_to_dock)
        self.view.helper.btn_redirect_plug_grp.clicked.connect(self._on_redirect_plug_grp)
        self.view.helper.btn_plug_select_similar.clicked.connect(self._on_select_similar)
        self.view.helper.btn_plug_zoom_to_sibling.clicked.connect(self._on_zoom_to_siblings)
        self.view.helper.btn_zoom_toggle_dock_plug.clicked.connect(self._on_zoom_toggle_dock_plug)
        self.view.helper.btn_duplicate_plug.clicked.connect(self._on_duplicate_plug)
        self.view.helper.btn_convert_to_dot.clicked.connect(self._on_convert_to_dot)
        self.view.helper.btn_convert_all_to_dot.clicked.connect(
            self._on_convert_all_to_dot
        )
        self.view.helper.btn_remove_dock.clicked.connect(self._on_btn_remove_dock)
        self.view.helper.btn_refresh_backdrops.clicked.connect(self._on_refresh_backdrop)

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

    def _on_refresh_docks(self):
        actions.rebuild_dock_cache()
        self.view.plug.load_data(actions.get_all_docks())

    def _on_connect_siblings_by_dock_name(self):
        actions.connect_siblings_by_dock_name()
        self.view.close()

    def _on_connect_all_by_dock_name(self):
        actions.connect_all_by_dock_name()
        self.view.close()

    def _on_tag_filter_changed(self, tag_to_filter: str) -> None:
        self.view.plug.set_docks(actions.get_all_docks(tag=tag_to_filter))

    def _on_backdrop_filter_changed(self, backdrop_filter: str) -> None:
        self.view.plug.set_docks(actions.get_all_docks(backdrop=backdrop_filter))

    def _on_connect_by_node_name(self):
        actions.connect_by_node_name()
        self.view.close()

    def _on_redirect_plug_to_dock(self):
        actions.redirect_plug_to_dock()
        self.view.close()

    def _on_redirect_plug_grp(self):
        actions.redirect_plug_grp_to_dock()
        self.view.close()

    def _on_select_similar(self):
        actions.select_similar()
        self.view.close()

    def _on_zoom_to_siblings(self):
        actions.zoom_to_sibling()
        self.view.close()

    def _on_zoom_toggle_dock_plug(self):
        actions.zoom_toggle_dock_plug()
        self.view.close()

    def _on_duplicate_plug(self):
        actions.duplicate_plug()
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

    def _on_refresh_backdrop(self):
        actions.refresh_all_backdrops()
        if self.view.current_mode == Identifier.PLUG.value:
            self.view.plug.load_data(actions.get_all_docks())
