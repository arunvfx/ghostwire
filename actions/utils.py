from __future__ import annotations

from functools import lru_cache

import nuke


@lru_cache(28)
def tags_default():

    def get_menu_classes(menu, path="", result={}):
        """Recursively collect {full_menu_path: node_class} from a menu"""
        for item in menu.items():
            full_path = f"{path}/{item.name()}"
            tag = full_path.split("/")[1]
            if isinstance(item, nuke.Menu):
                result.setdefault(tag, set())
                get_menu_classes(item, full_path, result)
            else:
                result[tag].add(item.name())

        return result

    nodes_menu = nuke.menu("Nodes")
    tags: dict[str, list] = get_menu_classes(nodes_menu)
