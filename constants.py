"""
module: constants.py

description:

"""

# -----------------------------------------------------------
# Built-in modules
# -----------------------------------------------------------
from enum import Enum

# -----------------------------------------------------------
# Third-party modules
# -----------------------------------------------------------


# -----------------------------------------------------------
# internal modules
# -----------------------------------------------------------


APP_NAME = 'GhostWire'


class Identifier(str, Enum):
    DOCK = "DOCK"
    PLUG = "PLUG"
    HELPER = "HELPER"


DEFAULT_KNOBS_TO_ADD = {
    "dock_id": "id",
    "identifier": "identifier",
    "dock_name": "name",
    "node_type": "type",
    "tags": "tags",
    "node_name": "node name",
    "color": "color",
    "linked_count": "linked count",
    "backdrop_name": "backdrops",
    "auto_reconnect_by_name": "Auto-Reconnect by name if broken"
}

DOT_FONT_SIZE = 16
BACKDROP_LABEL_MAX_LENGTH = 50
ALL_FILTER = "All"
AUTO_RECONNECT_BY_NAME = True

EXCLUDED_NODES = ("BackdropNode", "Viewer", "StickyNote")

DOT_DEFAULT_KNOBS = {
    "label",
    "note_font",
    "note_font_size",
    "note_font_color",
    "hide_input",
}

READ_NODES = ("Read", "DeepRead", "GeoImport", "ReadGeo2")
CONTAINER_NODES = ('Group', 'LiveGroup', 'Precomp')
