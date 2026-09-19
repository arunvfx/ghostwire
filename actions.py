# -----------------------------------------------------------
# Built-in modules
# -----------------------------------------------------------
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from functools import lru_cache, wraps
from pathlib import Path
from typing import Dict, List, Set, Optional, Tuple

# -----------------------------------------------------------
# Third-party modules
# -----------------------------------------------------------
import nuke
from PySide6.QtCore import QTimer

# -----------------------------------------------------------
# internal modules
# -----------------------------------------------------------
from constants import (
    Identifier,
    BACKDROP_LABEL_MAX_LENGTH,
    ALL_FILTER,
    DEFAULT_KNOBS_TO_ADD,
    READ_NODES,
    EXCLUDED_NODES,
    DOT_DEFAULT_KNOBS,
    DOT_FONT_SIZE,
    AUTO_RECONNECT_BY_NAME,
    CONTAINER_NODES,
    APP_NAME
)


class _CacheHolder:
    """
    manage cache.
    """

    def __init__(self):
        self.lock_callbacks = False

        # dock_id -> dock_node
        self.docks_cache: Dict[str, nuke.Node] = {}

        # dock_id -> {plug_nodes}
        self.plug_index: Dict[str, Set[nuke.Node]] = {}

        # tag -> {dock_id}
        self.tag_index: Dict[str, Set[str]] = {}

        # backdrop_label -> {dock_id}
        self.backdrop_index: Dict[str, Set[str]] = {}

        # dock_name -> dock_id
        self.name_index: Dict[str, str] = {}

        # invalidated on any tag change
        self.all_tags_cache: Optional[List[str]] = None

        # invalidated on any backdrop change
        self.all_backdrops_cache: Optional[List[str]] = None

        # dock_id -> last indexed tags
        self.dock_tag_snapshot: Dict[str, Set[str]] = {}

        # dock_id -> lasty indexed backdrops
        self.dock_backdrop_snapshot: Dict[str, Set[str]] = {}

        # dock_id -> index of last zoom sibling
        self.zoom_sibling: Dict[str, int] = {}

        # dock_id -> plug_node_name
        self.zoom_dock: Dict[str, str] = {}


cache_holder = _CacheHolder()


def undoable(function) -> Callable:
    """
    make nuke ops undoable
    Args:
        function: add_int, ... method to execute

    Returns: Any

    """

    @wraps(function)
    def wrapper(*args, **kwargs):
        _undo = nuke.Undo()
        _undo.begin()

        try:
            result = function(*args, **kwargs)
            return result
        finally:
            _undo.end()

    return wrapper


def _group_context_key(node: nuke.Node | None = None) -> str:
    """
    get the current  context either 'root' or 'container' context.
    Args:
        node: nuke node.

    Returns: context path.

    """
    if node:
        full_name = node.fullName()
        context_path = full_name.rsplit('.', 1)[0] if '.' in full_name else 'root'
    else:
        try:
            active_group = nuke.thisGroup()
            context_path = active_group.fullName() if active_group != nuke.root() else 'root'
        except Exception:
            context_path = 'root'

    return context_path


def _rid(value: str, node: nuke.Node | None) -> str:
    """
    to filter root, container nodes

    Args:
        value: dock_name

    Returns: "{"root_id": dock_name}"

    """
    return f"{_group_context_key(node)}:{value}"


def _ensure_unique_dock_name(node: nuke.Node) -> None:
    """
    ensure unique dock name , if dock node with same dock_name exists , rename to dock_name(2)
    Args:
        node: node

    Returns: None

    """
    knobs = node.knobs()
    if 'dock_name' not in knobs or 'dock_id' not in knobs:
        return

    dock_name = node['dock_name'].value()

    if not dock_name:
        return

    dock_id = node['dock_id'].value()
    existing_id = cache_holder.name_index.get(_rid(dock_name, node))

    if not existing_id or existing_id == dock_id:
        return

    suffix = 2
    candidate = f"{dock_name} ({suffix})"
    while cache_holder.name_index.get(_rid(candidate, node)) not in (None, dock_id):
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
    """
    indexing the created docks, its backdrops and tags.
    Args:
        dock_id: dock_id
        node: node

    Returns: None

    """
    _unindex_dock(dock_id, node)
    knobs = node.knobs()

    tags = set(_split_tags(node['tags'].value())) if 'tags' in knobs else set()
    backdrops = set(_split_tags(node['backdrop_name'].value())) if 'backdrop_name' in knobs else set()

    key_dock_id = _rid(dock_id, node)

    for tag in tags:
        cache_holder.tag_index.setdefault(tag.lower(), set()).add(key_dock_id)

    for backdrop in backdrops:
        cache_holder.backdrop_index.setdefault(backdrop, set()).add(key_dock_id)

    if 'dock_name' in knobs:
        cache_holder.name_index[_rid(node['dock_name'].value(), node)] = dock_id

    cache_holder.dock_tag_snapshot[key_dock_id] = tags
    cache_holder.dock_backdrop_snapshot[key_dock_id] = backdrops

    if tags:
        cache_holder.all_tags_cache = None

    if backdrops:
        cache_holder.all_backdrops_cache = None


def _unindex_dock(dock_id: str, node: nuke.Node | None = None) -> None:
    """
    clean indices by discarding invalid index of backdrop, tag and name
    Args:
        dock_id: dock id to invalidate
        node: context node
    Returns: None

    """
    key_dock_id = _rid(dock_id, node)
    old_tags = cache_holder.dock_tag_snapshot.pop(key_dock_id, set())
    old_backdrops = cache_holder.dock_backdrop_snapshot.pop(key_dock_id, set())

    for tag in old_tags:
        tag = tag.lower()
        bucket = cache_holder.tag_index.get(tag)
        if bucket:
            bucket.discard(key_dock_id)
            if not bucket:
                del cache_holder.tag_index[tag]

    for backdrop in old_backdrops:
        bucket = cache_holder.backdrop_index.get(backdrop)
        if bucket:
            bucket.discard(key_dock_id)
            if not bucket:
                del cache_holder.backdrop_index[backdrop]

    for name, d_id in list(cache_holder.name_index.items()):
        if d_id == dock_id and (node is None or name.startswith(_group_context_key(node))):
            del cache_holder.name_index[name]

    if old_tags:
        cache_holder.all_tags_cache = None

    if old_backdrops:
        cache_holder.all_backdrops_cache = None


def get_all_tags() -> List[str] | None:
    """
    return all tags.
    Returns: list of tags

    """

    if not cache_holder.docks_cache:
        rebuild_dock_cache()

    if cache_holder.all_tags_cache is None:
        cache_holder.all_tags_cache = sorted(cache_holder.tag_index.keys())

    return cache_holder.all_tags_cache


def get_all_backdrops() -> List[str] | None:
    """
    all backdrops
    Returns: list of backdrops

    """

    if not cache_holder.docks_cache:
        rebuild_dock_cache()

    if cache_holder.all_backdrops_cache is None:
        cache_holder.all_backdrops_cache = sorted(cache_holder.backdrop_index.keys())

    return cache_holder.all_backdrops_cache


def find_backdrops_for_node(node: nuke.Node) -> List[str]:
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

    for backdrop in nuke.allNodes('BackdropNode'):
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
    """
    refresh backdrops will update the backdrop node's label to the dock knob.
    Args:
        node: node

    Returns: None

    """
    if 'backdrop_name' not in node.knobs() or 'dock_id' not in node.knobs():
        return

    with node.parent():
        labels = find_backdrops_for_node(node)
    node['backdrop_name'].setValue(', '.join(labels))
    _index_dock(node['dock_id'].value(), node)


def refresh_all_backdrops() -> None:
    """
    refresh all backdrop nodes label to dock nodes.
    Returns: None

    """
    for node in list(cache_holder.docks_cache.values()):
        if _is_node_valid(node):
            refresh_dock_backdrops(node)


def rebuild_dock_cache() -> None:
    """
    rebuild the  docks cache.
    Returns: None

    """
    print('Rebuilding cache ...')
    new_cache: Dict[str, nuke.Node] = {}
    cache_holder.tag_index = {}
    cache_holder.backdrop_index = {}
    cache_holder.name_index = {}
    cache_holder.dock_backdrop_snapshot = {}
    cache_holder.dock_tag_snapshot = {}
    cache_holder.all_tags_cache = None
    cache_holder.all_backdrops_cache = None

    def scan_context(group_node: nuke.Node):

        with group_node:
            for node in nuke.allNodes():
                if node.Class() in CONTAINER_NODES:
                    scan_context(node)

                identifier = node.knob("identifier")
                if identifier and identifier.value() == Identifier.DOCK:
                    d_id_knob = node.knob("dock_id")
                    if d_id_knob and d_id_knob.value():
                        dock_id = d_id_knob.value()
                        new_cache[_rid(dock_id, node)] = node
                        _index_dock(dock_id, node)

    scan_context(nuke.root())
    cache_holder.docks_cache = new_cache
    _rebuild_plug_index()

    print('Rebuild cache completed!')


def _rebuild_plug_index() -> None:
    """
    rebuild plug indices.
    Returns: None

    """
    print('Rebuilding plug index...')
    new_index: Dict[str, Set[nuke.Node]] = {}

    def scan_context(group_node: nuke.Node):
        with group_node:
            for node in nuke.allNodes():
                if node.Class() in CONTAINER_NODES:
                    scan_context(node)
                identifier = node.knob("identifier")
                if identifier and identifier.value() == Identifier.PLUG:
                    dock_id_knob = node.knob("dock_id")
                    if dock_id_knob and dock_id_knob.value():
                        new_index.setdefault(_rid(dock_id_knob.value(), node), set()).add(node)

    scan_context(nuke.root())
    cache_holder.plug_index = new_index

    print('Rebuild plug index completed.')


def get_all_docks(tag: str | None = None, backdrop: str | None = None, scope_to_context: bool = True) -> List[Dock]:
    """
    get all dock nodes in the active scope
    Args:
        tag: tag
        backdrop: backdrop
        scope_to_context: active Group/LiveGroup/Pecomp context

    Returns: docks

    """
    if not cache_holder.docks_cache:
        rebuild_dock_cache()

    if not cache_holder.docks_cache:
        return []

    if tag and tag != ALL_FILTER:
        dock_ids = set(cache_holder.tag_index.get(tag.lower(), set()))
    elif backdrop and backdrop != ALL_FILTER:
        dock_ids = set(cache_holder.backdrop_index.get(backdrop, set()))
    else:
        dock_ids = set(cache_holder.docks_cache.keys())

    docks = []
    stales = []
    prefix = f'{_group_context_key()}:'

    for dock_id in dock_ids:
        if scope_to_context and not dock_id.startswith(prefix):
            continue

        node = cache_holder.docks_cache.get(dock_id)

        if not _is_node_valid(node):
            stales.append(dock_id)
            continue

        try:
            docks.append(_node_to_dock(node))
        except ValueError:
            stales.append(dock_id)

    for dock_id in stales:
        cache_holder.docks_cache.pop(dock_id, None)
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

        Returns: categories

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
    prefix = f'{_group_context_key()}:'

    for dock_id, node in cache_holder.docks_cache.items():

        if not dock_id.startswith(prefix):
            continue

        if not _is_node_valid(node):
            continue

        if node.knob("dock_name") and node["dock_name"].value() == node_name:
            return True, node

    return False, None


@undoable
def create_dock(title: str, tag: str, id_checked: int = 1) -> nuke.Node | None:
    """
    create dock node.
    Args:
        title: dock name
        tag: tags
        id_checked: 1 or 2 (self or dot)

    Returns: dock node

    """
    selected_nodes = nuke.selectedNodes()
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

    backdrops = find_backdrops_for_node(node_active)
    node_active['backdrop_name'].setValue(', '.join(backdrops))

    cache_holder.docks_cache[_rid(id_, node_active)] = node_active
    _index_dock(id_, node_active)

    return node_active


@undoable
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
    _increment_linked_count(dock_node)

    if 'dock_id' in dock_node.knobs():
        cache_holder.plug_index.setdefault(_rid(dock_node['dock_id'].value(), dot_node), set()).add(dot_node)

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


def get_tag_by_class(node_class: str) -> str | None:
    """
    get tag from the node class.
    Args:
        node_class: node class

    Returns: tag

    """
    node_class = _remove_class_int(node_class)

    node_class = node_class.lower()
    for category, nodes in default_tags().items():
        if node_class in nodes:
            return category


def find_dock_by_id(dock_id: str, context_node: nuke.Node | None = None) -> Dock | None:
    """
    dock lookup with automatic cache invalidation and rebuild.
    Args:
        dock_id: dock id
        context_node: context node

    Returns: Dock

    """
    key_dock_id = _rid(dock_id, context_node)
    node = cache_holder.docks_cache.get(key_dock_id)

    if _is_node_valid(node):
        return _node_to_dock(node)

    if node is not None:
        cache_holder.docks_cache.pop(key_dock_id, None)
        _unindex_dock(dock_id, context_node)

    if not cache_holder.docks_cache:
        rebuild_dock_cache()
        node = cache_holder.docks_cache.get(key_dock_id)
        if _is_node_valid(node):
            return _node_to_dock(node)

    return None


def select_plug_nodes_by_dock_id() -> None:
    """
    select plug nodes by selected dock node's id.
    Returns: None

    """
    selected_nodes = nuke.selectedNodes()
    if not selected_nodes:
        nuke.message("Select a dock node to select plug nodes!")
        return

    selected_node = selected_nodes[-1]
    if (
            selected_node.knob("identifier")
            and selected_node.knob("identifier").value() == Identifier.DOCK
    ):
        dock_id = selected_node["dock_id"].value()
        for node in get_sibling_plugs(dock_id, selected_node):
            node.setSelected(True)


def get_read_name() -> str:
    """
    get file name from read node
    Returns: name of the file eliminating suffix.

    """
    selected_nodes = [
        node for node in nuke.selectedNodes() if node.Class() in READ_NODES
    ]
    if selected_nodes:
        node = selected_nodes[-1]
        name = Path(node["file"].evaluate()).name
        return name.split(".", 1)[0].rsplit("_", 2)[0].split('_', 3)[-1]


def get_sibling_plugs(plug_dock_id: str, context_node: nuke.Node | None = None) -> Set[nuke.Node]:
    """
    get sibling plug nodes.
    Returns: set of siblings.

    """

    if not cache_holder.plug_index and not cache_holder.docks_cache:
        rebuild_dock_cache()

    key_dock_id = _rid(plug_dock_id, context_node)
    plug_nodes = cache_holder.plug_index.get(key_dock_id, set())
    plugs = set()
    stale = set()

    for node in plug_nodes:
        if _is_node_valid(node):
            plugs.add(node)
        else:
            stale.add(node)

    if stale:
        cache_holder.plug_index[key_dock_id] = plug_nodes - stale

    return plugs


def get_dock_by_name(name: str, context_node: nuke.Node | None = None) -> nuke.Node | None:
    """
    get dock node by dock name:
    Args:
        name: name to search
        context_node: context node

    Returns: dock node

    """
    dock_id = cache_holder.name_index.get(_rid(name, context_node))
    if not dock_id:
        return

    key_dock_id = _rid(dock_id, context_node)
    node = cache_holder.docks_cache.get(key_dock_id)
    if _is_node_valid(node):
        return node

    cache_holder.docks_cache.pop(key_dock_id, None)
    _unindex_dock(dock_id, context_node)


@undoable
def connect_siblings_by_dock_name() -> None:
    """
    connect the plug node with same dock id to dock node with the same dock_name.
    Returns: None

    """
    selected_nodes = nuke.selectedNodes()
    if not selected_nodes:
        nuke.message("Select a plug node to reconnect along with its siblings!")
        return

    selected_node = selected_nodes[-1]
    if not (
            selected_node.knob("identifier")
            and selected_node.knob("identifier").value() == Identifier.PLUG
    ):
        return

    dock_name = selected_node["dock_name"].value()
    matches = _find_docks_by_name(dock_name, selected_node)

    if not matches:
        nuke.message(f"No valid dock node found with the name: {dock_name}!")
        return

    if len(matches) > 1:
        nuke.message(
            f"More than one Dock named '{dock_name}' found in this script.\n"
            "Select the correct Dock in the Node Graph and run this again."
        )
        return

    dock_node = matches[0]

    plug_node_type = selected_node['node_type'].value()

    dock_node_type = dock_node.knob('node_type')
    if dock_node_type and dock_node_type.value() != plug_node_type:
        if not nuke.ask(f'Plug node type is "{plug_node_type}" '
                        f'mismatches with dock node type; {dock_node_type.value()},'
                        f' \nAre you sure want to connect? '):
            return

    siblings = get_sibling_plugs(selected_node["dock_id"].value(), selected_node)
    if not siblings:
        siblings = {selected_node}

    for plug_node in siblings:
        _connect_plug_to_dock(plug_node, dock_node)


def connect_all_by_dock_name() -> None:
    """
    connect the plug node with same dock id to dock node with the same dock_name.
    Returns: None

    """
    if not cache_holder.docks_cache:
        rebuild_dock_cache()

    name_matches_cache: Dict[str, List[nuke.Node]] = {}

    try:
        for plug_set in list(cache_holder.plug_index.values()):
                for plug in list(plug_set):
                if not _is_node_valid(plug) or plug.input(0):
                    continue
                if plug.knob('dock_name') is None:
                    continue

                dock_name = plug["dock_name"].value()
                cache_key = f'{_group_context_key(plug)}:{dock_name}'
                if cache_key not in name_matches_cache:
                    name_matches_cache[cache_key] = _find_docks_by_name(dock_name, plug)

                matches = name_matches_cache[cache_key]
                if len(matches) == 1:
                    _connect_plug_to_dock(plug, matches[0])

    except ValueError:
        print('Value Error : failed to cnnect all by dock name!')


def get_selected_nodes(class_name: str | None = None) -> List[nuke.Node]:
    """
    get selected Nodes.
    Args:
        class_name: class name

    Returns: list of selected nodes.

    """

    return nuke.selectedNodes(class_name) if class_name else nuke.selectedNodes()


def segregate_selection(nodes: List[nuke.Node]) -> Tuple[List[nuke.Node], List[nuke.Node]]:
    """
    segregate plug and dock nodes.
    Args:
        nodes: selected Nodes.

    Returns: plug and dock nodes

    """
    docks = []
    plugs = []

    for node in nodes:
        identifier_knob = node.knob('identifier')
        if not identifier_knob:
            continue

        value = identifier_knob.value()
        if value == Identifier.DOCK:
            docks.append(node)
        elif value == Identifier.PLUG:
            plugs.append(node)

    return docks, plugs


@undoable
def connect_by_node_name() -> None:
    """
    connect selected node to the node with same name.
    Returns: None

    """
    selected_nodes = nuke.selectedNodes()
    if not selected_nodes:
        nuke.message("Select a plug node to reconnect along with its siblings!")
        return

    selected_node = selected_nodes[-1]
    identifier_knob = selected_node.knob("identifier")
    if not identifier_knob or identifier_knob.value() not in (Identifier.PLUG, Identifier.DOCK):
        return

    node_name = selected_node["node_name"].value()
    node = nuke.toNode(node_name)
    if not node:
        nuke.message(f'No valid node with the name: {node_name} found!')
        return
    target_identifier = node.knob('identifier')

    if identifier_knob.value() == Identifier.PLUG and target_identifier and target_identifier.value() == Identifier.DOCK and 'dock_id' in node.knobs():
        _connect_plug_to_dock(selected_node, node)

    else:
        convert_to_dot(message='Connecting the to node which is not a dock node.'
                               '\nConverting the Plug node to a default Dot node. Are you sure want to proceed?')
        selected_node.setInput(0, node)


@undoable
def redirect_plug_to_dock() -> None:
    """
    reconnect selected plug to the target selected dock and update all the knob  values
    Returns: None

    """
    selected_nodes = get_selected_nodes()
    if not selected_nodes:
        nuke.message('Select one Dock and one or more plugs to reconnect.')
        return

    docks, plugs = segregate_selection(selected_nodes)

    if len(docks) != 1:
        nuke.message('Select one Dock, and one or more plug nodes to reconnect.')
        return

    if not plugs:
        nuke.message('Select at least one Plug node to reconnect to the selected Dock.')
        return

    dock_node = docks[0]

    for plug_node in plugs:
        _decrement_linked_count(cache_holder.docks_cache.get(_rid(plug_node['dock_id'].value(), plug_node)))
        cache_holder.plug_index.get(_rid(plug_node.knob("dock_id").value(), plug_node), set()).discard(plug_node)
        _connect_plug_to_dock(plug_node, dock_node)


@undoable
def redirect_plug_grp_to_dock() -> None:
    """
    reconnect plugs with its siblings  to the target dock and update all the knob  values
    Returns: None

    """
    selected_nodes = get_selected_nodes()
    if not selected_nodes:
        nuke.message('Select one Dock and one or more plugs to reconnect.')
        return

    docks, plugs = segregate_selection(selected_nodes)

    if len(docks) != 1:
        nuke.message('No/ more than one dock nodes selected!\n'
                     'Select one Dock, and one or more plug nodes to reconnect.')
        return

    if not plugs:
        nuke.message('Select one or more Plug nodes to reconnect to the selected Dock.')
        return

    dock_node = docks[0]
    old_dock_ids = {
        (plug_node['dock_id'].value(), plug_node)
        for plug_node in plugs
        if 'dock_id' in plug_node.knobs() and plug_node['dock_id'].value()
    }

    siblings = set(plugs)
    for old_id, plug_node in old_dock_ids:
        siblings |= get_sibling_plugs(old_id, plug_node)

    for plug_node in siblings:
        key_dock_id = _rid(plug_node['dock_id'].value(), plug_node)
        _decrement_linked_count(cache_holder.docks_cache.get(key_dock_id))
        cache_holder.plug_index.get(key_dock_id, set()).discard(plug_node)
        _connect_plug_to_dock(plug_node, dock_node)


@undoable
def convert_to_dot(nodes: List[nuke.Node] | None = None, message='') -> None:
    """
    revert back the  dock/plug dots to a default dot node.
    Args:
        nodes: dot nodes
        message: custom message

    Returns: None

    """
    if not nodes:
        nodes = nuke.selectedNodes('Dot')
        if not nodes:
            nuke.message("Select a dock/plug node to convert to default Dot!")
            return

    message = "Are you sure want to convert DOCKS/PLUGS nodes into Dot nodes?" if not message else message
    if not nuke.ask(message):
        return

    for node in nodes:

        identifier_knob = node.knob("identifier")
        dock_id_knob = node.knob("dock_id")
        if not identifier_knob:
            continue

        if identifier_knob and identifier_knob.value() == Identifier.DOCK and dock_id_knob and dock_id_knob.value():
            dock_id = dock_id_knob.value()
            cache_holder.docks_cache.pop(_rid(dock_id, node), None)
            _unindex_dock(dock_id, node)

        elif identifier_knob and identifier_knob.value() == Identifier.PLUG and dock_id_knob and dock_id_knob.value():
            in_node = node.input(0)

            if in_node and in_node.knob('identifier') and in_node.knob('identifier').value() == Identifier.DOCK:
                _decrement_linked_count(in_node)

            cache_holder.plug_index.get(_rid(dock_id_knob.value(), node), set()).discard(node)

        for knob_name in DEFAULT_KNOBS_TO_ADD.keys():
            knob = node.knob(knob_name)
            if not knob:
                continue

            node.removeKnob(knob)

        node.removeKnob(node.knob(f"tab_{APP_NAME}"))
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
    convert_to_dot(nuke.allNodes('Dot'))


def select_similar() -> None:
    """
    select similar plug nodes
    Returns: None

    """
    node, dock_id = _get_selected_dock_or_plug()
    if not node or not dock_id:
        nuke.message("Select a dock or plug node first!")
        return

    nuke.selectAll()
    nuke.invertSelection()

    siblings = get_sibling_plugs(dock_id, node)
    for plug in siblings:
        plug.setSelected(True)

    if node.knob("identifier").value() == Identifier.DOCK:
        node.setSelected(True)


def zoom_to_sibling() -> None:
    """
    zoom to sibling plug
    Returns: None

    """
    node, dock_id = _get_selected_dock_or_plug()
    if not node or not dock_id:
        nuke.message("Select a dock or plug node first!")
        return

    siblings = sorted(get_sibling_plugs(dock_id, node), key=lambda n: n.name())
    if not siblings:
        nuke.message("No sibling plugs found for this dock.")
        return

    dock_id_value = _rid(dock_id, node)
    current_index = cache_holder.zoom_sibling.get(dock_id_value, -1)
    next_index = (current_index + 1) % len(siblings)
    cache_holder.zoom_sibling[dock_id_value] = next_index

    target = siblings[next_index]
    for node in nuke.selectedNodes():
        node.setSelected(False)
    target.setSelected(True)

    try:
        nuke.zoom(nuke.zoom(), [target.xpos(), target.ypos()])
    except Exception as error:
        print(f"Failed to zoom to sibling, Error: {error}")


def zoom_toggle_dock_plug():
    """
    zoom toggle dock and plug
    Returns: None

    """
    selected_nodes = nuke.selectedNodes()
    if not selected_nodes:
        nuke.message("Select a plug node to zoom to its dock node!")
        return

    selected_node = selected_nodes[-1]
    if not _get_selected_dock_or_plug():
        nuke.message("Select a plug node to zoom to its dock node!")
        return

    selected_dock_id_value = _rid(selected_node['dock_id'].value(), selected_node)

    if cache_holder.zoom_dock.get(selected_dock_id_value):
        node_to_zoom = nuke.toNode(cache_holder.zoom_dock.get(selected_dock_id_value))
        cache_holder.zoom_dock[selected_dock_id_value] = ''
    else:
        dock_node = cache_holder.docks_cache.get(selected_dock_id_value)
        if not dock_node:
            nuke.message('Failed to find the dock node!')
            return

        cache_holder.zoom_dock[selected_dock_id_value] = selected_node.fullName()

        node_to_zoom = dock_node

    try:
        nuke.zoom(nuke.zoom(), [node_to_zoom.xpos(), node_to_zoom.ypos()])

    except Exception as error:
        print(f"Failed to zoom to dock node, Error: {error}")


@undoable
def duplicate_plug() -> None:
    """
    duplicate selected plug
    Returns: None

    """
    node, dock_id = _get_selected_dock_or_plug()
    if not node or not dock_id:
        nuke.message("Select a plug node first!")
        return

    dock = find_dock_by_id(dock_id, node)
    if not dock:
        nuke.message("Could not find this plug's dock node.")
        return

    new_plug = create_plug(dock.node)
    if new_plug:
        new_plug.setXYpos(node.xpos() + 40, node.ypos() + 40)
        new_plug.setSelected(True)
        node.setSelected(False)


@undoable
def remove_dock() -> None:
    """
    remove dock knobs from the node.
    Returns: None

    """
    selected_nodes = nuke.selectedNodes()
    if not selected_nodes:
        nuke.message("Select a valid dock node to proceed!")
        return

    selected_node = selected_nodes[-1]
    identifier_knob = selected_node.knob("identifier")

    if identifier_knob and identifier_knob.value() in (Identifier.PLUG, Identifier.DOCK):
        if not nuke.ask('Are you sure want to remove dock node?'):
            return

        if selected_node.Class() == 'Dot':
            convert_to_dot(selected_node)
            return

        dock_id_knob = selected_node.knob("dock_id")
        dock_id = dock_id_knob.value() if dock_id_knob else ""
        key_dock_id = _rid(dock_id, selected_node)

        if identifier_knob.value() == Identifier.DOCK and dock_id:
            cache_holder.docks_cache.pop(key_dock_id, None)
            _unindex_dock(dock_id, selected_node)

        elif identifier_knob.value() == Identifier.PLUG and dock_id:
            cache_holder.plug_index.get(key_dock_id, set()).discard(selected_node)

        for knob_name in DEFAULT_KNOBS_TO_ADD:
            knob = selected_node.knob(knob_name)
            if knob:
                selected_node.removeKnob(knob)

        selected_node.removeKnob(selected_node[f"tab_{APP_NAME}"])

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


@undoable
def on_create_dock() -> None:
    """
    on create dock register the node to teh indices while pasting dock from an anotehr script.
    Returns: None

    """

    if cache_holder.lock_callbacks:
        return

    try:
        cache_holder.lock_callbacks = True
        node = nuke.thisNode()
        dock_id = node["dock_id"].value() if 'dock_id' in node.knobs() else ''
        if not dock_id:
            return

        _ensure_unique_dock_name(node)
        cache_holder.docks_cache[_rid(dock_id, node)] = node
        node['linked_count'].setValue(0)
        _index_dock(dock_id, node)

    except Exception as error:
        print(f"Failed to register dock on create!, Error: {error}")

    finally:
        cache_holder.lock_callbacks = False


def on_create_plug() -> None:
    """
    on create plug, find the dock node by its id and connect to the input.
    Returns: None

    """
    if cache_holder.lock_callbacks:
        return

    try:
        cache_holder.lock_callbacks = True
        node = nuke.thisNode()
        _hide_knobs(node)

        dock_id = node["dock_id"].value()
        if dock_id:
            cache_holder.plug_index.setdefault(_rid(dock_id, node), set()).add(node)

        QTimer.singleShot(1, lambda: _resolve_plug_connections(node, dock_id))

    except Exception as error:
        log.warning(f"Failed to create plug!, Error: {error}")

    finally:
        cache_holder.lock_callbacks = False


def _resolve_plug_connections(node: nuke.Node, dock_id: str) -> None:
    if not _is_node_valid(node):
        return

    dock = find_dock_by_id(dock_id, node)
    if dock:
        node.setInput(0, dock.node)
        _increment_linked_count(dock)
        return

    reconnected = False
    auto_knob = node.knob('auto_reconnect_by_name')
    if auto_knob and auto_knob.value() and node.knob('dock_name'):
        matches = _find_docks_by_name(node['dock_name'].value(), node)
        if len(matches) == 1:
            _connect_plug_to_dock(node, matches[0])
            reconnected = True

    if not reconnected:
        _update_error_tile_color(node)


def _update_error_tile_color(node):
    node["tile_color"].setValue(4294967295)
    node["note_font_color"].setValue(4278190335)


def on_destroy_plug() -> None:
    """
    execute on delete plug, update the linked count
    Returns: None

    """
    if cache_holder.lock_callbacks:
        return

    try:
        cache_holder.lock_callbacks = True
        node = nuke.thisNode()

        in_node = node.input(0)
        if in_node and in_node.knob("linked_count"):
            _decrement_linked_count(in_node)

        dock_id_knob = node.knob("dock_id")
        if dock_id_knob:
            dock_id_plug = _rid(dock_id_knob.value(), node)
            if dock_id_plug in cache_holder.plug_index:
                cache_holder.plug_index[dock_id_plug].discard(node)

    except Exception as error:
        print(f"Failed to destroy plug!, Error: {error}")

    finally:
        cache_holder.lock_callbacks = False


def on_destroy_dock() -> None:
    """
    execute on delete plug, update the linked count
    Returns: None

    """
    print("Executing on destroy plug")
    if cache_holder.lock_callbacks:
        return

    try:
        cache_holder.lock_callbacks = True
        node = nuke.thisNode()
        dock_id_knob = node.knob("dock_id")
        _unplug_dependents(node)

        if dock_id_knob and dock_id_knob.value():
            dock_id = dock_id_knob.value()
            cache_holder.docks_cache.pop(_rid(dock_id, node), None)
            _unindex_dock(dock_id, node)

    except Exception as error:
        print(f"Failed to destroy dock!, Error: {error}")

    finally:
        cache_holder.lock_callbacks = False


def _unplug_dependents(node: nuke.Node) -> None:
    dependents = node.dependent()
    for dependent in dependents:
        if is_plug_node(dependent):
            dependent.setInput(0, None)
            _update_error_tile_color(dependent)


def on_plug_knob_changed() -> None:
    """
    on plug node's knob change callback
    Returns: None

    """
    if not nuke.GUI:
        return

    if cache_holder.lock_callbacks:
        return

    knob = nuke.thisKnob()
    knob_name = knob.name()

    if knob_name in ("xpos", "ypos", "selected"):
        return

    print("Plug callback executed!", knob_name)

    try:
        cache_holder.lock_callbacks = True
        node = nuke.thisNode()

        if node.knob('color') and knob_name == "tile_color":
            node["color"].setValue(str(_tile_color(node)))
            return

        if knob_name == "inputChange":
            in_node = node.input(0)
            if not in_node:
                dock = find_dock_by_id(node["dock_id"].value(), node)
                if not dock:
                    node.setInput(0, None)
                    return

                in_node = dock.node
                node.setInput(0, in_node)
            if in_node:
                if not is_dock_node(in_node):
                    node.setInput(0, None)
                    _update_error_tile_color(node)

                if in_node.knob('color') and node["tile_color"].value() != in_node["tile_color"].value():
                    color = in_node["color"].value() or nuke.defaultNodeColor(
                        in_node.Class()
                    )
                    node["tile_color"].setValue(int(color))
                    node["color"].setValue(str(color) or "0")

                if in_node.knob('dock_name') and node["dock_name"].value() != in_node["dock_name"].value():
                    node["dock_name"].setValue(in_node["dock_name"].value())

                if in_node.knob('dock_id') and node["dock_id"].value() != in_node["dock_id"].value():
                    old_dock_id = node["dock_id"].value()
                    node["dock_id"].setValue(in_node["dock_id"].value())
                    node["node_type"].setValue(in_node["node_type"].value())
                    node["node_name"].setValue(in_node["node_name"].value())
                    node["tags"].setValue(in_node["tags"].value())
                    if "backdrop_name" in in_node.knobs():
                        node["backdrop_name"].setValue(
                            in_node["backdrop_name"].value()
                        )
                    node["autolabel"].setValue(_set_label(in_node['node_type'].value()))

                    if old_dock_id in cache_holder.plug_index:
                        cache_holder.plug_index.get(_rid(old_dock_id, node), set()).discard(node)
                    cache_holder.plug_index.setdefault(_rid(in_node['dock_id'].value(), node), set()).add(node)

    except Exception as error:
        print(f"Plug knob changed callback failed, ERROR: {str(error)}")

    finally:
        cache_holder.lock_callbacks = False


def on_dock_knob_changed() -> None:
    """
    on dock node's knob change callback.
    Returns: None

    """
    if not nuke.GUI:
        return

    if cache_holder.lock_callbacks:
        return

    knob = nuke.thisKnob()
    knob_name = knob.name()

    if knob_name in ("xpos", "ypos", "selected"):
        return

    print("Dock callback executed!", knob_name)

    try:
        cache_holder.lock_callbacks = True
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
            for plug in get_sibling_plugs(dock_id, node):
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
        cache_holder.lock_callbacks = False


def _connect_plug_to_dock(plug_node: nuke.Node, dock_node: nuke.Node) -> None:
    """
    connect plug node to the dock node and adopts dock_id, tile_color.
    Args:
        plug_node: plug node
        dock_node: dock node

    Returns: None

    """
    in_node = plug_node.input(0)
    if in_node and in_node is dock_node:
        return

    plug_node.setInput(0, dock_node)
    _increment_linked_count(dock_node)
    plug_node['note_font_color'].setValue(0)
    _transfer_tile_color(dock_node, plug_node)


def _find_docks_by_name(dock_name: str, context_node: nuke.Node | None = None) -> List[nuke.Node]:
    """
    find dock nodes by dock name.
    Args:
        dock_name: dock name to search
        context_node: context node

    Returns: list of dock nodes

    """
    if not cache_holder.docks_cache:
        rebuild_dock_cache()

    prefix = f'{_group_context_key(context_node)}:'
    matches = []
    for dock_id, node in cache_holder.docks_cache.items():
        if not dock_id.startswith(prefix):
            continue

        if not _is_node_valid(node):
            continue

        if node.knob('dock_name') and node.knob('dock_name').value() == dock_name:
            matches.append(node)

    return matches


def _create_dot_node(node: nuke.Node | None = None, group: nuke.Node | None = None) -> nuke.Node:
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
                knob.Class() == "Tab_Knob" and knob.name() != f"tab_{APP_NAME}"
        ):
            knob.setFlag(0x0000000000000400)


@undoable
def _add_dock_knobs(node: nuke.Node, is_plug=False) -> None:
    """
    add dock knobs
    Args:
        node: dot node

    Returns: None

    """

    tab = nuke.Tab_Knob(f"tab_{APP_NAME}", APP_NAME)
    node.addKnob(tab)

    for knob_name, label in DEFAULT_KNOBS_TO_ADD.items():
        if knob_name == "linked_count":
            if is_plug:
                continue
            int_knob = nuke.Int_Knob(knob_name, label, 0)
            node.addKnob(int_knob)

        elif knob_name == 'auto_reconnect_by_name' and not is_plug:
            continue

        elif knob_name == 'auto_reconnect_by_name' and is_plug:
            auto_reconnect_knob = nuke.Boolean_Knob("auto_reconnect_by_name", "Auto-Reconnect by name if broken")
            auto_reconnect_knob.setValue(AUTO_RECONNECT_BY_NAME)
            node.addKnob(auto_reconnect_knob)

        else:
            string = nuke.String_Knob(knob_name, label)
            node.addKnob(string)


def _get_selected_dock_or_plug() -> Tuple[Optional[nuke.Node], Optional[str]]:
    """
    get the selected dock/plug node
    Returns: node, dock_id

    """
    selected_nodes = nuke.selectedNodes()
    if not selected_nodes:
        return None, None

    node = selected_nodes[-1]
    identifier = node.knob("identifier")
    if not identifier or identifier.value() not in (Identifier.DOCK, Identifier.PLUG):
        return None, None

    dock_id_knob = node.knob("dock_id")
    return node, dock_id_knob.value() if dock_id_knob else None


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

    Returns: None

    """

    node["dock_id"].setValue(id_)
    node["identifier"].setValue(Identifier.DOCK.value)
    node["dock_name"].setValue(title)
    node["tags"].setValue(tag)
    node["node_type"].setValue(node_type)
    node["node_name"].setValue(node_name)
    node["color"].setValue(tile_color)
    node["knobChanged"].setValue(_compose_callback('on_dock_knob_changed'))
    node["onCreate"].setValue(_compose_callback('on_create_dock'))
    node["onDestroy"].setValue(_compose_callback('on_destroy_dock'))
    node["autolabel"].setValue("nuke.thisNode()['dock_name'].value()")

    _set_disabled(node)


def _compose_callback(function_name: str) -> str:
    """
    compose callback string
    Args:
        function_name: function name

    Returns: callback string

    """
    return f"""try:
    import actions;actions.{function_name}()
except:
    pass"""


def _set_plug_knobs_values(dot_node: nuke.Node, dock_node: nuke.Node) -> None:
    """
    set plug knob values (transfer from  dock node)
    Args:
        dot_node: plug node
        dock_node: dock node

    Returns: None

    """
    for knob_name in DEFAULT_KNOBS_TO_ADD:
        if knob_name in ("linked_count", 'auto_reconnect_by_name'):
            continue

        if knob_name == "identifier":
            dot_node[knob_name].setValue(Identifier.PLUG)
            continue

        dot_node[knob_name].setValue(dock_node[knob_name].value())

    dot_node["onCreate"].setValue(_compose_callback('on_create_plug'))
    dot_node["onDestroy"].setValue(_compose_callback('on_destroy_plug'))
    dot_node["knobChanged"].setValue(_compose_callback('on_plug_knob_changed'))
    dot_node["autolabel"].setValue(_set_label(dock_node['node_type'].value()))
    dot_node["hide_input"].setValue(True)
    _set_disabled(dot_node)


def _set_disabled(node: nuke.Node) -> None:
    """
    set default knob disabled
    Args:
        node: node

    Returns: None

    """

    for key in DEFAULT_KNOBS_TO_ADD:
        if node.knob(key) and key != 'auto_reconnect_by_name':
            node[key].setEnabled(False)


def _remove_class_int(node_class: str) -> str:
    """
    remove any int in class name suffix.
    Args:
        node_class: node class name

    Returns: node class name

    """
    pattern = re.compile(r"^[A-Za-z]+\d$")
    if re.match(pattern, node_class):
        return node_class[:-1]

    return node_class


def _set_label(node_class: str) -> str:
    """
    generate label icon
    Args:
        node_class:  node class name

    Returns: src label icon

    """
    try:
        return f"\"<img src='{_remove_class_int(node_class)}.png'>\" + nuke.thisNode().knob('dock_name').value()"
    except Exception:
        return ''


def _increment_linked_count(dock: nuke.Node | Dock) -> None:
    """
    increment linked count
    Args:
        dock: dock node / Dock

    Returns: None

    """
    try:
        if isinstance(dock, nuke.Node):
            dock["linked_count"].setValue(dock["linked_count"].value() + 1)
        elif isinstance(dock, Dock):
            dock.node['linked_count'].setValue(dock.linked_count + 1)
    except Exception:
        print('Failed to increment linked count!')


def _decrement_linked_count(dock: nuke.Node | Dock) -> None:
    """
    decrement linked count
    Args:
        dock: dock node / Dock

    Returns: None

    """
    try:
        if isinstance(dock, nuke.Node):
            value = dock["linked_count"].value() - 1 if dock["linked_count"].value() > 0 else 0
            dock["linked_count"].setValue(value)

        elif isinstance(dock, Dock):
            value = dock.linked_count - 1 if dock.linked_count > 0 else 0
            dock.node['linked_count'].setValue(value)

    except Exception:
        print('Failed to increment linked count!')


def _node_to_dock(node: nuke.Node) -> Dock:
    """
    extract knob values from a Nuke node into a Dock instance.
    Args:
        node: in node

    Returns: Dock

    """
    tags_val = node["tags"].value() if "tags" in node.knobs() else ""
    tags = [tag.strip() for tag in tags_val.split(",") if tag.strip()]

    knobs = node.knobs()

    return Dock(
        dock_id=node["dock_id"].value() if "dock_id" in knobs else "",
        dock_name=node["dock_name"].value() if "dock_name" in knobs else "",
        node_type=node["node_type"].value() if "node_type" in knobs else "",
        tags=tags,
        backdrop=node["backdrop_name"].value() if "backdrop_name" in knobs else "",
        color=node["color"].value() if "color" in knobs else 0,
        linked_count=int(node["linked_count"].value()) if "linked_count" in knobs else 0,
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
        return nuke.toNode(node.fullName()) == node
    except (RuntimeError, SystemError, ValueError):
        return False
