import controller

from .ui import main_ui


def run():
    view = main_ui.DockAndPlug()
    run.dp_controller = controller.DPController(view)
    run.dp_controller.startup()
