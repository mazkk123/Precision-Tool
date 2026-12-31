"""Launches Precision Tool.

Run this file from Maya's Script Editor (File > Open Script, then execute),
or drag install.py into the viewport to get a shelf button instead.
"""
import os
import sys


def launch():
    try:
        folder = os.path.dirname(os.path.abspath(__file__))
    except NameError:  # code pasted into the Script Editor has no __file__
        folder = None
    if folder and folder not in sys.path:
        sys.path.insert(0, folder)
    try:
        import precision_tool
    except ImportError:
        raise ImportError(
            'Precision Tool is not on the Python path. Drag install.py into '
            'the Maya viewport to install it.')
    precision_tool.show()


if __name__ == '__main__':
    launch()
