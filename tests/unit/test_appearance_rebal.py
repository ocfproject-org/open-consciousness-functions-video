from dataclasses import replace
from fractions import Fraction
import pytest
from ocf_video.appearance import AppearanceSpec, AppearanceSelection, AppearanceError, ALLOWLIST
from ocf_video.rebal_visual import RebalChoices, RebalError, rebal_pose, rebal_path_point


def test_selection_roundtrip_fingerprint_and_same_object():
    a=AppearanceSelection('box-1',AppearanceSpec('box','classic-chest','wood','wood-grain',(.1,.2,.3)))
    assert AppearanceSelection.from_mapping(a.to_dict())==a
    assert AppearanceSelection.from_mapping(a.to_dict()).fingerprint==a.fingerprint
    assert a.fingerprint=='f1d5024d6e78cedd4d019e71df5b8579e9c44c8372c93529049cb86ddb9ecc6f'
    b=a.with_spec(AppearanceSpec('box','stone-coffer','stone','stone-grain',(.7,.8,.9)))
    assert b.object_id==a.object_id and b.fingerprint!=a.fingerprint
    assert a.spec.material=='wood'
    with pytest.raises(AppearanceError): a.with_spec(AppearanceSpec('energy','surrounding-sphere','translucent','smooth'))
    for kind,(styles,materials,textures) in ALLOWLIST.items():
        for style in styles:
            for mat in materials:
                for tex in textures:
                    spec=AppearanceSpec(kind,style,mat,tex)
                    assert AppearanceSpec.from_mapping(spec.to_dict())==spec


@pytest.mark.parametrize('key,value',[('style','/tmp/file'),('material','shader.py'),('texture','https://example.invalid/x'),('color_rgb',[0,2,0]),('opacity',True),('roughness',float('nan')),('texture_strength',-1),('asset_path','x')])
def test_appearance_bounds_and_no_external_paths(key,value):
    a=AppearanceSpec('box','classic-chest','wood','wood-grain').to_dict();a[key]=value
    with pytest.raises(AppearanceError): AppearanceSpec.from_mapping(a)


def test_rebal_defaults_override_and_direction_at_front():
    assert rebal_pose(0,RebalChoices(purpose='protection'))['color_rgb']==[1.,1.,1.]
    assert rebal_pose(0,RebalChoices(purpose='healing'))['color_rgb']==[.55,.22,.85]
    custom=AppearanceSpec('energy','abstract-field','translucent','smooth',(.3,.7,.9))
    assert rebal_pose(0,RebalChoices(purpose='protection',appearance=custom))['color_rgb']==[.3,.7,.9]
    right=RebalChoices(direction='right-to-left');left=replace(right,direction='left-to-right')
    assert rebal_path_point(.16,right)['x']<0<rebal_path_point(.16,left)['x']
    assert rebal_path_point(.16,right)['y']>0 and rebal_path_point(.16,left)['y']>0
    assert rebal_path_point(0,right)['z']==rebal_path_point(1,right)['z']==1
    assert rebal_path_point(.9,right)['z']==-1
    assert [rebal_path_point(t,right)['segment'] for t in (.01,.3,.8,.95)]==['crown-out','outside-down','feet-return','inner-return']
    assert rebal_pose(Fraction(13000),right)==rebal_pose(1000,right)
    assert rebal_pose(1000,right,reduced_motion=True)['flow_phase']==0
    assert rebal_pose(1000,replace(right,flow_enabled=False))['flow_phase']==0
    with pytest.raises(RebalError): RebalChoices(appearance=AppearanceSpec('energy','surrounding-sphere','translucent','smooth'))
