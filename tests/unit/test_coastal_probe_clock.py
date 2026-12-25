"""Clock-only regression for the standalone probe entrypoint (no render)."""
from fractions import Fraction
from pathlib import Path
import importlib.util
import unittest

module_path=Path(__file__).resolve().parents[2]/'tools/coastal_probe_runner.py'
spec=importlib.util.spec_from_file_location('coastal_probe_runner',module_path)
probe=importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class CoastalProbeClockTests(unittest.TestCase):
    def test_exact_8_second_grid(self):
        positions=[Fraction(2000)+Fraction(i*1000,24) for i in range(192)]
        frames=[probe.frame(t) for t in positions]
        self.assertEqual(frames[0]['source_sample'],96000)
        self.assertEqual(frames[-1]['source_sample'],478000)
        self.assertEqual(frames[-1]['source_time_ms'],{'numerator':29875,'denominator':3})
        self.assertTrue(all(b['source_sample']-a['source_sample']==2000 for a,b in zip(frames,frames[1:])))
        self.assertAlmostEqual(frames[-1]['camera_distance_m']-frames[0]['camera_distance_m'],191*.22/24)
        self.assertEqual(frames,list(reversed([probe.frame(t) for t in reversed(positions)])))

    def test_explicit_reduced_and_source_bounds(self):
        frame=probe.frame(Fraction(125,3),True)
        self.assertTrue(frame['reduced_motion']);self.assertEqual(frame['motion_scale'],0.0)
        self.assertEqual(frame['source_sample'],2000)
        for t in [-1,180001]:
            with self.assertRaises(ValueError):probe.frame(t)


if __name__=='__main__':unittest.main()
