"""Source-only compact proof tests. No Blender import, renderer or actual audio."""
from copy import deepcopy
from pathlib import Path
import json
import math
import os
import subprocess
import sys
from unittest.mock import patch

import pytest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'renderers/blender'))
import guided_plan as plan
import guided_probe as probe
from ocf_video.rebal_visual import rebal_path_point


def camera(component):
    position,target,lens={"canonical-ball":((3.1,-8.2,4.8),(0,0,1.3),39),
                          "custom-box":((4.8,-7.8,6.2),(0,0,1.65),32),
                          "directed-rebal":((0,-9.2,4.7),(0,0,1.3),39)}[component]
    d=tuple(b-a for a,b in zip(position,target));norm=math.sqrt(sum(x*x for x in d))
    return {"position":list(position),"lens":lens,"direction":[x/norm for x in d]}


def first(component):
    f=plan.make_plan(component,'clip',['guided'])["frames"][0]
    pose={"object_id":f["object_id"],"appearance_sha256":f["appearance_sha256"],"camera":camera(component)}
    if component=="canonical-ball":
        pose.update(shell_center=[0,-.28,1.56],shell_radius=.12,shell_rotation_z=0.,shell_visible=False,
                    heart_center=[0,-.28,1.56],seed_radius=.108,seed_visible=True,shell_color=[.28,.70,.64,1.],shell_visibility_gain=0.)
    elif component=="custom-box":
        pose.update(lid_rotation_x=0.,visible_items=0,moving_visible=False,moving_xyz=[-3.3*.78,-2.16*.25,2.12],
                    dimensions=[3.30,2.16,.18,.20],body_material="Selected original box surface")
    else:
        markers=[]
        for i in range(3):
            q=rebal_path_point(i/3,plan.rebal_choices());a=math.tau*i/3
            markers.append([1.2*(math.cos(a)*q['x']+math.sin(a)*q['y']),-1.2*(-math.sin(a)*q['x']+math.cos(a)*q['y']),1.30+1.12*q['z']])
        pose.update(direction='right-to-left',flow_phase=0.,markers=markers)
    return f,pose


@pytest.mark.parametrize('component',plan.COMPONENTS)
def test_fixed_compact_proof_plan_is_silent_and_explicitly_not_full_lesson(component):
    p=plan.make_plan(component,'clip',['guided'])
    assert plan.validate_plan(p)==p
    assert p['audio'] is False and p['dimensions']==[1920,1080] and len(p['frames'])==240
    assert p['clock']['fps']==24 and p['clock']['sample_rate']==48000
    assert [f['source_sample'] for f in p['frames']]==[i*2000 for i in range(240)]
    assert all('not measured narration or full lesson' in f['timing_scope'] for f in p['frames'])
    assert len({f['object_id'] for f in p['frames']})==len({f['appearance_sha256'] for f in p['frames']})==1
    bad=deepcopy(p);bad['frames'][0]['source_sample']=1
    with pytest.raises(ValueError):plan.validate_plan(bad)
    with pytest.raises(ValueError):plan.make_plan(component,'clip',['guided'],style='arbitrary-file')
    with pytest.raises(ValueError):plan.make_plan(component,'clip',['guided','guided'])


def test_canonical_whole_sphere_and_reduced_motion_are_distinct():
    normal=plan.make_plan('canonical-ball','clip',['guided'])
    reduced=plan.make_plan('canonical-ball','clip',['guided'],reduced_motion=True)
    assert normal['frames'][0]['state']['radius_personal']==.08
    assert normal['frames'][-1]['state']['whole_body_surrounded']
    assert normal['frames'][-1]['state']['application_id']==1
    assert normal['frames'][-1]['state']['rotation_phase_turns']>0
    assert {f['state']['rotation_phase_turns'] for f in reduced['frames']}=={0}
    assert reduced['frames'][-1]['state']['whole_body_surrounded']
    assert [f['source_sample'] for f in normal['frames']]==[f['source_sample'] for f in reduced['frames']]


@pytest.mark.parametrize('component',plan.COMPONENTS)
def test_pose_guard_rejects_truncated_or_changed_actual_pose(component):
    f,p=first(component);plan.validate_pose(f,p)
    for key,value in [('position',[]),('direction',[0,1]),('lens',99)]:
        bad=deepcopy(p);bad['camera'][key]=value
        with pytest.raises(ValueError):plan.validate_pose(f,bad)
    bad=deepcopy(p);del bad['camera']
    with pytest.raises(ValueError):plan.validate_pose(f,bad)
    if component=='canonical-ball':
        edits={'shell_center':[],'heart_center':[0,-.28],'shell_color':[.28,.7,.64],'seed_visible':1,'seed_radius':0.01,'shell_visibility_gain':.2}
    elif component=='custom-box':
        edits={'moving_xyz':[],'dimensions':[3.3,2.16,.18],'visible_items':False,'body_material':'other'}
    else:
        edits={'markers':[],'direction':'left-to-right'}
        bad=deepcopy(p);bad['markers'][0]=[]
        with pytest.raises(ValueError):plan.validate_pose(f,bad)
    for key,value in edits.items():
        bad=deepcopy(p);bad[key]=value
        with pytest.raises(ValueError):plan.validate_pose(f,bad)


def test_exact_private_job_rejects_source_changes_without_render(tmp_path):
    root=tmp_path.resolve();blender=root/'placeholder';blender.write_bytes(b'fixture-only');icd=root/'icd';icd.write_bytes(b'fixture-only-icd')
    p=plan.make_plan('custom-box','stills',['closed'])
    with patch.object(plan,'BLENDER_SHA',plan.digest(blender)),patch.object(plan,'VULKAN_ICD',icd),patch.object(plan,'VULKAN_ICD_SHA',plan.digest(icd)):
        job=plan.make_job(ROOT,p,blender=blender,output=root/'output',engine='eevee',samples=16)
        assert plan.validate_job(ROOT,job)==job
        bad=deepcopy(job);bad['source_manifest_sha256']='0'*64
        with pytest.raises(ValueError):plan.validate_job(ROOT,bad)
        # Test-only prepared output; no GPU or subprocess dispatch.
        with patch.object(probe.shutil,'disk_usage',return_value=type('Disk',(),{'free':10**10})()):
            probe.prepare_output(job,False);probe.prepare_output(job,True)
            with pytest.raises(ValueError):probe.prepare_output(bad,True)
        blender.write_bytes(b'changed')
        with pytest.raises(ValueError):plan.validate_job(ROOT,job)


def test_actual_plan_only_cli_never_dispatches_renderer():
    env=dict(os.environ,PYTHONPATH=str(ROOT/'src'),PYTHONDONTWRITEBYTECODE='1')
    result=subprocess.run([sys.executable,'-B',str(ROOT/'renderers/blender/guided_probe.py'),'--component','canonical-ball','--stills','seed','retained'],env=env,capture_output=True,timeout=20,check=True)
    data=json.loads(result.stdout)
    assert data['rendered'] is False and 'plan' in data and len(data['plan']['frames'])==2
    assert data['plan_sha256']==plan.json_digest(data['plan'])
    assert data['source_manifest_sha256']==plan.json_digest(plan.source_manifest(ROOT))
