from dataclasses import replace
import pytest
from ocf_video.appearance import AppearanceSpec
from ocf_video.symbolic_centers import CENTERS, ORDER, ADMISSION, CenterSelection, CenterSequence, CenterError


def test_seven_individual_or_progressive_conceptual_layout_no_required_color():
    assert ORDER == ('chakra-root','chakra-sacral','chakra-solar-plexus','chakra-heart','chakra-throat','chakra-third-eye','chakra-crown')
    assert len(set(c.position for c in CENTERS.values()))==7
    assert [c.position[2] for c in CENTERS.values()]==sorted(c.position[2] for c in CENTERS.values())
    progressive=CenterSequence.progressive()
    assert progressive.hold_ms is None
    for index,ident in enumerate(ORDER):
        single=CenterSequence.individual(ident).state_at_index(0)
        state=progressive.state_at_index(index)
        assert single['center_id']==state['center_id']==ident
        assert single['position']==state['position']
        assert state['provider_admission']==ADMISSION and state['symbolic_only']
        assert state['appearance']['appearance']['color_rgb'] is None
        assert state['timing_status']=='unresolved-no-authored-timing'
    with pytest.raises(CenterError): progressive.state_at_ms(0)


def test_custom_appearance_persistent_identity_and_saved_roundtrip():
    old=CenterSelection.default('chakra-heart')
    spec=AppearanceSpec('energy','abstract-field','soft-light','soft-flow',(.2,.7,.9),opacity=.6)
    new=old.with_appearance(spec)
    assert new.center_id==old.center_id==new.appearance.object_id
    assert new.appearance.fingerprint!=old.appearance.fingerprint
    seq=CenterSequence('progressive',(CenterSelection.default('chakra-root'),new),hold_ms=(1000,3000))
    assert CenterSequence.from_mapping(seq.to_dict())==seq
    assert seq.state_at_ms(999)['center_id']=='chakra-root'
    assert seq.state_at_ms(1000)['center_id']=='chakra-heart'
    assert seq.state_at_ms(3999)['end_ms']==4000
    assert seq.state_at_ms(3999)['timing_status']=='explicit-visual-hold-only-no-narration'
    assert seq.state_at_ms(1000)==seq.state_at_ms(1000)
    with pytest.raises(CenterError): seq.state_at_ms(4000)


def test_invalid_order_duplicate_timing_or_unknown_input_rejects():
    a=CenterSelection.default('chakra-root');b=CenterSelection.default('chakra-crown')
    for items in ((b,a),(a,a),()):
        with pytest.raises(CenterError): CenterSequence('progressive',items)
    with pytest.raises(CenterError): CenterSequence('individual',(a,b))
    for holds in ((True,),(0,),(1,2),(7200001,)):
        with pytest.raises(CenterError): CenterSequence('individual',(a,),holds)
    with pytest.raises(CenterError): CenterSelection.default('custom-file')
    with pytest.raises(CenterError): CenterSequence.from_mapping({**CenterSequence.progressive().to_dict(),'narration':'fake.wav'})
