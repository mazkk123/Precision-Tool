import os
import sys
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

try:
    from precision_tool import core
    from precision_tool.qt import QtWidgets
except ImportError:
    raise unittest.SkipTest('PySide is not installed')
from precision_tool.ui import PrecisionToolWindow  # noqa: E402


class FakeController(object):
    def __init__(self):
        self.settings = core.Settings()
        self.pinned = False
        self.on_targets_changed = None
        self.names = []
        self.report = {'shown': 0, 'total': 0, 'sampled': False, 'error': ''}
        self.stops = self.changes = 0

    def target_names(self):
        return self.names

    def stats(self):
        return self.report

    def settings_changed(self):
        self.changes += 1

    def set_pinned(self, pinned):
        self.pinned = pinned
        self.on_targets_changed()

    def bake(self, name):
        raise RuntimeError('locked')

    def delete_baked(self):
        return 0

    def stop(self):
        self.stops += 1


class WindowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = (QtWidgets.QApplication.instance()
                   or QtWidgets.QApplication([]))

    def setUp(self):
        self.controller = FakeController()
        self.window = PrecisionToolWindow(self.controller)

    def tearDown(self):
        self.window.shutdown()

    def select(self, *names):
        self.controller.names = list(names)
        self.controller.on_targets_changed()

    def test_guides_the_user(self):
        w = self.window
        self.assertIn('Select a polygon mesh', w.status.text())
        self.assertFalse(w.bake.isEnabled())
        self.select('pCube1')
        self.assertIn('Choose what to show', w.status.text())
        w.field_buttons[core.VERTEX, core.INDEX].click()
        self.controller.report.update(shown=8, total=8)
        w.update_status()
        self.assertEqual(w.status.text(), 'Showing 8 of 8 labels')
        self.assertTrue(w.bake.isEnabled())

    def test_controls_change_settings(self):
        w, s = self.window, self.controller.settings
        w.field_buttons[core.EDGE, core.LENGTH].click()
        self.assertEqual(s.fields, {(core.EDGE, core.LENGTH)})
        w.clear.click()
        self.assertEqual(s.fields, set())
        w.depth.buttons[core.DEPTH_OCCLUDE].click()
        w.space.buttons[core.SPACE_OBJECT].click()
        w.sliders['font_size'].setValue(22)
        w.enabled.click()
        self.assertEqual(
            (s.depth_mode, s.space, s.font_size, s.enabled),
            (core.DEPTH_OCCLUDE, core.SPACE_OBJECT, 22, False))

    def test_pin(self):
        self.select('a')
        self.window.pin.click()
        self.assertTrue(self.controller.pinned)
        self.assertFalse(self.window.scope.isEnabled())

    def test_action_results_are_shown(self):
        self.select('a')
        self.window.field_buttons[core.VERTEX, core.INDEX].click()
        self.window.bake.click()
        self.assertIn('locked', self.window.status.text())
        self.window.delete.click()
        self.assertIn('no baked annotations', self.window.status.text())

    def test_closing_releases_maya_once(self):
        self.window.show()
        self.window.reject()
        self.window.shutdown()
        self.assertEqual(self.controller.stops, 1)


if __name__ == '__main__':
    unittest.main()
