# -----------------------------------------------------------
# Built-in modules
# -----------------------------------------------------------
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Tuple, Set, Optional

# -----------------------------------------------------------
# Third-party modules
# -----------------------------------------------------------
import nuke
from PySide6.QtCore import QTimer

# -----------------------------------------------------------
# internal modules
# -----------------------------------------------------------
from constants import (
    DEFAULT_KNOBS_TO_ADD,
    DOT_DEFAULT_KNOBS,
    DOT_FONT_SIZE,
    EXCLUDED_NODES,
    READ_NODES,
    Identifier,
    BACKDROP_LABEL_MAX_LENGTH, ALL_FILTER
)

#  ------------ GLOBAL VARIABLES ------------------------------------------------------------

lock_callbacks = False

# dock_id -> dock_node
if "docks_cache" not in globals():
    docks_cache: Dict[str, nuke.Node] = {}

# dock_id -> {plug_nodes}
if 'plug_index' not in globals():
    plug_index: Dict[str, Set[nuke.Node]] = {}

# tag -> {dock_id}
if 'tag_index' not in globals():
    tag_index: Dict[str, Set[str]] = {}

# backdrop_label -> {dock_id}
if 'backdrop_index' not in globals():
    backdrop_index: Dict[str, Set[str]] = {}

# dock_name -> dock_id
if 'name_index' not in globals():
    name_index: Dict[str, str] = {}

# invalidated on any tag change
if '_all_tags_cache' not in globals():
    _all_tags_cache: Optional[List[str]] = None

# invalidated on any backdrop change
if '_all_backdrops_cache' not in globals():
    _all_backdrops_cache: Optional[List[str]] = None

# dock_id -> last indexed tags
if '_dock_tag_snapshot' not in globals():
    _dock_tag_snapshot: Dict[str, Set[str]] = {}

# dock_id -> lasty indexed backdrops
if '_dock_backdrop_snapshot' not in globals():
    _dock_backdrop_snapshot: Dict[str, Set[str]] = {}


def _root_key() -> str:
    """
    to identify the nuke session

    Returns: nuke root id or 'root'

    """
    try:
        return str(id(nuke.root()))
    except Exception:
        return 'root'


def _rid(value: str) -> str:
    """
    to prevent  dictionary  collision when multiple nuke scripts  are open simultaneously.

    Args:
        value: dock_name

    Returns: "{"root_id": dock_name}"

    """
    return f"{_root_key()}:{value}"


def _ensure_unique_dock_name(node: nuke.Node) -> None:
    knobs = node.knobs()
    if 'dock_name' not in knobs or 'dock_id' not in knobs:
        return

    dock_name = node['dock_name'].value()

    if not dock_name:
        return

    dock_id = node['dock_id'].value()
    existing_id = name_index.get(_rid(dock_name))

    if not existing_id or existing_id == dock_id:
        return

    suffix = 2
    candidate = f"{dock_name} ({suffix})"
    while name_index.get(_rid(candidate)) not in (None, dock_id):
        suffix += 1
        candidate = f"{dock_name} ({suffix})"

    node["dock_name"].setValue(candidate)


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


#  ------------ TAGS / BACKDROP INDEXING ------------------------------------------------------------

def _split_tags(value: str) -> List[str]:
    """
    split the tags by comma separated.
    Args:
        value: tag

    Returns: list of tags.

    """
    return [tag.strip() for tag in value.split(",") if tag.strip()]


def _index_dock(dock_id: str, node: nuke.Node) -> None:
    global _all_backdrops_cache, _all_tags_cache

    knobs = node.knobs()

    tags = set(_split_tags(node['tags'].value())) if 'tags' in knobs else set()
    backdrops = set(_split_tags(node['backdrop_name'].value())) if 'backdrop_name' in knobs else set()

    key_dock_id = _rid(dock_id)
    print('KEY DOICK ID: ', key_dock_id)

    for tag in tags:
        tag_index.setdefault(tag.lower(), set()).add(key_dock_id)

    for backdrop in backdrops:
        backdrop_index.setdefault(backdrop.lower(), set()).add(key_dock_id)

    if 'dock_name' in knobs:
        name_index[_rid(node['dock_name'].value())] = dock_id

    _dock_tag_snapshot[key_dock_id] = tags
    _dock_backdrop_snapshot[key_dock_id] = backdrops

    if tags:
        _all_tags_cache = None

    if backdrops:
        _all_backdrops_cache = None


def _unindex_dock(dock_id: str) -> None:
    global _all_backdrops_cache, _all_tags_cache

    old_tags = _dock_tag_snapshot.pop(_rid(dock_id), set())
    old_backdrops = _dock_backdrop_snapshot.pop(_rid(dock_id), set())

    for tag in old_tags:
        tag = tag.lower()
        bucket = tag_index.get(tag)
        if bucket:
            bucket.discard(_rid(dock_id))
            if not bucket:
                del tag_index[tag]

    for backdrop in old_backdrops:
        bucket = backdrop_index.get(backdrop)
        if bucket:
            bucket.discard(_rid(dock_id))
            if not bucket:
                del backdrop_index[backdrop]

    for name, d_id in list(name_index.items()):
        if d_id == dock_id:
            del name_index[name]

    if old_tags:
        _all_tags_cache = None

    if old_backdrops:
        _all_backdrops_cache = None


def all_tags() -> List[str] | None:
    """
    return all tags.
    Returns: list of tags

    """
    global _all_tags_cache

    if not docks_cache:
        rebuild_dock_cache()

    if _all_tags_cache is None:
        _all_tags_cache = sorted(tag_index.keys())

    return _all_tags_cache


def all_backdrops() -> List[str] | None:
    """
    all backdrops
    Returns: list of backdrops

    """
    global _all_backdrops_cache

    if not docks_cache:
        rebuild_dock_cache()

    if _all_backdrops_cache is None:
        _all_backdrops_cache = sorted(backdrop_index.keys())

    return _all_backdrops_cache


def find_backdrop_for_node(node: nuke.Node) -> List[str]:
    """
    fnd the backdrop nodes having label which are under the dock node creation.
    Args:
        node: selected node

    Returns: list of backdrops with labels under node.

    """
    try:
        x, y = node.xpos(), node.ypos()
        w, h = node.screenWidth(), node.screenHeight()
    except ValueError:
        return []

    labels: List[str] = []

    for backdrop in nuke.allNodes("BackdropNode"):
        try:
            bx = int(backdrop.xpos())
            by = int(backdrop.ypos())
            br = bx + int(backdrop["bdwidth"].value())
            bt = by + int(backdrop["bdheight"].value())

            if not (x >= bx and (x + w) <= br and y >= by and (y + h) <= bt):
                continue

            label = backdrop["label"].value()
            if not label:
                continue

            label = label.split("\n")[0].strip()
            label = re.sub(r"<[^<>]*>", "", label)
            label = re.sub(r"\s+", " ", label).strip()

            if label and len(label) <= BACKDROP_LABEL_MAX_LENGTH:
                labels.append(label)
        except (ValueError, TypeError, KeyError):
            continue

    return labels


def refresh_dock_backdrops(node: nuke.Node) -> None:
    if 'backdrop_name' not in node.knobs() or 'dock_id' not in node.knobs():
        return

    labels = find_backdrop_for_node(node)
    node['backdrop_name'].setValue(', '.join(labels))
    _index_dock(node['dock_id'].value(), node)


def refresh_all_backdrops() -> None:
    for node in list(docks_cache.values()):
        if _is_node_valid(node):
            refresh_dock_backdrops(node)


def rebuild_dock_cache() -> None:
    """
    rebuild the global docks cache.
    Returns: None

    """
    global docks_cache, tag_index, backdrop_index, name_index
    global _dock_tag_snapshot, _dock_backdrop_snapshot
    global _all_tags_cache, _all_backdrops_cache

    new_cache: Dict[str, nuke.Node] = {}
    tag_index = {}
    backdrop_index = {}
    name_index = {}
    _dock_backdrop_snapshot = {}
    _dock_tag_snapshot = {}
    _all_tags_cache = None
    _all_backdrops_cache = None

    for node in nuke.allNodes():
        identifier = node.knob("identifier")
        if identifier and identifier.value() == Identifier.DOCK:
            d_id_knob = node.knob("dock_id")
            if d_id_knob and d_id_knob.value():
                dock_id = d_id_knob.value()
                new_cache[_rid(dock_id)] = node
                _index_dock(dock_id, node)

    docks_cache = new_cache
    _rebuild_plug_index()


def _rebuild_plug_index() -> None:
    global plug_index

    new_index: Dict[str, Set[nuke.Node]] = {}

    for node in nuke.allNodes('Dot'):
        identifier = node.knob("identifier")
        if identifier and identifier.value() == Identifier.PLUG:
            dock_id_knob = node.knob("dock_id")
            if dock_id_knob and dock_id_knob.value():
                new_index.setdefault(_rid(dock_id_knob.value()), set()).add(node)

    plug_index = new_index


def all_docks(tag: str | None = None, backdrop: str | None = None) -> List[Dock]:
    global docks_cache

    if not docks_cache:
        rebuild_dock_cache()

    if not docks_cache:
        return []

    if tag and tag != ALL_FILTER:
        dock_ids = set(tag_index.get(tag.lower(), set()))
    elif backdrop and backdrop != ALL_FILTER:
        dock_ids = set(backdrop_index.get(backdrop, set()))

    else:
        dock_ids = set(docks_cache.keys())

    docks = []
    stales = []

    for dock_id in dock_ids:
        node = docks_cache.get(dock_id)

        if not _is_node_valid(node):
            stales.append(dock_id)
            continue

        try:
            docks.append(_node_to_dock(node))
        except ValueError:
            stales.append(dock_id)

    for dock_id in stales:
        docks_cache.pop(dock_id, None)
        _unindex_dock(dock_id)

    return docks


@lru_cache(28)
def default_tags() -> Dict[str, List[str]]:
    """
    get default tags from the nuke toolbar categories.
    Returns: {category: [node classes]}

    """

    def get_menu_classes(menu, path="", result=None):
        """
        Recursively collect {category: node_class} from a menu
        Args:
        menu: toolbar menu
        path: full menu path
        result: {category: [node classes]}

        Returns:

        """
        if result is None:
            result = {}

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


def is_dock_node(node: nuke.Node) -> bool:
    """
    is the given node a DOCK node.
    Args:
    node: node

    Returns: is dock or not

    """
    return bool(
        node.knob("identifier") and node.knob("identifier").value() == Identifier.DOCK
    )


def is_plug_node(node: nuke.Node) -> bool:
    """
    is the given node a PLUG node.
    Args:
    node: node

    Returns: is plug or not

    """
    return bool(
        node.knob("identifier") and node.knob("identifier").value() == Identifier.PLUG
    )


def is_dock_node_exists(node_name: str) -> Tuple[bool, nuke.Node]:
    """
    is dock node with the dock name already exists in the flow.
    Args:
    node_name: dock node name

    Returns: tuple(is_exists, node)

    """
    global docks_cache

    rebuild_dock_cache()

    for dock_id, node in docks_cache.items():
        if not _is_node_valid(node):
            continue

        if node["dock_name"].value() == node_name:
            return True, node

    return False, None


def create_dock(title: str, tag: str, id_checked: int = 1) -> nuke.Node | None:
    """
    create dock node.
    Args:
    title: dock name
    tag: tags
    id_checked: 1 or 2 (self or dot)

    Returns: dock node

    """
    selected_nodes = get_selected_nodes()
    if not selected_nodes:
        nuke.message("Select a node to add dock!")
        return

    node = selected_nodes[-1]

    if node.Class() in EXCLUDED_NODES:
        nuke.message("Select a valid node to create dock.")
        return

    if is_dock_node(node):
        return node

    dock_exists, dock_node = is_dock_node_exists(title)

    if dock_exists:
        nuke.message(f'Dock already exists with the name : "{title}" !')
        return dock_node

    node_active = node
    if id_checked == 2:
        node_active = _create_dot_node(node)
        node_active.setXYpos(
            node.xpos() + int(node.screenWidth() / 2 - node_active.screenWidth() / 2),
            node.ypos() + node.screenHeight() + 100,
        )
        node_active.setInput(0, node)

    _add_dock_knobs(node_active)
    id_ = uuid.uuid4().hex
    _set_dock_knobs_values(
        node_active, id_, title, tag, node.Class(), node.name(), str(_tile_color(node))
    )

    backdrops = find_backdrop_for_node(node_active)
    node_active['backdrop_name'].setValue(', '.join(backdrops))

    global docks_cache
    docks_cache[_rid(id_)] = node_active
    _index_dock(id_, node_active)

    return node_active


def create_plug(dock_node: nuke.Node) -> nuke.Node | None:
    """
    create plug node
    Args:
    dock_node: dock node

    Returns: plug dot node

    """
    if not dock_node:
        return

    dot_node = _create_dot_node(dock_node)
    _add_dock_knobs(dot_node, True)
    _set_plug_knobs_values(dot_node, dock_node)
    dot_node.setInput(0, dock_node)

    if 'dock_id' in dock_node.knobs():
        plug_index.setdefault(_rid(dock_node['dock_id'].value()), set()).add(dot_node)

    return dot_node


def create_dock_and_plug(title: str, tag: str, id_checked: int = 1):
    """
    create dock and plug nodes.
    Args:
    title: title
    tag: tags
    id_checked: 1 or 2 (self or dot)

    Returns: None

    """

    dock_node = create_dock(title, tag, id_checked)
    if dock_node:
        node = create_plug(dock_node)
        node.setXYpos(dock_node.xpos(), dock_node.ypos() + 100)


def tag_by_class(node_class: str) -> str | None:
    """
    get tag from the node class.
    Args:
    node_class: node class

    Returns: tag

    """
    pattern = re.compile(r"^[A-Za-z]+\d$")
    if re.match(pattern, node_class):
        node_class = node_class[:-1]

    node_class = node_class.lower()
    for category, nodes in default_tags().items():
        if node_class in nodes:
            return category


def find_dock_by_id(dock_id: str) -> Dock | None:
    """
    dock lookup with automatic cache invalidation and rebuild.
    Args:
    dock_id: dock id

    Returns: Dock

    """

    global docks_cache

    node = docks_cache.get(_rid(dock_id))

    if _is_node_valid(node):
        return _node_to_dock(node)

    if node is not None:
        docks_cache.pop(_rid(dock_id), None)
        _unindex_dock(dock_id)

    rebuild_dock_cache()

    node = docks_cache.get(_rid(dock_id))
    if _is_node_valid(node):
        return _node_to_dock(node)

    return None


def select_plug_nodes_by_dock_id() -> None:
    """
    select plug nodes by selected dock node's id.
    Returns: None

    """
    selected_nodes = get_selected_nodes()
    if not selected_nodes:
        nuke.message("Select a dock node to select plug nodes!")
        return

    selected_node = selected_nodes[-1]
    if (
            selected_node.knob("identifier")
            and selected_node.knob("identifier").value() == Identifier.DOCK
    ):
        dock_id = selected_node["dock_id"].value()

        for node in nuke.allNodes("Dot"):
            if (
                    node.knob("identifier")
                    and node.knob("identifier").value() == Identifier.PLUG
            ):
                if node["dock_id"].value() == dock_id:
                    node.setSelected(True)


def get_read_name():
    selected_nodes = [
        node for node in nuke.selectedNodes() if node.Class() in READ_NODES
    ]
    if selected_nodes:
        node = selected_nodes[-1]
        name = Path(node["file"].value()).name
        return name.split(".", 1)[0].rsplit("_", 2)[0]


def get_sibling_plugs(plug_dock_id: str) -> Set[nuke.Node]:
    """
    get sibling plug nodes.
    Returns: set of siblings.

    """

    global plug_index

    if not plug_index and not docks_cache:
        rebuild_dock_cache()

    plug_nodes = plug_index.get(_rid(plug_dock_id), set())
    plugs = set()
    stale = set()

    for node in plug_nodes:
        if _is_node_valid(node):
            plugs.add(node)
        else:
            stale.add(node)

    if stale:
        plug_index[_rid(plug_dock_id)] = plug_nodes - stale

    return plugs


def get_dock_by_name(name: str) -> nuke.Node | None:
    """
    get dock node by dock name:
    Args:
    name: name to search

    Returns: dock node

    """
    for node in docks_cache.values():
        if node["dock_name"].value() != name:
            continue

        return node


def _find_docks_by_name(dock_name: str) -> List[nuke.Node]:
    """
    find dock nodes by dock name.
    Args:
        dock_name: dock name to search

    Returns: list of dock nodes

    """
    if not docks_cache:
        rebuild_dock_cache()

    matches = []
    for node in docks_cache.values():
        if not _is_node_valid(node):
            continue

        if node.knob('dock_name') and node.knob('dock_name').value() == dock_name:
            matches.append(node)

    return matches


def _connect_plug_to_dock(plug_node: nuke.Node, dock_node: nuke.Node) -> None:
    """
    connect plug node to the dock node and adopts dock_id, tile_color.
    Args:
        plug_node: plug node
        dock_node: dock node

    Returns: None

    """
    plug_knobs = plug_node.knobs()
    dock_knobs = dock_node.knobs()

    old_dock_id = plug_node['dock_id'].value() if 'dock_id' in plug_knobs else ''
    new_dock_id = dock_node['dock_id'].value() if 'dock_id' in dock_knobs else ''

    if old_dock_id and old_dock_id != new_dock_id:
        plug_index.get(_rid(old_dock_id), set()).discard(plug_node)

    if new_dock_id:
        if 'dock_id' in plug_knobs:
            plug_node['dock_id'].setValue(new_dock_id)

        plug_index.setdefault(_rid(new_dock_id), set()).add(plug_node)

    if 'dock_name' in plug_knobs and 'dock_name' in dock_knobs:
        plug_node['dock_name'].setValue(dock_node['dock_name'].value())

    plug_node.setInput(0, dock_node)
    plug_node['note_font_color'].setValue(0)
    _transfer_tile_color(dock_node, plug_node)


def connect_siblings_by_dock_name() -> None:
    """
    connect the plug node with same dock id to dock node with the same dock_name.
    Returns: None

    """
    selected_nodes = get_selected_nodes()
    if not selected_nodes:
        nuke.message("Select a plug node to reconnect along with its siblings!")
        return

    selected_node = selected_nodes[-1]
    if (
            selected_node.knob("identifier")
            and selected_node.knob("identifier").value() == Identifier.PLUG
    ):
        dock_name = selected_node["dock_name"].value()

        global docks_cache
        dock_node = get_dock_by_name(dock_name)
        if not dock_node:
            nuke.message(f"No valid dock node found with the name : {dock_name}!")
            return

        siblings = get_sibling_plugs(selected_node["dock_id"].value())

        for plug_node in siblings:
            plug_node.setInput(0, dock_node)
            plug_node["note_font_color"].setValue(0)
            _transfer_tile_color(dock_node, plug_node)


def connect_all_by_dock_name() -> None:
    """
    connect the plug node with same dock id to dock node with the same dock_name.
    Returns: None

    """
    global docks_cache

    plugs = set()
    docks = {}
    for node in nuke.allNodes():
        identifier_knob = node.knob("identifier")
        if not identifier_knob:
            continue

        if identifier_knob.value() == Identifier.PLUG and not node.input(0):
            plugs.add(node)

        elif node.knob("identifier").value() == Identifier.DOCK:
            docks[node["dock_name"].value()] = node

    for plug in plugs:
        dock_node = docks.get(plug["dock_name"].value())
        if dock_node:
            plug.setInput(0, dock_node)


def get_selected_nodes(class_name: str = ""):
    return nuke.selectedNodes() if not class_name else nuke.selectedNodes(class_name)


def connect_by_node_name() -> None:
    """
    connect selected node to the node with same name.
    Returns: None

    """
    selected_nodes = get_selected_nodes()
    if not selected_nodes:
        nuke.message("Select a plug node to reconnect along with its siblings!")
        return

    selected_node = selected_nodes[-1]
    if selected_node.knob("identifier") and selected_node.knob(
            "identifier"
    ).value() in (Identifier.PLUG, Identifier.DOCK):
        node_name = selected_node["node_name"].value()

        node = nuke.toNode(node_name)
        if node:
            selected_node.setInput(0, node)


def convert_to_dot(nodes: List[nuke.Node] | None = None):
    if not nodes:
        nodes = nuke.selectedNodes("Dot")
        if not nodes:
            nuke.message("Select a dock/plug node to convert to default Dot!")
            return

    if not nuke.ask("Are you sure want to convert DOCKS/PLUGS nodes into Dot nodes?"):
        return

    for node in nodes:
        if not node.knob("identifier"):
            continue

        for knob_name in DEFAULT_KNOBS_TO_ADD.keys():
            knob = node.knob(knob_name)
            if not knob:
                continue

            node.removeKnob(knob)

        node.removeKnob(node.knob("tab_ghostwire"))
        node["onCreate"].setValue("")
        node["onDestroy"].setValue("")
        node["autolabel"].setValue("")
        node["knobChanged"].setValue("")
        node["tile_color"].setValue(nuke.defaultNodeColor(node.Class()))

        for knob in node.allKnobs():
            if knob.name() not in DOT_DEFAULT_KNOBS and knob.Class() != "Tab_Knob":
                continue
            knob.clearFlag(0x0000000000000400)


def convert_all_to_dot() -> None:
    """
    convert all dock/plu dots to default dot
    Returns: None

    """
    convert_to_dot(nuke.allNodes("Dot"))


def remove_dock():
    selected_nodes = get_selected_nodes()
    if not selected_nodes:
        nuke.message("Select a plug node to reconnect along with its siblings!")
        return

    selected_node = selected_nodes[-1]
    if selected_node.knob("identifier") and selected_node.knob(
            "identifier"
    ).value() in (Identifier.PLUG, Identifier.DOCK):
        for knob_name in DEFAULT_KNOBS_TO_ADD:
            knob = selected_node.knob(knob_name)
            if knob:
                selected_node.removeKnob(knob)

        selected_node.removeKnob(selected_node["tab_ghostwire"])

        selected_node["onCreate"].setValue("")
        selected_node["onDestroy"].setValue("")
        selected_node["autolabel"].setValue("")
        selected_node["knobChanged"].setValue("")
        selected_node["tile_color"].setValue(
            nuke.defaultNodeColor(selected_node.Class())
        )


def refresh_dock_node(dock_node: nuke.Node) -> None:
    """
    reload node name and tile_color from the parent node.
    Args:
    dock_node: dock node
    Returns: None

    """
    is_dock_dot = dock_node.Class() == "Dot"
    if not is_dock_dot:
        return

    in_node = dock_node.input(0)
    if not in_node:
        return

    color = _tile_color(in_node)
    dock_node["tile_color"].setValue(color)
    dock_node["color"].setValue(str(color) or "0")
    dock_node["dock_name"].setValue(in_node.name())


def on_create_dock() -> None:
    """
    on create dock register the node to teh indices while pasting dock from an anotehr script.
    Returns: None

    """

    global lock_callbacks
    if lock_callbacks:
        return

    try:
        lock_callbacks = True
        node = nuke.thisNode()
        dock_id = node["dock_id"].value() if 'dock_id' in node.knobs() else ''
        if not dock_id:
            return

        _ensure_unique_dock_name(node)
        docks_cache[_rid(dock_id)] = node
        _index_dock(dock_id, node)

    except Exception as error:
        print(f"Failed to register dock on create!, Error: {error}")

    finally:
        lock_callbacks = False


def on_create_plug() -> None:
    """
    on create plug, find the dock node by its id and connect to the input.
    Returns: None

    """
    global lock_callbacks
    if lock_callbacks:
        return

    try:
        lock_callbacks = True
        node = nuke.thisNode()
        _hide_knobs(node)

        dock = find_dock_by_id(node["dock_id"].value())
        if dock:
            QTimer.singleShot(1, lambda: node.setInput(0, dock.node))
            dock.node["linked_count"].setValue(dock.linked_count + 1)

        else:
            reconnected = - False
            auto_knob = node.knob('auto_reconnect_by_name')
            if auto_knob and auto_knob.value() and node.knob('dock_name'):
                matches = _find_docks_by_name(node['dock_name'].value())
                if len(matches) == 1:
                    QTimer.singleShot(1, lambda dock_node=matches[0]: _connect_plug_to_dock(node, dock_node))
                    match_ = matches[0]
                    match_['linked_count'].setValue(match_['linked_count'].value() + 1)

                    reconnected = True

            if not reconnected:
                node["tile_color"].setValue(4294967295)
                node["note_font_color"].setValue(4278190335)

    except Exception as error:
        print(f"Failed to create plug!, Error: {error}")

    finally:
        lock_callbacks = False


def on_destroy_plug() -> None:
    """
    execute on delete plug, update the linked count
    Returns: None

    """
    global lock_callbacks
    if lock_callbacks:
        return

    try:
        lock_callbacks = True
        node = nuke.thisNode()

        in_node = node.input(0)
        if in_node and in_node.knob("linked_count"):
            in_node["linked_count"].setValue(in_node["linked_count"].value() - 1)

        dock_id_knob = node.knob("dock_id")
        if dock_id_knob:
            dock_id_plug = _rid(dock_id_knob.value())
            if dock_id_plug in plug_index:
                plug_index[dock_id_plug].discard(node)

    except Exception as error:
        print(f"Failed to destroy plug!, Error: {error}")

    finally:
        lock_callbacks = False


def on_destroy_dock() -> None:
    """
    execute on delete plug, update the linked count
    Returns: None

    """
    print("Executing on destroy plug")

    global lock_callbacks
    if lock_callbacks:
        return

    try:
        lock_callbacks = True
        node = nuke.thisNode()
        dock_id_knob = node.knob("dock_id")

        if dock_id_knob and dock_id_knob.value():
            dock_id = dock_id_knob.value()
            docks_cache.pop(_rid(dock_id), None)
            _unindex_dock(dock_id)

    except Exception as error:
        print(f"Failed to destroy plug!, Error: {error}")

    finally:
        lock_callbacks = False


def on_plug_knob_changed() -> None:
    """
    on plug node's knob change callback
    Returns: None

    """
    if not nuke.GUI:
        return

    global lock_callbacks

    if lock_callbacks:
        return

    knob = nuke.thisKnob()
    knob_name = knob.name()

    if knob_name in ("xpos", "ypos", "selected"):
        return

    print("Plug callback executed!", knob_name)

    try:
        lock_callbacks = True
        node = nuke.thisNode()

        if knob_name == "tile_color":
            node["color"].setValue(str(_tile_color(node)))
            return

        if knob_name in (
                "inputChange",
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

                if node["dock_id"].value() != in_node["dock_id"].value():
                    node["dock_id"].setValue(in_node["dock_id"].value())
                    node["node_type"].setValue(in_node["node_type"].value())
                    node["node_name"].setValue(in_node["node_name"].value())
                    node["tags"].setValue(in_node["tags"].value())

                    if 'backdrop_name' in in_node.knobs():
                        node['backdrop_name'].setValue(in_node['backdrop_name'].value())

                    old_dock_id = node["dock_id"].value()
                    if old_dock_id in plug_index:
                        plug_index[old_dock_id].discard(node)
                    plug_index.setdefault(in_node['dock_id'].value(), set()).add(node)

    except Exception as error:
        print(f"Plug knob changed callback failed, ERROR: {str(error)}")

    finally:
        lock_callbacks = False


def on_dock_knob_changed() -> None:
    """
    on dock node's knob change callback.
    Returns: None

    """
    if not nuke.GUI:
        return

    global lock_callbacks

    if lock_callbacks:
        return

    knob = nuke.thisKnob()
    knob_name = knob.name()

    if knob_name in ("xpos", "ypos", "selected"):
        return

    print("Dock callback executed!", knob_name)

    try:
        lock_callbacks = True
        node = nuke.thisNode()

        if knob_name == "name":
            node["dock_name"].setValue(node.name())
            _index_dock(node['dock_id'].value(), node)
            return

        if knob_name == "tile_color":
            node["color"].setValue(str(_tile_color(node)))
            return

        if knob_name == 'tags':
            dock_id = node["dock_id"].value()
            _index_dock(dock_id, node)

            new_tags = node["tags"].value()
            for plug in get_sibling_plugs(dock_id):
                if plug['tags'].value() != new_tags:
                    plug['tags'].setValue(new_tags)

            return

        if knob_name == "showPanel":
            is_dock_dot = node.Class() == "Dot"
            if is_dock_dot:
                in_node = node.input(0)

                if node["tile_color"].value() != in_node["tile_color"].value():
                    color = _tile_color(in_node)
                    node["tile_color"].setValue(int(color))
                    node["color"].setValue(str(color) or "0")

    except Exception as error:
        print(f"Dock knob changed callback failed, ERROR: {str(error)}")

    finally:
        lock_callbacks = False


# -- private functions ---------------------------


def _create_dot_node(node: nuke.Node | None = None) -> nuke.Node:
    """
    create dot node and setup tile_color, font_size and hide default knobs.
    Args:
    node: src node to transfer color.

    Returns: dot node.

    """
    dot_node = nuke.createNode("Dot", inpanel=False)
    dot_node["note_font_size"].setValue(DOT_FONT_SIZE)
    _hide_knobs(dot_node)

    if node:
        _transfer_tile_color(node, dot_node)

    return dot_node


def _hide_knobs(node: nuke.Node) -> None:
    """
    hide built_in knobs of the given node.
    Args:
    node: noe

    Returns: None

    """
    for knob in node.allKnobs():
        if knob.name() in DOT_DEFAULT_KNOBS or (
                knob.Class() == "Tab_Knob" and knob.name() != "tab_ghostwire"
        ):
            knob.setFlag(0x0000000000000400)


def _add_dock_knobs(node: nuke.Node, is_plug=False) -> None:
    """
    add dock knobs
    Args:
    node: dot node

    Returns: None

    """

    tab = nuke.Tab_Knob("tab_ghostwire", "GhostWire")
    node.addKnob(tab)

    for knob_name, label in DEFAULT_KNOBS_TO_ADD.items():
        if knob_name == "linked_count":
            if is_plug:
                continue
            int_knob = nuke.Int_Knob(knob_name, label, 0)
            node.addKnob(int_knob)
        else:
            string = nuke.String_Knob(knob_name, label)
            node.addKnob(string)

    if is_plug:
        auto_reconnect_knob = nuke.Boolean_Knob("auto_reconnect_by_name", "Auto-Reconnect by name if broken")
        auto_reconnect_knob.setValue(True)
        node.addKnob(auto_reconnect_knob)


def _transfer_tile_color(src_node, target_node) -> None:
    """
    transfer tile color from source node to the target node.
    Args:
    src_node: src node
    target_node: target node

    Returns: None

    """

    target_node["tile_color"].setValue(_tile_color(src_node))


def _tile_color(node: nuke.Node) -> int:
    """
    return node tile_color
    Args:
    node: node

    Returns: tile color

    """
    return node["tile_color"].value() or nuke.defaultNodeColor(node.Class())


def _set_dock_knobs_values(
        node: nuke.Node,
        id_: str,
        title: str,
        tag: str,
        node_type: str,
        node_name: str,
        tile_color: str = "0",
) -> None:
    """
    set values to dock knobs.
    Args:
    node: node
    title: node name
    tag: tags
    node_type: node class
    node_name: node name
    tile_color: tile_color

    Returns:

    """

    node["dock_id"].setValue(id_)
    node["identifier"].setValue(Identifier.DOCK.value)
    node["dock_name"].setValue(title)
    node["tags"].setValue(tag)
    node["node_type"].setValue(node_type)
    node["node_name"].setValue(node_name)
    node["color"].setValue(tile_color)
    node["knobChanged"].setValue("import actions;actions.on_dock_knob_changed()")
    node["onCreate"].setValue("import actions;actions.on_create_dock()")
    node["onDestroy"].setValue("import actions;actions.on_destroy_dock()")
    node["autolabel"].setValue("nuke.thisNode()['dock_name'].value()")

    _set_disabled(node)


def _set_plug_knobs_values(dot_node: nuke.Node, dock_node: nuke.Node) -> None:
    for knob_name in DEFAULT_KNOBS_TO_ADD:
        if knob_name == "linked_count":
            continue

        if knob_name == "identifier":
            dot_node[knob_name].setValue(Identifier.PLUG)
            continue

        dot_node[knob_name].setValue(dock_node[knob_name].value())

    dot_node["onCreate"].setValue(
        "import actions;actions.on_create_plug()",
    )
    dot_node["onDestroy"].setValue("import actions;actions.on_destroy_plug()")
    dot_node["autolabel"].setValue("nuke.thisNode().knob('dock_name').value()")
    dot_node["hide_input"].setValue(True)
    dot_node["knobChanged"].setValue("import actions;actions.on_plug_knob_changed()")
    _set_disabled(dot_node)


def _set_disabled(node: nuke.Node) -> None:
    """
    set default knob disabled
    Args:
    node: node

    Returns: None

    """

    for key in DEFAULT_KNOBS_TO_ADD:
        if node.knob(key):
            node[key].setEnabled(False)


def _node_to_dock(node: nuke.Node) -> Dock:
    """
    extract knob values from a Nuke node into a Dock instance.
    Args:
    node: in node

    Returns: Dock

    """
    tags_val = node["tags"].value() if "tags" in node.knobs() else ""
    tags = [tag.strip() for tag in tags_val.split(",") if tag.strip()]

    return Dock(
        dock_id=node["dock_id"].value() if "dock_id" in node.knobs() else "",
        dock_name=node["dock_name"].value() if "dock_name" in node.knobs() else "",
        node_type=node["node_type"].value() if "node_type" in node.knobs() else "",
        tags=tags,
        backdrop=node["backdrop_name"].value() if "backdrop_name" in node.knobs() else "",
        color=node["color"].value() if "color" in node.knobs() else 0,
        linked_count=node["linked_count"].value() if "linked_count" in node.knobs() else 0,
        node=node,
    )


def _is_node_valid(node: nuke.Node) -> bool:
    """
    checks if a Nuke node alive in the DAG.
    Args:
    node: node

    Returns: is valid

    """
    if not node:
        return False
    try:
        name = node.name()
        return nuke.toNode(name) == node
    except RuntimeError:
        return False
