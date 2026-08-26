from enum import Enum


class Identifier(str, Enum):
    DOCK = "DOCK"
    PLUG = "PLUG"


DEFAULT_KNOBS_TO_ADD = {
    "dock_id": "id",
    "identifier": "identifier",
    "dock_name": "name",
    "node_type": "type",
    "tags": "tags",
    "backdrop_name": "backdrop",
    "color": "color",
    "linked_count": "linked count",
}
