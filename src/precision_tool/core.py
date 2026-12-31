"""Settings, text formatting and label layout.

Nothing in this module imports Maya, so it can be unit tested anywhere.
"""
import json

# Component kinds
VERTEX = 'vertex'
EDGE = 'edge'
FACE = 'face'
VERTEX_FACE = 'vertexFace'
KINDS = (VERTEX, EDGE, FACE, VERTEX_FACE)

# Label contents
INDEX = 'index'
POSITION = 'position'
NORMAL = 'normal'
LENGTH = 'length'

# (kind, field) pairs the tool can display
FIELDS = {
    VERTEX: (INDEX, POSITION, NORMAL),
    EDGE: (INDEX, POSITION, LENGTH),
    FACE: (INDEX, POSITION, NORMAL),
    VERTEX_FACE: (INDEX, NORMAL),
}

# Depth modes
DEPTH_FADE = 'fade'        # on top, far and back-facing labels are dimmed
DEPTH_OCCLUDE = 'occlude'  # tested against the viewport depth buffer
DEPTH_XRAY = 'xray'        # everything on top at full strength
DEPTH_MODES = (DEPTH_FADE, DEPTH_OCCLUDE, DEPTH_XRAY)

SCOPE_MESH = 'mesh'
SCOPE_COMPONENTS = 'components'
SCOPES = (SCOPE_MESH, SCOPE_COMPONENTS)

SPACE_WORLD = 'world'
SPACE_OBJECT = 'object'
SPACES = (SPACE_WORLD, SPACE_OBJECT)

COLORS = {
    VERTEX: (1.00, 0.84, 0.36),
    EDGE: (0.45, 0.90, 0.62),
    FACE: (0.47, 0.78, 1.00),
    VERTEX_FACE: (1.00, 0.62, 0.86),
}

# Components examined per kind on every redraw. Denser meshes are sampled
# evenly so the viewport stays interactive.
MAX_SCAN = 10000

_CHOICES = {'depth_mode': DEPTH_MODES, 'scope': SCOPES, 'space': SPACES}
RANGES = {
    'precision': (0, 6),
    'font_size': (8, 36),
    'max_labels': (10, 2000),
}


class Settings(object):
    """Every option the user can change."""

    def __init__(self):
        self.enabled = True
        self.fields = set()  # of (kind, field)
        self.scope = SCOPE_MESH
        self.space = SPACE_WORLD
        self.depth_mode = DEPTH_FADE
        self.precision = 2
        self.font_size = 14
        self.max_labels = 300
        self.background = True
        self.declutter = True

    def active_kinds(self):
        return [k for k in KINDS if any(f[0] == k for f in self.fields)]

    def active_fields(self, kind):
        return [f for f in FIELDS[kind] if (kind, f) in self.fields]

    def to_json(self):
        data = dict(self.__dict__)
        data['fields'] = sorted(list(f) for f in self.fields)
        return json.dumps(data, sort_keys=True)

    @classmethod
    def from_json(cls, text):
        """Restore settings, ignoring anything missing or invalid."""
        settings = cls()
        try:
            data = json.loads(text)
        except (TypeError, ValueError):
            return settings
        if not isinstance(data, dict):
            return settings
        for name in ('enabled', 'background', 'declutter'):
            if isinstance(data.get(name), bool):
                setattr(settings, name, data[name])
        for name, choices in _CHOICES.items():
            if data.get(name) in choices:
                setattr(settings, name, data[name])
        for name, (low, high) in RANGES.items():
            value = data.get(name)
            if isinstance(value, int) and not isinstance(value, bool):
                setattr(settings, name, max(low, min(high, value)))
        fields = data.get('fields')
        for item in fields if isinstance(fields, list) else ():
            if (isinstance(item, list) and len(item) == 2
                    and item[0] in KINDS and item[1] in FIELDS[item[0]]):
                settings.fields.add(tuple(item))
        return settings


class Component(object):
    """One vertex, edge, face or vertex-face.

    `anchor` and `facing` are always world space and drive drawing;
    `values` holds what is printed, in the space the user picked.
    """
    __slots__ = ('kind', 'index', 'anchor', 'facing', 'values')

    def __init__(self, kind, index, anchor, facing, values):
        self.kind = kind
        self.index = index
        self.anchor = anchor
        self.facing = facing
        self.values = values


class Label(object):
    __slots__ = ('kind', 'text', 'anchor', 'position', 'pixel', 'strength',
                 'size')

    def __init__(self, kind, text, anchor, position, pixel, strength, size):
        self.kind = kind
        self.text = text
        self.anchor = anchor
        self.position = position  # anchor pulled towards the camera
        self.pixel = pixel        # anchor on screen, origin bottom left
        self.strength = strength  # 1.0 is full colour, lower is dimmed
        self.size = size          # estimated pixel (width, height)


class View(object):
    """Camera state for one viewport redraw."""

    def __init__(self, view_projection, width, height, eye, direction, ortho):
        self.matrix = view_projection  # 16 floats, row vector convention
        self.width = width
        self.height = height
        self.eye = eye
        self.direction = direction
        self.ortho = ortho

    def project(self, p):
        """World point to pixels, or None if it is outside the viewport."""
        m = self.matrix
        x, y, z = p
        w = x * m[3] + y * m[7] + z * m[11] + m[15]
        if w <= 1e-9:
            return None
        nx = (x * m[0] + y * m[4] + z * m[8] + m[12]) / w
        ny = (x * m[1] + y * m[5] + z * m[9] + m[13]) / w
        if abs(nx) > 1.0 or abs(ny) > 1.0:
            return None
        return (nx + 1.0) * 0.5 * self.width, (ny + 1.0) * 0.5 * self.height

    def depth(self, p):
        """Distance in front of the camera along the view direction."""
        return sum((p[i] - self.eye[i]) * self.direction[i] for i in range(3))

    def to_camera(self, p):
        """Vector from the point to the camera (unnormalised if perspective)."""
        if self.ortho:
            return tuple(-c for c in self.direction)
        return tuple(self.eye[i] - p[i] for i in range(3))

    def pull(self, p, fraction=0.01):
        """Move a point towards the camera without moving it on screen.

        Labels sit exactly on the surface; without this the depth test would
        slice the glyphs against the mesh they describe.
        """
        towards = self.to_camera(p)
        scale = fraction * (abs(self.depth(p)) if self.ortho else 1.0)
        return tuple(p[i] + towards[i] * scale for i in range(3))


def format_number(value, precision):
    text = '{0:.{1}f}'.format(value, precision)
    # "-0.00" is noise
    return text[1:] if text.startswith('-') and not text.strip('-0.') else text


def format_vector(vector, precision):
    return '({0})'.format(
        ', '.join(format_number(v, precision) for v in vector))


def format_component(component, fields, precision):
    """Text for a component, e.g. ``v12  (0.50, 1.00, 0.00)``."""
    prefix = {VERTEX: 'v', EDGE: 'e', FACE: 'f', VERTEX_FACE: 'vf'}
    parts = []
    for field in fields:
        if field == INDEX:
            index = component.index
            if isinstance(index, tuple):
                index = ':'.join(str(i) for i in index)
            parts.append('{0}{1}'.format(prefix[component.kind], index))
        elif field == LENGTH:
            parts.append('len ' + format_number(
                component.values[LENGTH], precision))
        elif field == NORMAL:
            parts.append('n ' + format_vector(
                component.values[NORMAL], precision))
        else:
            parts.append(format_vector(component.values[field], precision))
    return '  '.join(parts)


def sample(count, limit=MAX_SCAN):
    """Evenly spaced indices, at most `limit` of them."""
    if count <= limit:
        return range(count)
    return [i * count // limit for i in range(limit)]


def text_size(text, font_size):
    """Pixel size of a label's backing box.

    Estimated generously, because Maya clips text that overflows its box.
    """
    return int(len(text) * font_size * 0.7) + 8, int(font_size * 1.5)


class _ScreenGrid(object):
    """Rejects rectangles that overlap ones already placed."""

    def __init__(self, cell):
        self.cell = max(8, cell)
        self.cells = {}

    def place(self, x0, y0, x1, y1):
        c = self.cell
        keys = [(i, j)
                for i in range(int(x0 // c), int(x1 // c) + 1)
                for j in range(int(y0 // c), int(y1 // c) + 1)]
        for key in keys:
            for a0, b0, a1, b1 in self.cells.get(key, ()):
                if x0 < a1 and a0 < x1 and y0 < b1 and b0 < y1:
                    return False
        for key in keys:
            self.cells.setdefault(key, []).append((x0, y0, x1, y1))
        return True


def layout(components, view, settings):
    """Choose which labels to draw. Front-facing, nearest components win."""
    candidates = []
    for component in components:
        pixel = view.project(component.anchor)
        if pixel is None:
            continue
        back = False
        if component.facing is not None:
            towards = view.to_camera(component.anchor)
            back = sum(a * b for a, b in zip(component.facing, towards)) < 0.0
        if back and settings.depth_mode == DEPTH_OCCLUDE:
            continue
        candidates.append(
            (back, view.depth(component.anchor), len(candidates),
             pixel, component))
    candidates.sort(key=lambda c: c[:3])

    fields = dict((k, settings.active_fields(k)) for k in KINDS)
    grid = _ScreenGrid(settings.font_size * 2)
    chosen = []
    for back, depth, _, pixel, component in candidates:
        if len(chosen) >= settings.max_labels:
            break
        text = format_component(
            component, fields[component.kind], settings.precision)
        width, height = text_size(text, settings.font_size)
        if settings.declutter and not grid.place(
                pixel[0] - width * 0.5, pixel[1],
                pixel[0] + width * 0.5, pixel[1] + height):
            continue
        chosen.append((back, depth, text, (width, height), pixel, component))

    if not chosen:
        return []
    near = min(c[1] for c in chosen)
    span = max(max(c[1] for c in chosen) - near, 1e-9)
    labels = []
    # Farthest first, so nearer labels are painted over the ones behind.
    for back, depth, text, size, pixel, component in sorted(
            chosen, key=lambda c: (c[0], c[1]), reverse=True):
        strength = 1.0
        if settings.depth_mode == DEPTH_FADE:
            strength = 0.3 if back else 1.0 - 0.45 * (depth - near) / span
        labels.append(Label(component.kind, text, component.anchor,
                            view.pull(component.anchor), pixel, strength,
                            size))
    return labels
