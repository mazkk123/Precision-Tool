"""Runs the Maya-facing code against a small fake of the Maya API.

This catches logic errors and typos. It does not prove that Maya itself
behaves like the fake; see "Checking in Maya" in the README for that.
"""
import os
import sys
import types
import unittest
from unittest import mock

SRC = os.path.join(os.path.dirname(__file__), '..', 'src')
sys.path.insert(0, SRC)


class Vec(object):
    def __init__(self, x=0, y=0, z=0, w=1):
        self.x, self.y, self.z = x, y, z

    def normalize(self):
        n = (self.x ** 2 + self.y ** 2 + self.z ** 2) ** 0.5
        self.x, self.y, self.z = self.x / n, self.y / n, self.z / n


class Matrix(object):
    def __init__(self, rows):
        self.rows = rows

    def getElement(self, r, c):
        return self.rows[r][c]


class Path(object):
    def __init__(self):
        self.offset = 0.0
        self.valid = self.visible = True

    def isValid(self):
        return self.valid

    def isVisible(self):
        return self.visible

    def fullPathName(self):
        return '|quad|quadShape'


class Mesh(object):
    """Two quads in the XY plane sharing an edge."""
    pts = [(-.5, 0, 0), (0, 0, 0), (.5, 0, 0),
           (-.5, .5, 0), (0, .5, 0), (.5, .5, 0)]
    faces = [(0, 1, 4, 3), (1, 2, 5, 4)]
    edges = [(0, 1), (1, 4), (4, 3), (3, 0), (1, 2), (2, 5), (5, 4)]
    numVertices, numEdges, numPolygons, numFaceVertices = 6, 7, 2, 8

    def __init__(self, path):
        self.path = path

    def getPoints(self, space):
        dx = self.path.offset if space == 'world' else 0
        return [Vec(x + dx, y, z) for x, y, z in self.pts]

    def getVertexNormals(self, weighted, space):
        return [Vec(0, 0, 1)] * 6

    def getPolygonNormal(self, i, space):
        return Vec(0, 0, 1)

    def getFaceVertexNormal(self, face, vertex, space):
        assert vertex in self.faces[face]
        return Vec(0, 0, 1)

    def getVertices(self):
        return [4, 4], [v for f in self.faces for v in f]

    def getPolygonVertices(self, i):
        return self.faces[i]

    def getEdgeVertices(self, i):
        return self.edges[i]


def fake_modules():
    om = mock.MagicMock()
    om.MFnMesh = Mesh
    om.MSpace = types.SimpleNamespace(kWorld='world', kObject='object')
    om.MVector = om.MPoint = Vec
    om.MColor = tuple
    om.MUserData = type('MUserData', (object,), {})
    om.MDistance.return_value.asUnits.return_value = 1.0
    om.MFnCamera.return_value.isOrtho.return_value = True
    omr, omui = mock.MagicMock(), mock.MagicMock()
    omr.MPxDrawOverride = type(
        'MPxDrawOverride', (object,), {'__init__': lambda self, *a: None})
    omui.MPxLocatorNode = type('MPxLocatorNode', (object,), {})
    cmds = mock.MagicMock()
    api = types.ModuleType('maya.api')
    api.OpenMaya, api.OpenMayaRender, api.OpenMayaUI = om, omr, omui
    maya = types.ModuleType('maya')
    maya.api, maya.cmds = api, cmds
    return {'maya': maya, 'maya.api': api, 'maya.cmds': cmds,
            'maya.api.OpenMaya': om, 'maya.api.OpenMayaRender': omr,
            'maya.api.OpenMayaUI': omui}


class FakeMayaTest(unittest.TestCase):

    def setUp(self):
        for name in list(sys.modules):
            if name.startswith('precision_tool'):
                del sys.modules[name]
        patch = mock.patch.dict(sys.modules, fake_modules())
        patch.start()
        self.addCleanup(patch.stop)
        from precision_tool import core, mesh, ppc_overlay, state
        self.core, self.mesh = core, mesh
        self.plugin, self.state = ppc_overlay, state
        self.settings = state.settings
        self.path = Path()

    def collect(self, picks=None):
        return self.mesh.MeshReader(self.path).collect(self.settings, picks)

    def draw(self):
        frame, camera = mock.MagicMock(), mock.MagicMock()
        frame.getMatrix.return_value = Matrix(
            [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, -.01, 0], [0, 0, 0, 1]])
        frame.getViewportDimensions.return_value = (0, 0, 800, 800)
        camera.inclusiveMatrix.return_value = Matrix(
            [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 10, 1]])
        override = self.plugin.OverlayDrawOverride(None)
        data = override.prepareForDraw(None, camera, frame, None)
        manager = mock.MagicMock()
        override.addUIDrawables(None, manager, frame, data)
        return data, manager

    def test_all_kinds(self):
        self.settings.fields = set(
            (k, f) for k, fs in self.core.FIELDS.items() for f in fs)
        components, total, sampled = self.collect()
        self.assertEqual((total, sampled), (6 + 7 + 2 + 8, False))
        by_id = dict(((c.kind, c.index), c) for c in components)
        self.assertEqual(len(by_id), total)
        edge = by_id['edge', 0]
        self.assertAlmostEqual(edge.values['length'], 0.5)
        self.assertEqual(edge.values['position'], (-.25, 0, 0))
        self.assertEqual(by_id['face', 1].anchor, (.25, .25, 0))
        self.assertIn(('vertexFace', (5, 1)), by_id)

    def test_picks_drop_stale_components(self):
        self.settings.fields = {('vertex', 'index'), ('vertexFace', 'normal')}
        components, total, _ = self.collect(
            {'vertex': [2, 99], 'vertexFace': [(5, 1), (5, 0), (0, 9)]})
        self.assertEqual([c.index for c in components], [2, (5, 1)])
        self.assertEqual(total, 2)

    def test_labels_follow_the_object(self):
        self.settings.fields = {('vertex', 'position')}
        self.state.targets = [(self.path, {'vertex': [1]})]
        before, _ = self.draw()
        self.path.offset = 0.25
        after, _ = self.draw()
        self.assertEqual(before.labels[0].text, '(0.00, 0.00, 0.00)')
        self.assertEqual(after.labels[0].text, '(0.25, 0.00, 0.00)')
        self.assertAlmostEqual(after.labels[0].anchor[0], 0.25)

        self.settings.space = self.core.SPACE_OBJECT
        local, _ = self.draw()
        self.assertEqual(local.labels[0].text, '(0.00, 0.00, 0.00)')
        self.assertAlmostEqual(local.labels[0].anchor[0], 0.25)

    def test_depth_modes(self):
        self.settings.fields = {('vertex', 'index')}
        self.state.targets = [(self.path, None)]
        for mode, on_top in (('fade', True), ('xray', True),
                             ('occlude', False)):
            self.settings.depth_mode = mode
            data, manager = self.draw()
            self.assertEqual(manager.text2d.call_count, 6 if on_top else 0)
            self.assertEqual(manager.text.call_count, 0 if on_top else 6)
            # Has no effect on text in Maya, so relying on it is a bug.
            manager.beginDrawInXray.assert_not_called()
            # Labels must not steal clicks from the mesh.
            manager.beginDrawable.assert_called_once_with(
                self.plugin.omr.MUIDrawManager.kNonSelectable, 0)

    def test_deleted_or_hidden_mesh_is_skipped(self):
        self.settings.fields = {('vertex', 'index')}
        self.state.targets = [(self.path, None)]
        for name in ('valid', 'visible'):
            setattr(self.path, name, False)
            self.assertEqual(self.draw()[0].labels, [])
            setattr(self.path, name, True)

    def test_draw_error_is_reported_not_raised(self):
        self.settings.fields = {('vertex', 'index')}
        self.state.targets = [(self.path, None)]
        with mock.patch.object(self.mesh, 'read_targets',
                               side_effect=RuntimeError('boom')), \
                mock.patch('traceback.print_exc'):
            self.draw()
        self.assertIn('boom', self.state.stats['error'])
        self.draw()
        self.assertEqual(self.state.stats['error'], '')

    def test_node_names(self):
        from precision_tool.controller import clean_name
        self.assertEqual(clean_name(' my label.1 '), 'my_label_1')
        self.assertEqual(clean_name('1a'), '_1a')
        self.assertEqual(clean_name(''), 'annotation')

    def test_plugin_registers(self):
        self.plugin.initializePlugin(None)
        self.plugin.uninitializePlugin(None)


if __name__ == '__main__':
    unittest.main()
