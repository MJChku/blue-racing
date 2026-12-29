"""Time and grip invariants for the model's visual steering correction (look_ahead and seen_speed in game/room/drive.cpp)."""
import unittest
from arena import Car,Room

class Preview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.room=Room(True,None);cls.room.log=lambda *_:None;cls.own=Car('seen',2);cls.own.study();cls.room.cars.append(cls.own)
    def setUp(self):
        a=self.car=self.own;a.v=26.;a.s=100.;a.turn=.01;a.visual_turn=0.;a.preview=(100.,1.);a.forecast_time=1.;a.pace=.5;a.driver.feel=1.
    def update(self,clock,dt):self.room.t=clock;self.room._part(11,self.car,dt)
    def speed(self,goal=65.):return self.room._part(12,self.car,0.,goal,.9)[0]
    def test_distance_and_expiry(self):
        a=self.car
        for ds,expected in [(0,1.),(26,1.),(39,.5),(52,0.)]:
            a.s=100.+ds;self.update(1.4,.15);self.assertAlmostEqual(a.visual_turn,.01*expected)
        self.assertEqual(a.turn,.01);self.assertEqual(self.speed(),65.)
    def test_stalled_camera(self):
        a=self.car;self.update(1.1,.025);self.assertTrue(0<a.visual_turn<a.turn);self.assertEqual(a.pace,.5)
        for i in range(120):self.update(1.1+.025*i,.025)
        self.assertEqual((a.visual_turn,a.pace),(0.,1.))
    def test_tyre_grip_and_planned_limit(self):
        a=self.car;self.update(1.3,.15);early=self.speed();a.s+=26.;dry=self.speed();a.driver.feel=.65;wet=self.speed();self.assertTrue(wet<dry<early<65.,(wet,dry,early));self.assertEqual(self.speed(17.),17.)          # what is slower already stays as it is
