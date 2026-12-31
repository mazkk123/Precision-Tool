"""Maya plug-in: draws Precision Tool labels in Viewport 2.0.

Registers a locator whose draw override rebuilds the labels on every redraw.
Labels are never scene nodes, so they follow transforms, deformation and
playback, and cost nothing when the viewport is idle.
"""
import traceback

import maya.api.OpenMaya as om
import maya.api.OpenMayaRender as omr
import maya.api.OpenMayaUI as omui

from precision_tool import core, mesh, state


def maya_useNewAPI():
    """Tells Maya this plug-in uses the Python API 2.0."""


class OverlayNode(omui.MPxLocatorNode):
    NAME = 'ppcOverlay'
    ID = om.MTypeId(0x0007F7C1)  # range reserved for internal/local use
    CLASSIFICATION = 'drawdb/geometry/ppcOverlay'
    REGISTRANT = 'ppcOverlayPlugin'

    @staticmethod
    def creator():
        return OverlayNode()

    @staticmethod
    def initialize():
        pass


class OverlayData(om.MUserData):
    def __init__(self):
        super(OverlayData, self).__init__()
        self.labels = []
        self.font_size = 14
        self.background = True
        self.on_top = True


def _view(camera_path, frame_context):
    matrix = frame_context.getMatrix(omr.MFrameContext.kViewProjMtx)
    camera = camera_path.inclusiveMatrix()
    direction = om.MVector(*[-camera.getElement(2, c) for c in range(3)])
    direction.normalize()
    _, _, width, height = frame_context.getViewportDimensions()
    return core.View(
        [matrix.getElement(r, c) for r in range(4) for c in range(4)],
        width, height,
        tuple(camera.getElement(3, c) for c in range(3)),
        (direction.x, direction.y, direction.z),
        om.MFnCamera(camera_path).isOrtho())


class OverlayDrawOverride(omr.MPxDrawOverride):

    @staticmethod
    def creator(obj):
        return OverlayDrawOverride(obj)

    def __init__(self, obj):
        # Always dirty: prepareForDraw runs on each redraw.
        super(OverlayDrawOverride, self).__init__(obj, None, True)

    def supportedDrawAPIs(self):
        return omr.MRenderer.kAllDevices

    def isBounded(self, objPath, cameraPath):
        return False  # labels may be anywhere, never frustum-cull the node

    def boundingBox(self, objPath, cameraPath):
        return om.MBoundingBox()

    def hasUIDrawables(self):
        return True

    def prepareForDraw(self, objPath, cameraPath, frameContext, oldData):
        data = oldData if isinstance(oldData, OverlayData) else OverlayData()
        data.labels = []
        settings = state.settings
        data.font_size = settings.font_size
        data.background = settings.background
        data.on_top = settings.depth_mode != core.DEPTH_OCCLUDE
        total, sampled, error = 0, False, ''
        try:
            if settings.enabled and settings.fields and state.targets:
                components, total, sampled = mesh.read_targets(
                    state.targets, settings)
                data.labels = core.layout(
                    components, _view(cameraPath, frameContext), settings)
        except Exception as exc:  # an escaping error would repeat every redraw
            error = '{0}: {1}'.format(type(exc).__name__, exc)
            if error != state.stats['error']:
                om.MGlobal.displayError('Precision Tool: ' + error)
                traceback.print_exc()
        state.stats.update(shown=len(data.labels), total=total,
                           sampled=sampled, error=error)
        return data

    def addUIDrawables(self, objPath, drawManager, frameContext, data):
        if not isinstance(data, OverlayData) or not data.labels:
            return
        # Non-selectable, so clicking a label picks the mesh underneath.
        drawManager.beginDrawable(omr.MUIDrawManager.kNonSelectable, 0)
        drawManager.setFontSize(data.font_size)
        drawManager.setFontWeight(omr.MUIDrawManager.kWeightBold)
        drawManager.setPointSize(max(4.0, data.font_size * 0.35))
        # beginDrawInXray only affects MUIDrawManager.mesh(), not text, so
        # labels that must stay on top are drawn in screen space instead.
        if data.on_top:
            draw_point, draw_text = drawManager.point2d, drawManager.text2d
        else:
            draw_point, draw_text = drawManager.point, drawManager.text
        for label in data.labels:
            # Dim towards dark grey as well as by alpha, so faded labels
            # still read on light backgrounds.
            s = label.strength
            position = (om.MPoint(label.pixel[0], label.pixel[1], 0.0)
                        if data.on_top else om.MPoint(*label.position))
            size = backing = None
            if data.background:
                size = list(label.size)
                backing = om.MColor((0.06, 0.06, 0.07, 0.8 * s))
            drawManager.setColor(om.MColor(
                [c * s + 0.25 * (1.0 - s) for c in core.COLORS[label.kind]]
                + [0.35 + 0.65 * s]))
            draw_point(position)
            draw_text(position, label.text, omr.MUIDrawManager.kCenter,
                      size, backing, True)  # True: text changes often
        drawManager.endDrawable()


def initializePlugin(obj):
    plugin = om.MFnPlugin(obj, 'Precision Tool', '2.0')
    plugin.registerNode(
        OverlayNode.NAME, OverlayNode.ID, OverlayNode.creator,
        OverlayNode.initialize, om.MPxNode.kLocatorNode,
        OverlayNode.CLASSIFICATION)
    omr.MDrawRegistry.registerDrawOverrideCreator(
        OverlayNode.CLASSIFICATION, OverlayNode.REGISTRANT,
        OverlayDrawOverride.creator)


def uninitializePlugin(obj):
    omr.MDrawRegistry.deregisterDrawOverrideCreator(
        OverlayNode.CLASSIFICATION, OverlayNode.REGISTRANT)
    om.MFnPlugin(obj).deregisterNode(OverlayNode.ID)
