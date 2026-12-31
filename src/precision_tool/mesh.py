"""Reads live mesh data through OpenMaya."""
from bisect import bisect_right

import maya.api.OpenMaya as om

from . import core

_MESH_COMPONENTS = {
    om.MFn.kMeshVertComponent: core.VERTEX,
    om.MFn.kMeshEdgeComponent: core.EDGE,
    om.MFn.kMeshPolygonComponent: core.FACE,
    om.MFn.kMeshVtxFaceComponent: core.VERTEX_FACE,
}


def selected_targets(scope):
    """Turn the active selection into a list of (MDagPath, components)."""
    selection = om.MGlobal.getActiveSelectionList()
    found = {}
    for i in range(selection.length()):
        try:
            path, component = selection.getComponent(i)
        except (RuntimeError, TypeError):
            continue  # not a DAG object
        picked = None
        if not component.isNull():
            kind = _MESH_COMPONENTS.get(component.apiType())
            if kind is None:
                continue
            picked = (kind, _component_elements(kind, component))
        for shape in _mesh_shapes(path):
            entry = found.setdefault(shape.fullPathName(), (shape, {}))
            if picked:
                entry[1].setdefault(picked[0], []).extend(picked[1])

    if scope == core.SCOPE_MESH:
        return [(shape, None) for shape, _ in found.values()]
    return [(shape, picks) for shape, picks in found.values() if picks]


def _component_elements(kind, component):
    if kind == core.VERTEX_FACE:
        return [tuple(e) for e in
                om.MFnDoubleIndexedComponent(component).getElements()]
    return list(om.MFnSingleIndexedComponent(component).getElements())


def _mesh_shapes(path):
    """Visible (non-intermediate) mesh shapes at or directly below a path."""
    if path.hasFn(om.MFn.kMesh) and path.node().hasFn(om.MFn.kMesh):
        return [om.MDagPath(path)]
    shapes = []
    if path.node().hasFn(om.MFn.kTransform):
        for i in range(path.childCount()):
            child = path.child(i)
            if (child.hasFn(om.MFn.kMesh)
                    and not om.MFnDagNode(child).isIntermediateObject):
                shape = om.MDagPath(path)
                shape.push(child)
                shapes.append(shape)
    return shapes


def _xyz(v):
    return v.x, v.y, v.z


def _average(vectors):
    n = float(len(vectors))
    return tuple(sum(v[i] for v in vectors) / n for i in range(3))


class MeshReader(object):
    """Collects components for one mesh shape.

    Points are fetched on every call, so transforms, deformers and tweaks are
    always current. Only edge connectivity is cached, and it is checked
    against the live topology before being reused.
    """

    def __init__(self, path):
        self.path = path
        self._topology = None
        self._face_starts = []
        self._edges = {}

    def collect(self, settings, picks):
        """Return (components, total count, whether the mesh was sampled)."""
        mesh = om.MFnMesh(self.path)
        if not mesh.numVertices:
            return [], 0, False
        world = om.MSpace.kWorld
        space = (world if settings.space == core.SPACE_WORLD
                 else om.MSpace.kObject)
        unit = om.MDistance(1.0, om.MDistance.internalUnit()).asUnits(
            om.MDistance.uiUnit())

        points = mesh.getPoints(world)
        shown = points if space == world else mesh.getPoints(space)
        normals = mesh.getVertexNormals(False, world)
        shown_normals = (normals if space == world
                         else mesh.getVertexNormals(False, space))

        def value(i):
            p = shown[i]
            return p.x * unit, p.y * unit, p.z * unit

        kinds = settings.active_kinds()
        self._check_topology(mesh, kinds)
        counts = {core.VERTEX: mesh.numVertices, core.EDGE: mesh.numEdges,
                  core.FACE: mesh.numPolygons,
                  core.VERTEX_FACE: mesh.numFaceVertices}
        result, total, sampled = [], 0, False

        for kind in kinds:
            if picks is None:
                count = counts[kind]
                indices = core.sample(count)
                if kind == core.VERTEX_FACE:
                    indices = self._vertex_faces(indices)
            else:
                # The selection can outlive a topology change.
                picked = [i for i in picks.get(kind, ())
                          if self._valid(i, kind, counts)]
                count = len(picked)
                indices = [picked[i] for i in core.sample(count)]
            total += count
            sampled = sampled or count > core.MAX_SCAN
            fields = settings.active_fields(kind)

            for i in indices:
                values = {}
                if kind == core.VERTEX:
                    anchor, facing = _xyz(points[i]), _xyz(normals[i])
                    if core.POSITION in fields:
                        values[core.POSITION] = value(i)
                    if core.NORMAL in fields:
                        values[core.NORMAL] = _xyz(shown_normals[i])
                elif kind == core.EDGE:
                    a, b = self._edge(mesh, i)
                    anchor = _average([_xyz(points[a]), _xyz(points[b])])
                    facing = _average([_xyz(normals[a]), _xyz(normals[b])])
                    ends = value(a), value(b)
                    values[core.POSITION] = _average(ends)
                    values[core.LENGTH] = sum(
                        (ends[0][k] - ends[1][k]) ** 2
                        for k in range(3)) ** 0.5
                elif kind == core.FACE:
                    corners = mesh.getPolygonVertices(i)
                    anchor = _average([_xyz(points[v]) for v in corners])
                    facing = _xyz(mesh.getPolygonNormal(i, world))
                    if core.POSITION in fields:
                        values[core.POSITION] = _average(
                            [value(v) for v in corners])
                    if core.NORMAL in fields:
                        values[core.NORMAL] = _xyz(
                            mesh.getPolygonNormal(i, space))
                else:
                    vertex, face = i
                    centre = _average([_xyz(points[v]) for v in
                                       mesh.getPolygonVertices(face)])
                    corner = _xyz(points[vertex])
                    # Inset, so corners that share a vertex stay apart.
                    anchor = tuple(corner[k] * 0.75 + centre[k] * 0.25
                                   for k in range(3))
                    facing = _xyz(mesh.getPolygonNormal(face, world))
                    values[core.NORMAL] = _xyz(
                        mesh.getFaceVertexNormal(face, vertex, space))
                result.append(
                    core.Component(kind, i, anchor, facing, values))
        return result, total, sampled

    def _check_topology(self, mesh, kinds):
        if core.EDGE in kinds or core.VERTEX_FACE in kinds:
            counts, connects = mesh.getVertices()
            topology = (mesh.numEdges, tuple(counts), tuple(connects))
            if topology != self._topology:
                self._topology = topology
                self._edges = {}
                self._face_starts, start = [], 0
                for count in topology[1]:
                    self._face_starts.append(start)
                    start += count

    def _edge(self, mesh, index):
        if index not in self._edges:
            self._edges[index] = tuple(mesh.getEdgeVertices(index))
        return self._edges[index]

    def _vertex_faces(self, indices):
        """Map flat face-vertex indices to (vertex, face)."""
        connects = self._topology[2]
        return [(connects[flat], bisect_right(self._face_starts, flat) - 1)
                for flat in indices]

    def _valid(self, index, kind, counts):
        if kind != core.VERTEX_FACE:
            return index < counts[kind]
        vertex, face = index
        _, face_counts, connects = self._topology
        if face >= len(face_counts):
            return False
        start = self._face_starts[face]
        return vertex in connects[start:start + face_counts[face]]


_readers = {}


def read_targets(targets, settings):
    """Components of every visible target, plus total and sampled flag."""
    components, total, sampled, used = [], 0, False, {}
    for path, picks in targets:
        # Paths go invalid when the object is deleted.
        if not path.isValid() or not path.isVisible():
            continue
        name = path.fullPathName()
        reader = _readers.get(name)
        if reader is None or not reader.path == path:
            reader = MeshReader(path)
        used[name] = reader
        found, count, was_sampled = reader.collect(settings, picks)
        components.extend(found)
        total += count
        sampled = sampled or was_sampled
    _readers.clear()
    _readers.update(used)
    return components, total, sampled
