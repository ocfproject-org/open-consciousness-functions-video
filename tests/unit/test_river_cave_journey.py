# SPDX-License-Identifier: Apache-2.0
"""Exact contiguous future source-only route contract; no media or GPU."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"renderers/blender"))
import river_cave_plan as plan
import river_cave_scene as scenic

class ContinuousJourneyTests(unittest.TestCase):
    def test_uncut_future_journey(self):
        frames=[plan.frame_at(i,False,"rainbow") for i in range(199*24,301*24)]
        poses=[scenic.scenic_pose(f) for f in frames]
        self.assertEqual(len(frames),2448)
        self.assertEqual(frames[0]["source_sample"],9552000)
        self.assertEqual(frames[-1]["source_sample"]+2000,14448000)
        self.assertEqual(next(f["source_frame"] for f,p in zip(frames,poses)
                              if p.scene_y>=scenic.CAVE_START),6782)
        movement=[math.dist(a.position,b.position)*24 for a,b in zip(poses,poses[1:])]
        self.assertGreater(min(movement),.20)
        self.assertLess(max(movement),.24)
        def angles(p):
            x,y,z=(b-a for a,b in zip(p.position,p.target))
            return math.atan2(x,y),math.atan2(z,math.hypot(x,y))
        for a,b in zip(poses,poses[1:]):
            ya,pa=angles(a)
            yb,pb=angles(b)
            self.assertLess(abs(math.degrees(math.remainder(ya-yb,math.tau)))*24,5.4)
            self.assertLess(abs(math.degrees(pa-pb))*24,.25)
        for a,b in zip(frames,frames[1:]):
            self.assertEqual(b["source_sample"]-a["source_sample"],2000)
        phase=[scenic.waterfall_color_state(f,p.water_seconds)["rainbow_phase"]
               for f,p in zip(frames,poses)]
        self.assertTrue(all(abs((b-a)%1-1/576)<1e-10 for a,b in zip(phase,phase[1:])))

if __name__=="__main__":
    unittest.main()
