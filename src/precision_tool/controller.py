"""Connects the UI to Maya: plug-in, overlay node, callbacks, annotations."""
import os
import re
from contextlib import contextmanager

import maya.api.OpenMaya as om
import maya.api.OpenMayaUI as omui
import maya.cmds as cmds

from . import core, mesh, state

PLUGIN = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      'ppc_overlay.py')
PLUGIN_NAME = 'ppc_overlay'
NODE_TYPE = 'ppcOverlay'
NODE_NAME = 'precisionToolOverlay'
OPTION_VAR = 'precisionToolSettings'
TAG = 'precisionToolAnnotation'


@contextmanager
def _untracked():
    """Edit the scene without touching the undo queue or modified flag."""
    modified = cmds.file(query=True, modified=True)
    undo = cmds.undoInfo(query=True, state=True)
    cmds.undoInfo(stateWithoutFlush=False)
    try:
        yield
    finally:
        cmds.undoInfo(stateWithoutFlush=undo)
        cmds.file(modified=modified)


@contextmanager
def _undo_chunk(name):
    cmds.undoInfo(openChunk=True, chunkName=name)
    try:
        yield
    finally:
        cmds.undoInfo(closeChunk=True)


class Controller(object):

    def __init__(self):
        self.settings = state.settings = core.Settings.from_json(
            cmds.optionVar(query=OPTION_VAR)
            if cmds.optionVar(exists=OPTION_VAR) else None)
        self.settings.enabled = True
        self.pinned = False
        self.on_targets_changed = None
        self._callbacks = []

    # Lifetime -----------------------------------------------------------
    def start(self):
        if not cmds.pluginInfo(PLUGIN_NAME, query=True, loaded=True):
            cmds.loadPlugin(PLUGIN, quiet=True)
        add = om.MEventMessage.addEventCallback
        self._callbacks = [
            add('SelectionChanged', self._selection_changed),
            add('NewSceneOpened', self._scene_changed),
            add('SceneOpened', self._scene_changed),
        ]
        self._ensure_node()
        self.update_targets()

    def stop(self):
        for callback in self._callbacks:
            om.MMessage.removeCallback(callback)
        self._callbacks = []
        state.targets = []
        cmds.optionVar(stringValue=(OPTION_VAR, self.settings.to_json()))
        self._delete_nodes()
        self.refresh()

    # Overlay ------------------------------------------------------------
    def _ensure_node(self):
        if cmds.ls(type=NODE_TYPE):
            return
        with _untracked():
            transform = cmds.createNode(
                'transform', name=NODE_NAME, skipSelect=True)
            shape = cmds.createNode(
                NODE_TYPE, name=NODE_NAME + 'Shape', parent=transform,
                skipSelect=True)
            # Labels are drawn in world space, so the node must stay put.
            for attr in ('translate', 'rotate', 'scale'):
                cmds.setAttr(transform + '.' + attr, lock=True)
            cmds.setAttr(transform + '.hiddenInOutliner', True)
            nodes = om.MSelectionList().add(transform).add(shape)
            for i in range(2):  # never save the overlay into the scene
                om.MFnDependencyNode(
                    nodes.getDependNode(i)).setDoNotWrite(True)

    def _delete_nodes(self):
        shapes = cmds.ls(type=NODE_TYPE, long=True) or []
        if shapes:
            with _untracked():
                cmds.delete(cmds.listRelatives(
                    shapes, parent=True, fullPath=True))

    def refresh(self):
        omui.M3dView.scheduleRefreshAllViews()

    def settings_changed(self):
        self._ensure_node()
        self.update_targets()

    # Targets ------------------------------------------------------------
    def _selection_changed(self, *_):
        if not self.pinned:
            self.update_targets()

    def _scene_changed(self, *_):
        state.targets = []
        self.pinned = False
        self._ensure_node()
        self.update_targets()

    def set_pinned(self, pinned):
        self.pinned = pinned
        self.update_targets()

    def update_targets(self):
        if not self.pinned:
            state.targets = mesh.selected_targets(self.settings.scope)
        self.refresh()
        if self.on_targets_changed:
            self.on_targets_changed()

    def target_names(self):
        names = []
        for path, _ in state.targets:
            if path.isValid():
                transform = om.MDagPath(path)
                transform.pop()
                names.append(transform.partialPathName())
        return names

    def stats(self):
        return state.stats

    # Annotations --------------------------------------------------------
    def bake(self, name):
        """Create real annotation nodes, parented so they follow the mesh."""
        name = clean_name(name)
        fields = dict((k, self.settings.active_fields(k))
                      for k in core.KINDS)
        selection = cmds.ls(selection=True, long=True)
        created = 0
        unit = om.MDistance(1.0, om.MDistance.internalUnit()).asUnits(
            om.MDistance.uiUnit())
        with _undo_chunk('Bake annotations'):
            for path, picks in state.targets:
                if not path.isValid():
                    continue
                components, _, _ = mesh.MeshReader(path).collect(
                    self.settings, picks)
                room = self.settings.max_labels - created
                if room <= 0 or not components:
                    continue
                parent = om.MDagPath(path)
                parent.pop()
                group = cmds.group(empty=True, name=name + '_grp',
                                   parent=parent.fullPathName())
                cmds.addAttr(group, longName=TAG, attributeType='bool',
                             defaultValue=True)
                group = cmds.ls(group, long=True)[0]
                for component in components[:room]:
                    shape = cmds.annotate(
                        path.fullPathName(),
                        text=core.format_component(
                            component, fields[component.kind],
                            self.settings.precision),
                        point=[c * unit for c in component.anchor])
                    cmds.setAttr(shape + '.displayArrow', False)
                    node = cmds.listRelatives(
                        shape, parent=True, fullPath=True)[0]
                    node = cmds.parent(node, group)[0]
                    cmds.rename(node, name + '#')
                    created += 1
            if selection:
                cmds.select(selection, replace=True)
            else:
                cmds.select(clear=True)
        return created

    def rename_selected(self, name):
        """Rename selected annotations; other nodes are left alone."""
        name = clean_name(name)
        nodes = []
        for node in cmds.ls(selection=True, long=True):
            if cmds.nodeType(node) == 'annotationShape':
                node = cmds.listRelatives(node, parent=True, fullPath=True)[0]
            if (cmds.listRelatives(node, shapes=True, type='annotationShape',
                                   fullPath=True) and node not in nodes):
                nodes.append(node)
        with _undo_chunk('Rename annotations'):
            for node in nodes:
                cmds.rename(node, name + '#' if len(nodes) > 1 else name)
        return len(nodes)

    def delete_baked(self):
        """Delete only annotation groups this tool created."""
        groups = cmds.ls('*.' + TAG, objectsOnly=True, long=True,
                         recursive=True) or []
        if groups:
            with _undo_chunk('Delete annotations'):
                cmds.delete(groups)
        return len(groups)


def clean_name(name):
    """Make user text safe as a Maya node name."""
    name = re.sub(r'[^A-Za-z0-9_]+', '_', name.strip()) or 'annotation'
    return '_' + name if name[0].isdigit() else name
