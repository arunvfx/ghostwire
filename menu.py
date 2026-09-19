import nuke

import main

m = nuke.menu('Nuke')
ng = nuke.menu('Node Graph')
m.addCommand('GhostWire/Create Dock ( Ctrl+Alt+D )', lambda: main.main(popup=False))
ng.addCommand('GhostWire/Create Dock', lambda: main.main(popup=True), "Ctrl+Alt+D")
# nuke.addOnScriptLoad(actions.rebuild_dock_cache)
