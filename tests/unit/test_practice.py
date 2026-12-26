from fractions import Fraction
import unittest
from ocf_video.practice import PracticeError, evaluate, validate


def event(i, at, duration, action):
    return dict(id=f'e{i}', at_ms=at, duration_ms=duration, action=action, parameters={})


BOX = {'style': 'wood'}
ENERGY = {'style': 'silhouette', 'flow_period_ms': 12000, 'minimum_scale': .2, 'maximum_scale': 1.1}
BOX_EVENTS = [event(1,1000,4000,'open'),event(2,5000,5000,'place'),event(3,12000,4000,'close'),event(4,16000,4000,'settle')]
REBAL = [event(1,0,6000,'expand'),event(2,6000,24000,'circulate'),event(3,32000,6000,'contract'),event(4,38000,3000,'settle')]


class PracticeTests(unittest.TestCase):
    def test_box_open_place_close_and_hold(self):
        for name in ('energy_conversion_box','transmutation_box'):
            self.assertEqual(evaluate(name,BOX,BOX_EVENTS,0)['lid_open'],0)
            self.assertEqual(evaluate(name,BOX,BOX_EVENTS,3000)['lid_open'],.5)
            self.assertEqual(evaluate(name,BOX,BOX_EVENTS,7500)['item_travel'],.5)
            self.assertEqual(evaluate(name,BOX,BOX_EVENTS,11000)['items_placed'],1)
            self.assertEqual(evaluate(name,BOX,BOX_EVENTS,14000)['lid_open'],.5)
            self.assertEqual(evaluate(name,BOX,BOX_EVENTS,20000)['lid_open'],0)
            self.assertEqual(evaluate(name,BOX,BOX_EVENTS,20000)['items_placed'],1)

    def test_reduced_motion_is_static_with_semantic_changes(self):
        a=evaluate('energy_conversion_box',BOX,BOX_EVENTS,2000,reduced_motion=True)
        b=evaluate('energy_conversion_box',BOX,BOX_EVENTS,4000,reduced_motion=True)
        self.assertEqual(a['lid_open'],b['lid_open'])
        self.assertNotEqual(a['progress'],b['progress'])
        self.assertEqual(evaluate('energy_conversion_box',BOX,BOX_EVENTS,5000,reduced_motion=True)['lid_open'],1)
        self.assertEqual(evaluate('rebal',ENERGY,REBAL,12000,reduced_motion=True)['flow_phase'],0)

    def test_rebal_seek_circulation_and_return(self):
        t=Fraction(13999,2)
        x=evaluate('rebal',ENERGY,REBAL,t)
        self.assertEqual(evaluate('rebal',ENERGY,REBAL,30000)['scale'],1.1)
        self.assertAlmostEqual(evaluate('rebal',ENERGY,REBAL,12000)['flow_phase'],.5)
        self.assertEqual(evaluate('rebal',ENERGY,REBAL,t),x)
        self.assertEqual(evaluate('rebal',ENERGY,REBAL,40000)['scale'],.2)
        self.assertEqual(evaluate('rebal',ENERGY,REBAL,30000)['phase'],'settled')

    def test_energy_ball_distinct_two_expansions(self):
        events=[event(1,0,4000,'expand'),event(2,4000,4000,'contract'),event(3,8000,4000,'expand'),event(4,12000,4000,'contract')]
        self.assertEqual(evaluate('energy_ball',ENERGY,events,12000)['scale'],1.1)
        self.assertEqual(evaluate('energy_ball',ENERGY,events,16000)['scale'],.2)
        with self.assertRaises(PracticeError): validate('energy_ball',ENERGY,REBAL)

    def test_bad_sequences_and_params(self):
        for bad in ([event(1,0,1000,'place')],[event(1,0,1000,'open'),event(2,500,1000,'close')], [event(1,0,1000,'open'),event(2,1000,1000,'open')]):
            with self.assertRaises(PracticeError): validate('transmutation_box',BOX,bad)
        with self.assertRaises(PracticeError): validate('rebal',ENERGY,[event(1,0,1000,'circulate')])
        for param in ({**ENERGY,'flow_period_ms':100},{**ENERGY,'minimum_scale':True},{**ENERGY,'maximum_scale':float('nan')}):
            with self.assertRaises(PracticeError): validate('rebal',param,REBAL)
        with self.assertRaises(PracticeError): evaluate('rebal',ENERGY,REBAL,float('nan'))


if __name__ == '__main__':
    unittest.main()
