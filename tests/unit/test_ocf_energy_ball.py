from dataclasses import replace
from fractions import Fraction
import json
import pytest
from ocf_video.ocf_energy_ball import (
    ADMISSION, LESSON, REMINDER, BallChoices, BallState, LessonChoices, EnergyBallError,
    PASSIVE_EVENTS, apply_lifecycle, authored_plan, resolve_measured_plan, lesson_pose,
    pose_at_sample, reminder_state,
)


def synthetic_measurements(variant):
    # Explicit artificial sample intervals only, never claimed measured narration.
    plan = authored_plan(variant); out={}; start=11
    for i,stage in enumerate(plan["stages"]):
        if stage["narration_key"]:
            end=start+12345+i*101;out[stage["id"]]=(start,end);start=end
        start+=stage["authored_pause_ms"]*48
    return out


def test_exact_owner_stage_ids_anchors_and_unknown_durations():
    plan=authored_plan("lesson")
    assert plan["source_commit"] == "a1771a505e84324eb923080ac95fd035c169744b"
    assert plan["source_blobs"]["function"] == "239c1e7b01cd2c4e4cc8809d5b6a260736d764b0"
    assert plan["provider_admission"]==ADMISSION
    assert plan["source_clock"] is None
    assert [s["id"] for s in plan["stages"]]==["detailed","healing-2","healing-3","healing-4","healing-5","healing-6","healing-start","withdrawal","rehearsal","protection-2","protection-3","protection-4","protection-start","continuation"]
    assert [s["authored_pause_ms"] for s in plan["stages"]]==[5000]*6+[60000,10000]+[5000]*4+[60000,5000]
    assert all(s["source_start_sample"] is None and s["speech_duration_samples"] is None for s in plan["stages"])
    assert [s["id"] for s in authored_plan("reminder")["stages"]]==["begin","practice","complete"]
    assert [s["authored_pause_ms"] for s in authored_plan("reminder")["stages"]]==[0,15000,3000]


@pytest.mark.parametrize('variant',['lesson','reminder'])
def test_measurements_bind_exact_samples_only(variant):
    measured=synthetic_measurements(variant); result=resolve_measured_plan(variant,measured)
    assert result["timing_status"]=="caller-supplied-measured-speech-bound"
    for stage in result["stages"]:
        assert stage["source_end_sample"]-stage["speech_end_sample"]==stage["authored_pause_ms"]*48
        if stage["narration_key"]:
            assert (stage["source_start_sample"],stage["speech_end_sample"])==measured[stage["id"]]
    assert result["source_clock"]["start_sample"]==11
    wrong=dict(measured); wrong.pop(next(iter(wrong)))
    with pytest.raises(EnergyBallError): resolve_measured_plan(variant,wrong)
    wrong=dict(measured); last=next(reversed(wrong)); a,b=wrong[last];wrong[last]=(a+1,b)
    with pytest.raises(EnergyBallError): resolve_measured_plan(variant,wrong)


def test_cues_never_invoke_and_renewal_retains_application_and_choices():
    empty=BallState(learned_available=True)
    for event in PASSIVE_EVENTS:
        assert apply_lifecycle(empty,event) is empty
    active=apply_lifecycle(empty,"deliberate_inflate")
    assert active.application_id==1 and active.choices.radius_personal==1
    chosen=BallChoices(3.0,"none",(.3,.6,.9),1.5,"chosen")
    active=apply_lifecycle(active,"adjust",choices=chosen)
    assert apply_lifecycle(active,"deliberate_inflate") is active
    for event in PASSIVE_EVENTS:
        assert apply_lifecycle(active,event) is active
    ended=apply_lifecycle(active,"deliberate_deflate")
    assert not ended.active and ended.learned_available and ended.applications_started==1
    assert ended.choices==chosen
    fresh=apply_lifecycle(ended,"deliberate_inflate")
    assert fresh.application_id==2 and fresh.choices.radius_personal==1
    assert fresh.choices.appearance==chosen.appearance
    assert reminder_state("begin",empty) is empty
    assert reminder_state("complete",active) is active
    assert reminder_state("practice",active,deliberate_action="deliberate_inflate") is active
    assert not reminder_state("complete",active,deliberate_action="deliberate_deflate").active
    with pytest.raises(EnergyBallError): apply_lifecycle(active,"deliberate_inflate",choices=chosen)
    with pytest.raises(EnergyBallError): reminder_state("begin",empty,deliberate_action="hear_inflate")


@pytest.mark.parametrize('withdraw',[False,True])
def test_heart_sun_whole_sphere_optional_choices_and_second_practice(withdraw):
    c=LessonChoices(healing=BallChoices(2.,"none",None,1.2,"chosen"),healing_post_radius=1.4,
                    withdraw_between=withdraw,protection=BallChoices(1.2,"transparent",(.4,.2,.7),.5,"chosen"),protection_space_radius=2.8)
    assert lesson_pose("detailed",.5,c)["radius_personal"]==.08
    assert lesson_pose("healing-2",0,c)["center"]=="heart-center"
    assert lesson_pose("healing-2",1,c)["whole_body_surrounded"]
    assert lesson_pose("healing-3",1,c)["radius_personal"]==2
    assert lesson_pose("healing-5",1,c)["appearance"]=="none"
    assert lesson_pose("healing-6",1,c)["radius_personal"]==1.4
    first=lesson_pose("healing-start",1,c)
    assert first["application_id"]==1 and first["intention"]=="healing-restoration"
    after=lesson_pose("withdrawal",1,c)
    second=lesson_pose("rehearsal",1,c)
    if withdraw:
        assert after["phase"]=="withdrawn" and after["radius_personal"]==0 and after["application_id"] is None
        assert second["application_id"]==2 and second["radius_personal"]==1
    else:
        assert after["application_id"]==second["application_id"]==1
        assert after["radius_personal"]==second["radius_personal"]==1.4
    assert lesson_pose("protection-2",1,c)["color_rgb"]==[.4,.2,.7]
    assert lesson_pose("protection-3",1,c)["radius_personal"]==1.2
    final=lesson_pose("continuation",1,c)
    assert final["radius_personal"]==2.8 and final["whole_body_surrounded"]
    assert final["intention"]=="protection-balance" and final["application_id"]==(2 if withdraw else 1)


def test_reduced_motion_and_explicit_clock_rotation():
    c=LessonChoices(healing=BallChoices(rotation_turns_per_min=2))
    assert lesson_pose("healing-4",.5,c)["rotation_phase_turns"] is None
    a=lesson_pose("healing-4",.25,c,reduced_motion=True,visual_stage_duration_ms=12000,rotation_origin_turns=.7)
    b=lesson_pose("healing-4",.75,c,reduced_motion=True,visual_stage_duration_ms=12000,rotation_origin_turns=.7)
    assert a["rotation_phase_turns"]==b["rotation_phase_turns"]==.7
    assert a["rotation_turns_per_min"]==b["rotation_turns_per_min"]
    assert lesson_pose("healing-4",1,c,visual_stage_duration_ms=60000)["rotation_phase_turns"]==1
    assert lesson_pose("healing-start",1,c,visual_stage_duration_ms=60000,rotation_origin_turns=1)["rotation_phase_turns"]==3


def test_measured_pose_bound_to_pause_not_guessed_words_and_seek_order():
    plan=resolve_measured_plan("lesson",synthetic_measurements("lesson"));c=LessonChoices(withdraw_between=True)
    withdrawal=next(x for x in plan["stages"] if x["id"]=="withdrawal")
    speech=pose_at_sample(plan,withdrawal["speech_end_sample"]-1,c)
    middle=pose_at_sample(plan,withdrawal["speech_end_sample"]+240000,c)
    assert speech["stage_part"]=="speech" and speech["radius_personal"]==1
    assert middle["stage_part"]=="authored-pause" and middle["radius_personal"]==.5
    assert pose_at_sample(plan,withdrawal["source_end_sample"],c)["application_id"]==2
    samples=[plan["source_clock"]["start_sample"],withdrawal["speech_end_sample"],withdrawal["source_end_sample"],plan["source_clock"]["end_sample"]-1]
    assert {s:pose_at_sample(plan,s,c) for s in samples}=={s:pose_at_sample(plan,s,c) for s in reversed(samples)}
    assert pose_at_sample(plan,samples[-1],c,reduced_motion=True)["rotation_phase_turns"]==0
    with pytest.raises(EnergyBallError): pose_at_sample(authored_plan("lesson"),0,c)
    with pytest.raises(EnergyBallError): pose_at_sample(plan,plan["source_clock"]["end_sample"],c)
    tampered=json.loads(json.dumps(plan));tampered["stages"][0]["authored_pause_ms"]=1
    with pytest.raises(EnergyBallError): pose_at_sample(tampered,samples[0],c)


@pytest.mark.parametrize('bad',[0.5,True,float('nan'),5])
def test_invalid_extent(bad):
    with pytest.raises(EnergyBallError): BallChoices(radius_personal=bad)
