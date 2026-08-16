import nuke

import main


m = nuke.menu('Nuke')
m.addCommand('Arun/Dock', main.main, "Ctrl+Tab")