import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from precision_tool import core  # noqa: E402


def ortho_view():
    """200x200 view of x, y in -1..1 from z=10, looking down -Z."""
    m = [1, 0, 0, 0,  0, 1, 0, 0,  0, 0, -0.01, 0,  0, 0, 0, 1]
    return core.View(m, 200, 200, (0, 0, 10), (0, 0, -1), True)


def persp_view():
    """90 degree perspective camera at z=10 looking down -Z."""
    m = [1, 0, 0, 0,  0, 1, 0, 0,  0, 0, -1, -1,  0, 0, 9.8, 10]
    return core.View(m, 200, 200, (0, 0, 10), (0, 0, -1), False)


def vertex(index, position, facing=(0, 0, 1)):
    return core.Component(core.VERTEX, index, position, facing,
                          {core.POSITION: position})


def settings(**kwargs):
    s = core.Settings()
    s.fields = {(core.VERTEX, core.INDEX)}
    for k, v in kwargs.items():
        setattr(s, k, v)
    return s


class FormatTest(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(core.format_number(1.005, 1), '1.0')
        self.assertEqual(core.format_number(-0.001, 2), '0.00')
        self.assertEqual(core.format_number(-0.1, 2), '-0.10')
        self.assertEqual(core.format_number(-0.2, 0), '0')
        self.assertEqual(core.format_number(-10, 0), '-10')

    def test_component(self):
        self.assertEqual(
            core.format_component(vertex(3, (1, 2, 3)),
                                  [core.INDEX, core.POSITION], 1),
            'v3  (1.0, 2.0, 3.0)')
        c = core.Component(core.VERTEX_FACE, (4, 7), None, None, {})
        self.assertEqual(core.format_component(c, [core.INDEX], 1), 'vf4:7')


class SettingsTest(unittest.TestCase):
    def test_round_trip(self):
        s = settings(font_size=20, depth_mode=core.DEPTH_XRAY)
        self.assertEqual(core.Settings.from_json(s.to_json()).__dict__,
                         s.__dict__)

    def test_bad_data_falls_back(self):
        default = core.Settings().__dict__
        for text in (None, '', '[]', '{"fields": 3, "scope": "x"}',
                     '{"fields": [["vertex", "length"], 1]}'):
            self.assertEqual(core.Settings.from_json(text).__dict__, default)
        self.assertEqual(
            core.Settings.from_json('{"font_size": 999}').font_size, 36)


class LayoutTest(unittest.TestCase):
    def test_sample(self):
        self.assertEqual(list(core.sample(3)), [0, 1, 2])
        picked = core.sample(1000, 10)
        self.assertEqual(len(set(picked)), 10)
        self.assertLess(max(picked), 1000)

    def test_offscreen_and_behind_camera_are_skipped(self):
        view = persp_view()
        self.assertEqual(view.project((0, 0, 0)), (100, 100))
        self.assertIsNone(view.project((50, 0, 0)))
        self.assertIsNone(view.project((0, 0, 20)))

    def test_pull_keeps_screen_position(self):
        for view, p in ((persp_view(), (3, 2, 0)),
                        (ortho_view(), (.3, .2, 0))):
            pulled = view.pull(p)
            self.assertLess(view.depth(pulled), view.depth(p))
            for a, b in zip(view.project(p), view.project(pulled)):
                self.assertAlmostEqual(a, b)

    def test_nearest_label_wins_overlap(self):
        labels = core.layout(
            [vertex(0, (0, 0, 0)), vertex(1, (0, 0, 1))],
            ortho_view(), settings())
        self.assertEqual([l.text for l in labels], ['v1'])

    def test_overlaps_allowed_and_drawn_far_to_near(self):
        labels = core.layout(
            [vertex(1, (0, 0, 1)), vertex(0, (0, 0, 0))],
            ortho_view(), settings(declutter=False))
        self.assertEqual([l.text for l in labels], ['v0', 'v1'])

    def test_back_facing(self):
        back = [vertex(0, (0, 0, 0), (0, 0, -1))]
        view = ortho_view()
        self.assertEqual(
            core.layout(back, view, settings(
                depth_mode=core.DEPTH_OCCLUDE)), [])
        self.assertLess(core.layout(back, view, settings())[0].strength, 0.5)
        self.assertEqual(core.layout(back, view, settings(
            depth_mode=core.DEPTH_XRAY))[0].strength, 1.0)

    def test_max_labels(self):
        many = [vertex(i, (0, 0, i * 0.01)) for i in range(50)]
        self.assertEqual(len(core.layout(many, ortho_view(), settings(
            declutter=False, max_labels=10))), 10)


if __name__ == '__main__':
    unittest.main()
