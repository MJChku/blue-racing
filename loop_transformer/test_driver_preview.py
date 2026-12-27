"""Time and grip invariants for the model's visual steering correction."""
from types import SimpleNamespace
import unittest

from driver_policy import preview_speed, update_preview


class Preview(unittest.TestCase):
    def setUp(self):
        skill=SimpleNamespace(corner=lambda v:12.,brakes=lambda v:10.)
        self.car=SimpleNamespace(driver=SimpleNamespace(skill=skill,feel=1.),v=26.,s=100.,
                                 turn=.01,visual_turn=0.,preview=(100.,1.),
                                 forecast_time=1.,pace=.5)

    def test_distance_and_expiry(self):
        a=self.car
        for ds,expected in [(0,1.),(26,1.),(39,.5),(52,0.)]:
            a.s=100.+ds
            update_preview(a,1.4,.15)
            self.assertAlmostEqual(a.visual_turn,.01*expected)
        self.assertEqual(a.turn,.01)
        self.assertEqual(preview_speed(a,65.,.9),65.)

    def test_stalled_camera(self):
        a=self.car
        update_preview(a,1.1,.025)
        self.assertTrue(0<a.visual_turn<a.turn)
        self.assertEqual(a.pace,.5)
        for i in range(120):update_preview(a,1.1+.025*i,.025)
        self.assertEqual((a.visual_turn,a.pace),(0.,1.))

    def test_tyre_grip_and_planned_limit(self):
        a=self.car
        update_preview(a,1.3,.15)
        early=preview_speed(a,65.,.9)
        a.s+=26.
        dry=preview_speed(a,65.,.9)
        a.driver.feel=.65
        wet=preview_speed(a,65.,.9)
        self.assertTrue(wet<dry<early<65.)
        self.assertEqual(preview_speed(a,17.,.9),17.)
