from __future__ import annotations
from dataclasses import dataclass
import uuid

import nuke

import constants


@dataclass()
class DockNode:



def get_selected_node():
    return nuke.selectedNode()


def is_dock_active(node):
    if node.knob('identifier') and node.knob('identifier').value() == constants.Identifier.DOCK:
        return True

    return False


def create_dock():
    node = get_selected_node()
    if is_dock_active(node):
        return

    knobs_to_add(node)



def knobs_to_add(node: nuke.Node) -> None:
    tab = nuke.Tab_Knob('ghostwire', 'GhostWire')
    node.addKnob(tab)

    for knob_name, label in constants.DEFAULT_KNOBS_TO_ADD.items():
        if knob_name == 'color':
            knob = nuke.Int_Knob(knob_name, label)
        else:
            knob = nuke.String_Knob(knob_name, label)
        node.addKnob(knob)


def set_dock_knob(node: nuke.Node) -> None:
    node['id_dock'].setValue(uuid.uuid4().hex)
    node['identifier'].setValue(constants.Identifier.DOCK.value)
    node['dock_name'].setValue(node.name())
    node['tags'].setValue(node.name())
    node['backdrop_name'].setValue(node.name())
    node['color'].setValue(node['tile_color'].value() or nuke.defaultNodeColor(node.Class()))
