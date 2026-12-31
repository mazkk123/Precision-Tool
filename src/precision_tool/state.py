"""State shared by the UI controller and the viewport plug-in.

The plug-in is loaded by Maya as its own module, so both sides meet here.
"""
from . import core

settings = core.Settings()

# List of (MDagPath, {kind: indices or None}); None means every component.
targets = []

# What the last redraw did, shown in the UI.
stats = {'shown': 0, 'total': 0, 'sampled': False, 'error': ''}
