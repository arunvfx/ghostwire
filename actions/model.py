from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from functools import lru_cache

import nuke
from PySide6.QtCore import QTimer

import constants

lock_callback = False

if "docks_cache" not in globals():
    docks_cache = {}


@dataclass(kw_only=True)
class Dock:
    dock_id: str
    dock_name: str
    backdrop: str
    node_type: str
    color: int = 0
    tags: list = field(default_factory=list)
    linked_count: int = 0
    node: nuke.Node = None


def rebuild_dock_cache() -> None:
    """Rebuilds the global dock cache from scratch."""
    global docks_cache
    new_cache = {}

    for node in nuke.allNodes():
        identifier = node.knob("identifier")
        if identifier and identifier.value() == constants.Identifier.DOCK:
            did_knob = node.knob("dock_id")
            if did_knob and did_knob.value():
                new_cache[did_knob.value()] = node

    docks_cache = new_cache


def is_node_valid(node: nuke.Node) -> bool:
    """Safely checks if a Nuke node C++ object is still valid and alive in the DAG."""
    if not node:
        return False
    try:
        # Accessing node.name() raises RuntimeError if the C++ object was deleted
        name = node.name()
        # Verify the node in the DAG matches the object reference
        return nuke.toNode(name) == node
    except RuntimeError:
        return False


def find_dock_by_id(dock_id: str) -> Dock | None:
    """Fast O(1) dock lookup with automatic cache invalidation and rebuild."""

    node = docks_cache.get(dock_id)

    # 1. Fast path: Node exists in cache and is alive
    if is_node_valid(node):
        return _node_to_dock(node)

    # 2. Cache miss or stale reference: Rebuild cache once and retry
    rebuild_dock_cache()

    node = docks_cache.get(dock_id)
    if is_node_valid(node):
        return _node_to_dock(node)

    return None


def _node_to_dock(node: nuke.Node) -> Dock:
    """Safely extracts knob values from a Nuke node into a Dock instance."""
    # Process comma-separated tags safely
    tags_val = node["tags"].value() if "tags" in node.knobs() else ""
    tags = [tag.strip() for tag in tags_val.split(",") if tag.strip()]

    return Dock(
        dock_id=node["dock_id"].value() if "dock_id" in node.knobs() else "",
        dock_name=node["dock_name"].value() if "dock_name" in node.knobs() else "",
        node_type=node["node_type"].value() if "node_type" in node.knobs() else "",
        tags=tags,
        backdrop=node["backdrop_name"].value()
        if "backdrop_name" in node.knobs()
        else "",
        color=node["color"].value() if "color" in node.knobs() else 0,
        linked_count=node["linked_count"].value()
        if "linked_count" in node.knobs()
        else 0,
        node=node,
    )


@lru_cache(28)
def default_tags() -> dict[str, list[str]]:
    def get_menu_classes(menu, path="", result={}):
        """Recursively collect {full_menu_path: node_class} from a menu"""
        for item in menu.items():
            full_path = f"{path}/{item.name()}"
            tag = full_path.split("/")[1]
            if isinstance(item, nuke.Menu):
                result.setdefault(tag, set())
                get_menu_classes(item, full_path, result)
            else:
                result[tag].add(item.name().lower())

        return result

    nodes_menu = nuke.menu("Nodes")
    return get_menu_classes(nodes_menu)


def tag_by_class(node_class: str) -> str | None:
    pattern = re.compile(r"^[A-Za-z]+\d$")
    if re.match(pattern, node_class):
        node_class = node_class[:-1]

    node_class = node_class.lower()
    for category, nodes in default_tags().items():
        if node_class in nodes:
            return category


def get_selected_node():
    return nuke.selectedNodes()


def _create_dot_node(node: nuke.Node, ypos: int = 100) -> nuke.Node:
    # dot_node = nuke.nodes.Dot(
    #     # xpos=node.xpos() + node.screenWidth() / 2,
    #     # ypos=node.ypos() + ypos,
    #     inputs=[node],
    #     tile_color=node["tile_color"].value() or nuke.defaultNodeColor(node.Class()),
    #     note_font_size=16,
    # )

    dot_node = nuke.createNode("Dot", inpanel=False)
    dot_node.setInput(0, node)
    dot_node["tile_color"].setValue(
        node["tile_color"].value() or nuke.defaultNodeColor(node.Class())
    )
    dot_node["note_font_size"].setValue(16)

    for knob in dot_node.allKnobs():
        knob.setFlag(0x0000000000000400)

    # dot_node["xpos"].setValue(dot_node.xpos() - int(dot_node.screenWidth() / 2))

    return dot_node


def create_dock(title: str, tag: str, id_checked: int = 1):
    selected_nodes = get_selected_node()
    if not selected_nodes:
        nuke.message("Select the node to dock!")
        return None
    selected_node = selected_nodes[-1]
    node_name = selected_node.name()
    dock_exists, dock_node = is_dock_exists(node_name)
    if dock_exists:
        nuke.message(f'Dock already exists with the name: "{node_name}"')
        return dock_node

    tile_color = str(
        selected_node["tile_color"].value()
        or nuke.defaultNodeColor(selected_node.Class())
    )

    if is_dock_active(selected_node):
        return selected_node

    active_node = selected_node
    if id_checked == 2:
        active_node = _create_dot_node(selected_node)
        active_node["autolabel"].setValue("nuke.thisNode().input(0).name()")
        # active_node.setXYpos(
        #     selected_node.xpos()
        #     + int(selected_node.screenWidth() / 2 - active_node.screenWidth() / 2),
        #     selected_node.ypos() + 100,
        # )

    knobs_to_add(active_node)

    set_dock_knob(
        active_node,
        title,
        tag,
        selected_node.Class(),
        tile_color=tile_color,
    )

    return active_node


def create_plug_from_dock_node(dock_node: nuke.Node):
    if not dock_node:
        return None

    dot_node = _create_dot_node(dock_node)
    knobs_to_add(dot_node)
    for knob_name in constants.DEFAULT_KNOBS_TO_ADD:
        if knob_name == "identifier":
            dot_node[knob_name].setValue(constants.Identifier.PLUG)
            continue
        dot_node[knob_name].setValue(dock_node[knob_name].value())

    dot_node["onCreate"].setValue("from actions import model;model.on_create_plug()")
    dot_node["onDestroy"].setValue("from actions import model;model.on_destroy_plug()")
    dot_node["autolabel"].setValue("nuke.thisNode().knob('dock_name').value()")
    dot_node["hide_input"].setValue(True)
    dot_node["knobChanged"].setValue(
        "from actions import model;model.on_plug_knob_changed()"
    )
    dock_node["linked_count"].setValue(dock_node["linked_count"].value() + 1)
    return dot_node


def create_dock_and_plug(title: str, tag: str, id_checked: int = 1):
    dock_node = create_dock(title, tag, id_checked)
    if dock_node:
        plug_node = create_plug_from_dock_node(dock_node)


def knobs_to_add(node: nuke.Node) -> None:
    tab = nuke.Tab_Knob("ghostwire", "GhostWire")
    node.addKnob(tab)

    for knob_name, label in constants.DEFAULT_KNOBS_TO_ADD.items():
        if knob_name == "linked_count":
            knob = nuke.Int_Knob(knob_name, label)
        else:
            knob = nuke.String_Knob(knob_name, label)
        node.addKnob(knob)


def all_docks():
    for node in nuke.allNodes():
        identifier = node.knob("identifier")
        dock_name = node.knob("dock_name")
        if not bool(identifier and dock_name):
            continue

        if identifier.value() != constants.Identifier.DOCK:
            continue

        dock = Dock(
            dock_id=node["dock_id"].value(),
            dock_name=node["dock_name"].value(),
            node_type=node["node_type"].value(),
            tags=list(map(str.strip, node["tags"].value().split(","))),
            backdrop=node["backdrop_name"].value(),
            color=node["color"].value(),
            linked_count=node["linked_count"].value(),
            node=node,
        )

        yield dock


def is_dock_exists(node_name: str):
    rebuild_dock_cache()
    for dock_id, node in docks_cache.items():
        if node["dock_name"].value() == node_name:
            return True, node

    return False, None


def is_dock_active(node):
    return bool(
        node.knob("identifier")
        and node.knob("identifier").value() == constants.Identifier.DOCK
    )


def is_plug_active(node):
    return bool(
        node.knob("identifier")
        and node.knob("identifier").value() == constants.Identifier.PLUG
    )


def autolabel():
    return """
node = nuke.thisNode()
if node and node.input(0):
    node.input(0).knob('dock_name').value()
"""


def set_dock_knob(
        node: nuke.Node,
        title: str,
        tag: str,
        node_type: str,
        backdrop: str = "",
        tile_color: str = "0",
) -> None:
    node["dock_id"].setValue(uuid.uuid4().hex)
    node["identifier"].setValue(constants.Identifier.DOCK.value)
    node["dock_name"].setValue(title)
    node["tags"].setValue(tag)
    node["node_type"].setValue(node_type)
    node["backdrop_name"].setValue(backdrop)
    node["color"].setValue(tile_color)
    node["knobChanged"].setValue(
        "from actions import model;model.on_dock_knob_changed()"
    )

    for key in constants.DEFAULT_KNOBS_TO_ADD:
        node[key].setEnabled(False)


def on_create_plug():
    global lock_callback

    lock_callback = True
    try:
        node = nuke.thisNode()

        dock = find_dock_by_id(node["dock_id"].value())
        if dock:
            # node["autolabel"].setValue(
            #     "nuke.thisNode().input(0).knob('dock_name').value() if (nuke.thisNode().input(0) and nuke.thisNode().input(0).knob('dock_name')) else nuke.thisNode().name()")
            QTimer.singleShot(1, lambda: node.setInput(0, dock.node))

    except Exception:
        print("Failed to create plug!")

    finally:
        lock_callback = False


def on_destroy_plug():
    global lock_callback

    lock_callback = True
    try:
        in_node = nuke.thisNode().input(0)
        if in_node and in_node.knob("linked_count"):
            in_node["linked_count"].setValue(in_node["linked_count"].value() - 1)
    except Exception:
        print("Failed to destroy plug!")
    finally:
        lock_callback = False


def on_plug_knob_changed():
    if not nuke.GUI:
        return

    global lock_callback
    if lock_callback:
        return

    knob = nuke.thisKnob()
    knob_name = knob.name()

    if knob_name in ("xpos", "ypos", "selected"):
        return
    print("plug_knob_changed")

    try:
        lock_callback = True
        node = nuke.thisNode()

        if knob_name == "showPanel":
            knob_plug_name = node["dock_name"]
            in_node = node.input(0)
            if not in_node or not in_node.knob("dock_name"):
                return
            in_node_name = in_node["dock_name"].value()
            if knob_plug_name.value() != in_node_name:
                knob_plug_name.setValue(in_node_name)

            return

        if knob_name == "tile_color":
            color = node["tile_color"].value() or nuke.defaultNodeColor(node.Class())
            node["color"].setValue(str(color))
            return

        if knob_name in (
                "inputChanged",
                "dock_id",
        ):
            in_node = node.input(0)
            if not in_node:
                dock = find_dock_by_id(node["dock_id"].value())
                if not dock:
                    return
                in_node = dock.node
                node.setInput(0, in_node)
            if in_node:
                if node["tile_color"].value() != in_node["tile_color"].value():
                    color = in_node["color"].value() or nuke.defaultNodeColor(
                        in_node.Class()
                    )
                    node["tile_color"].setValue(int(color))
                    node["color"].setValue(str(color) or "0")

                if node["dock_name"].value() != in_node["dock_name"].value():
                    node["dock_name"].setValue(in_node["dock_name"].value())

    except Exception:
        print("Failed to do knob_change")

    finally:
        lock_callback = False


def on_dock_knob_changed():
    if not nuke.GUI:
        return

    global lock_callback
    if lock_callback:
        return

    knob = nuke.thisKnob()
    knob_name = knob.name()
    if knob_name in ("xpos", "ypos", "selected"):
        return
    node = nuke.thisNode()

    try:
        lock_callback = True
        is_dock_dot = node.Class() == "Dot"

        if knob_name == "showPanel":
            knob_dock_name = node["dock_name"]
            in_node = node.input(0)
            if not in_node:
                return
            in_node_name = in_node.name()
            if knob_dock_name.value() != in_node_name:
                knob_dock_name.setValue(in_node_name)

            return

        if knob_name == "name":
            node["dock_name"].setValue(node.name())
        if knob_name == "tile_color":
            color = node["tile_color"].value() or nuke.defaultNodeColor(node.Class())
            node["color"].setValue(str(color))
            return

        if is_dock_dot:
            in_node = node.input(0)
            color = in_node["tile_color"].value() or nuke.defaultNodeColor(
                in_node.Class()
            )
            node["tile_color"].setValue(color)
            node["color"].setValue(str(color) or "0")
            node["dock_name"].setValue(in_node.name())
    except Exception:
        print("Failed to do knob_change")

    finally:
        lock_callback = False
