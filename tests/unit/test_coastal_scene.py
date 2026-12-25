"""Credential/Blender-free tests for source-clock coastal geometry."""
from fractions import Fraction
import importlib.util
import math
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("ocf_coastal_scene", ROOT / "renderers/blender/coastal_scene.py")
coast = importlib.util.module_from_spec(spec)
spec.loader.exec_module(coast)


def frame(t, distance=0., reduced=False):
    t = Fraction(t)
    return {"source_time_ms": {"numerator": t.numerator, "denominator": t.denominator},
            "camera_distance_m": distance, "reduced_motion": reduced}


class CoastalClock(unittest.TestCase):
    def test_source_grid_is_absolute_exact_fraction_and_repeatable(self):
        f = frame(Fraction(125,3), .00916666667)
        self.assertAlmostEqual(coast.source_seconds(f), 1/24)
        p = coast.wave_phases(34255)
        times = [0, Fraction(125,3), 2000, 8766, 24000, 120000]
        samples = [coast.water_sample(8.3, 4.5, coast.source_seconds(frame(t)), p) for t in times]
        self.assertNotEqual(samples[0],samples[1])
        self.assertEqual(list(reversed(samples)), [coast.water_sample(8.3,4.5,coast.source_seconds(frame(t)),p) for t in reversed(times)])
        self.assertEqual(p, coast.wave_phases(34255))
        self.assertNotEqual(p, coast.wave_phases(34256))
        for t in [Fraction(-1,2), 86400001]:
            with self.assertRaises(ValueError):
                coast.source_seconds(frame(t))

    def test_reduced_motion_is_a_complete_hold(self):
        initial = coast.camera_state(frame(0,0,True))
        self.assertEqual(initial, coast.camera_state(frame(45678,15,True)))
        self.assertEqual(initial, coast.camera_state(frame(179000,90,True)))
        p = coast.wave_phases(4)
        self.assertEqual(coast.water_sample(0,3,0,p),
                         coast.water_sample(0,3,coast.source_seconds(frame(57800,10,True)),p))

    def test_walking_path_stays_dry_level_smooth_and_eye_height(self):
        previous = None
        for i in range(0,12001):
            d = i / 100
            p = coast.camera_state(frame(i*50,d))
            x,y,z = p["position_m"]
            self.assertAlmostEqual(z - coast.sand_height(x,y), coast.EYE_HEIGHT_M)
            self.assertGreaterEqual(x-coast.shoreline_x(y), 5.49)
            self.assertLess(p["target_m"][0], x)
            self.assertGreater(p["target_m"][1], y)
            self.assertEqual(p["lens_mm"], 32)
            if previous:
                travel = math.dist(previous,p["position_m"])
                self.assertLess(travel, .011)
            previous = p["position_m"]
        for d in [float('nan'),-1,121]:
            with self.assertRaises(ValueError):
                coast.camera_state(frame(0,d))

    def test_water_surface_bounds_and_connected_shoreline(self):
        p=coast.wave_phases(234)
        for t in range(24):
            for y in [-100.,-8.,0.,25.,118.,180.]:
                x,z,foam,shallow=coast.water_sample(0,y,t,p)
                self.assertAlmostEqual(z, coast.sand_height(x,y)+.009)
                self.assertLess(abs(x-coast.shoreline_x(y)),1.12)
                previous=x
                for d in [.3,.6,1.0,2.0,3.0,5,9,12,20,40,80,150,1800]:
                    nx,nz,nfoam,nshallow=coast.water_sample(d,y,t,p)
                    self.assertLess(nx,previous)
                    self.assertTrue(-.5 < nz < .5)
                    self.assertTrue(0 <= nfoam <= .86)
                    self.assertTrue(0 <= nshallow <= 1.0)
                    previous=nx
                self.assertEqual(coast.water_sample(1800,y,t,p)[2],0.)
        self.assertGreater(coast.water_sample(0,0,1,p)[2], .5)
        # No abrupt foam changes on the 24fps source grid.
        for d in [.1,4.,9.,14.,50.]:
            samples=[coast.water_sample(d,10,i/24,p) for i in range(360)]
            self.assertLess(max(abs(a[2]-b[2]) for a,b in zip(samples,samples[1:])), .15)
            self.assertLess(max(abs(a[1]-b[1]) for a,b in zip(samples,samples[1:])), .03)

    def test_bounded_grid_has_far_horizon_and_correct_topology(self):
        d,y=coast.water_grid()
        self.assertEqual(d[0],0)
        self.assertEqual(d[-1],1800)
        self.assertEqual(y[0],-1800)
        self.assertEqual(y[-1],1800)
        self.assertLess(len(d)*len(y),50000)
        self.assertTrue(all(a<b for a,b in zip(d,d[1:])))
        self.assertTrue(all(a<b for a,b in zip(y,y[1:])))
        self.assertEqual(list(coast._quad_faces(2,2,reverse=True)),[(0,2,3,1)])
        self.assertEqual(list(coast._quad_faces(2,2,reverse=False)),[(0,1,3,2)])
        v=coast.sun_vector()
        self.assertAlmostEqual(math.hypot(*v),1.)
        self.assertLess(v[0],0.)
        self.assertGreater(v[2],0.)


if __name__ == '__main__':
    unittest.main()
