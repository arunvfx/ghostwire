import controller
from ui import main_ui


def main():
    view = main_ui.DockAndPlug()
    main.dp_controller = controller.DPController(view)
    main.dp_controller.startup()
