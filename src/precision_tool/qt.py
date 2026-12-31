"""Qt binding shim: PySide6 for Maya 2025+, PySide2 for Maya 2022-2024."""
try:
    from PySide6 import QtCore, QtGui, QtWidgets
    from shiboken6 import wrapInstance
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets
    from shiboken2 import wrapInstance

__all__ = ['QtCore', 'QtGui', 'QtWidgets', 'wrapInstance']
