"""Host-only deterministic proof tests; no Blender subprocess or GPU."""
import copy
from fractions import Fraction
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"renderers/blender"))
import practice_plan as plan
import practice_probe as probe

class ProofPlanTests(unittest.TestCase):
    def test_exact_box_timeline_and_clip_grid(self):
        p=plan.make_plan("energy_conversion_box","clip",["complete"])
        self.assertEqual(len(p["frames"]),288)
        self.assertEqual(p["frames"][0]["source_sample"],0)
        self.assertEqual(p["frames"][-1]["source_sample"],287*2000)
        self.assertEqual(p["frames"][0]["source_time_ms"],{"numerator":0,"denominator":1})
        x=p["frames"][1]["source_time_ms"]
        self.assertEqual(Fraction(x["numerator"],x["denominator"]),Fraction(125,3))
        self.assertEqual(p["events"][2]["action"],"place")
        self.assertEqual(p["clock"]["total_source_samples"],576000)
        self.assertFalse(p["audio"])
        self.assertEqual(plan.validate_plan(p),p)

    def test_semantic_stills_and_two_distinct_expansions(self):
        b=plan.make_plan("transmutation_box","stills",["open","place","closed"])
        self.assertEqual(b["parameters"]["style"],"stone")
        self.assertEqual(b["frames"][0]["state"]["lid_open"],1.0)
        self.assertEqual(b["frames"][1]["state"]["stage"],"place")
        self.assertEqual(b["frames"][2]["state"]["lid_open"],0)
        e=plan.make_plan("energy_ball","stills",["expand-one","contract-one","expand-two","contract-two"])
        states=[f["state"] for f in e["frames"]]
        self.assertEqual([s["scale"] for s in states],[1.1,.2,1.1,.2])
        self.assertNotEqual(states[0]["event_id"],states[2]["event_id"])

    def test_reduced_motion_keeps_source_and_static_flow(self):
        a=plan.make_plan("rebal","clip",["circulation"])
        b=plan.make_plan("rebal","clip",["circulation"],reduced_motion=True)
        self.assertEqual([f["source_sample"] for f in a["frames"]],[f["source_sample"] for f in b["frames"]])
        self.assertGreater(len({f["state"]["flow_phase"] for f in a["frames"]}),1)
        self.assertEqual({f["state"]["flow_phase"] for f in b["frames"]},{0})
        self.assertEqual({f["state"]["scale"] for f in b["frames"]},{1.1})

    def test_plan_mutations_fail_and_selection_restricted(self):
        p=plan.make_plan("rebal","clip",["circulation"])
        for key,value in [("audio",True),("source_duration_ms",2000),("dimensions",[640,360])]:
            broken=copy.deepcopy(p); broken[key]=value
            with self.assertRaises(ValueError): plan.validate_plan(broken)
        broken=copy.deepcopy(p); broken["frames"][2]["state"]["flow_phase"]=.99
        with self.assertRaises(ValueError): plan.validate_plan(broken)
        with self.assertRaises(ValueError): plan.make_plan("rebal","clip",["circulation","return"])
        with self.assertRaises(ValueError): plan.make_plan("rebal","stills",["closed","closed"])
        with self.assertRaises(ValueError): plan.make_plan("energy_ball","stills",["unknown"])

    def test_job_binds_source_executable_and_resume(self):
        p=plan.make_plan("rebal","stills",["expanded"])
        with tempfile.TemporaryDirectory() as tmp:
            # The native proof deliberately rejects aliased paths. macOS
            # temporary roots can use /var -> /private/var; construct the
            # test inputs from their canonical root, without weakening the
            # production guard or altering historical proof source bytes.
            canonical=Path(tmp).resolve()
            b=canonical/"blender"; b.write_bytes(b"test")
            icd=canonical/"icd"; icd.write_bytes(b"test2")
            out=canonical/"output"
            with patch.object(plan,"BLENDER_SHA",plan.digest(b)),patch.object(plan,"VULKAN_ICD",icd),patch.object(plan,"VULKAN_ICD_SHA",plan.digest(icd)):
                job=plan.make_job(ROOT,p,blender=b,output=out,engine="eevee",samples=16)
                self.assertEqual(plan.validate_job(ROOT,job),job)
                self.assertEqual(job["source_manifest_sha256"],plan.json_digest(plan.source_manifest(ROOT)))
                probe.prepare_output(job,False)
                probe.prepare_output(job,True)
                with self.assertRaises(FileExistsError): probe.prepare_output(job,False)
                changed=copy.deepcopy(job); changed["samples"]=8
                with self.assertRaises(ValueError): probe.prepare_output(changed,True)
                with self.assertRaises(ValueError): plan.validate_job(ROOT,changed)
                b.write_bytes(b"changed")
                with self.assertRaises(ValueError): plan.validate_job(ROOT,job)

if __name__=="__main__": unittest.main()
