import controller
from ui import main_ui

_dp_controller = None


def main(popup=True):
    global _dp_controller
    view = main_ui.DockAndPlug()
    view.set_context(popup=popup)
    _dp_controller = controller.GhostwireWireController(view)

    _dp_controller.startup()
