from enum import Enum


class Identifier(str, Enum):
    DOCK = "dock"
    PLUG = "plug"


DEFAULT_KNOBS_TO_ADD = {
    'id_dock': 'id',
    'identifier': 'identifier',
    'dock_name': 'name',
    'class': 'class',
    'tags': 'tags',
    'backdrop_name': 'backdrop',
    'color': 'color'
}
