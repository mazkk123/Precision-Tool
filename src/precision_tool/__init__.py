"""Precision Tool: live component labels in the Maya viewport."""

__version__ = '2.0.0'

_window = None


def show():
    """Open the tool, replacing a window that is already open."""
    global _window
    import maya.OpenMayaUI as omui1
    from .controller import Controller
    from .qt import QtWidgets, wrapInstance
    from .ui import PrecisionToolWindow

    close()
    pointer = omui1.MQtUtil.mainWindow()
    parent = (wrapInstance(int(pointer), QtWidgets.QWidget)
              if pointer else None)
    controller = Controller()
    controller.start()
    _window = PrecisionToolWindow(controller, parent)
    _window.show()
    return _window


def close():
    global _window
    window, _window = _window, None
    if window is not None:
        try:
            window.close()
        except RuntimeError:
            pass  # Qt already deleted it when the user closed the window
