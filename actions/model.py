from __future__ import annotations

import re
import uuid
from functools import lru_cache

import nuke

import constants


@lru_cache(28)
def tags_collection() -> dict[str, list[str]]:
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
    for category, nodes in tags_collection().items():
        if node_class in nodes:
            return category


def get_selected_node():
    return nuke.selectedNode()


def is_dock_active(node):
    return bool(
        node.knob("identifier")
        and node.knob("identifier").value() == constants.Identifier.DOCK
    )


def create_dock(title: str, tag: str, id_checked: int = 1):
    selected_node = get_selected_node()
    tile_color = str(selected_node["tile_color"].value() or nuke.defaultNodeColor(selected_node.Class()))

    if is_dock_active(selected_node):
        return

    active_node = selected_node
    if id_checked == 2:
        active_node = nuke.nodes.Dot(xpos=selected_node.xpos() + selected_node.screenWidth() / 2,
                                     ypos=selected_node.ypos() + 100,
                                     autolabel="nuke.thisNode().input(0).name()",
                                     inputs=[selected_node],
                                     tile_color=tile_color,
                                     hide_input=True,
                                     note_font_size=16)

        for knob in active_node.allKnobs():
            knob.setFlag(0x0000000000000400)

        active_node['xpos'].setValue(active_node.xpos() - int(active_node.screenWidth() / 2))

    knobs_to_add(active_node)

    set_dock_knob(
        active_node,
        title,
        tag,
        selected_node.Class(),
        tile_color=tile_color,
    )


def knobs_to_add(node: nuke.Node) -> None:
    tab = nuke.Tab_Knob("ghostwire", "GhostWire")
    node.addKnob(tab)

    for knob_name, label in constants.DEFAULT_KNOBS_TO_ADD.items():
        knob = nuke.String_Knob(knob_name, label)
        node.addKnob(knob)


def is_anchor_exists(node_name: str):
    for node in nuke.allNodes():
        if node.name() == node_name and node.knob('identifier') and node.knob('identifier').value:


def set_dock_knob(node: nuke.Node, title: str, tag: str, node_class: str, backdrop: str = '',
                  tile_color: str = '0') -> None:
    node["id_dock"].setValue(uuid.uuid4().hex)
    node["identifier"].setValue(constants.Identifier.DOCK.value)
    node["dock_name"].setValue(title)
    node["tags"].setValue(tag)
    node["class"].setValue(node_class)
    node["backdrop_name"].setValue(backdrop)
    node["color"].setValue(tile_color)
    node['knobChanged'].setValue('from actions import model;model.on_dock_knob_changed()')

    for i in constants.DEFAULT_KNOBS_TO_ADD.keys():
        node[i].setEnabled(False)


def on_dock_knob_changed():
    if not nuke.GUI:
        return
    node = nuke.thisNode()
    knob = nuke.thisKnob()
    knob_name = knob.name()
    is_dock_dot = node.Class() == 'Dot'

    if knob_name == 'name':
        node["dock_name"].setValue(node.name())
    if knob_name == 'tile_color':
        color = node["tile_color"].value() or nuke.defaultNodeColor(node.Class())
        node['color'].setValue(str(color))
        node['note_font_color'].setValue(color)

    if is_dock_dot:
        in_node = node.input(0)
        color = in_node['tile_color'].value() or nuke.defaultNodeColor(in_node.Class())
        node['tile_color'].setValue(color)
        node['note_font_color'].setValue(color)
        node['color'].setValue(str(color) or '0')
        node['dock_name'].setValue(in_node.name())
