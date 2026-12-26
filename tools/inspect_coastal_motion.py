# SPDX-License-Identifier: Apache-2.0
"""Independently decode the private 8s coastal proof and inspect temporal motion."""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import statistics
import subprocess


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def mean_abs(a,b):
    return sum(abs(x-y) for x,y in zip(a,b))/len(a)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);a=p.parse_args()
    root=a.output.resolve(strict=True);movie=root/'silent-coastal-proof.mp4'
    manifest=json.loads((root/'motion-proof-receipt.json').read_text())
    if manifest['sha256']!=sha(movie) or manifest['bytes']!=movie.stat().st_size:
        raise ValueError('Video receipt does not match decoded target')
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-show_format','-of','json',str(movie)],text=True,timeout=90))
    streams=info['streams']
    if len(streams)!=1 or streams[0]['codec_type']!='video':raise ValueError('Expected only video stream')
    s=streams[0];count=manifest['frame_count']
    if ((s['width'],s['height'])!=(1920,1080) or int(s['nb_read_frames'])!=count or
        Fraction(s['avg_frame_rate'])!=24 or Fraction(s['duration'])!=Fraction(count,24) or
        s.get('color_space')!='bt709' or s.get('color_primaries')!='bt709' or s.get('color_transfer')!='bt709' or s.get('color_range')!='tv'):
        raise ValueError('Decoded stream does not match exact proof')
    width,height=320,180
    data=subprocess.check_output(['ffmpeg','-v','error','-i',str(movie),'-vf',f'scale={width}:{height}:flags=area,format=gray',
                                  '-an','-f','rawvideo','-pix_fmt','gray','-threads','2','-'],timeout=90)
    if len(data)!=count*width*height:raise ValueError('Decoded grayscale frame byte count differs')
    frames=[data[i:i+width*height] for i in range(0,len(data),width*height)]
    adjacent=[mean_abs(x,y) for x,y in zip(frames,frames[1:])]
    means=[sum(f)/len(f) for f in frames]
    # Numeric visual cues, not photorealism or health assertions: near surf
    # and sand change on both sides of the stable horizon over the walk.
    crop=lambda f,x1,y1,x2,y2:b''.join(f[y*width+x1:y*width+x2] for y in range(y1,y2))
    sky_crop=mean_abs(crop(frames[0],0,0,320,57),crop(frames[-1],0,0,320,57))
    surf_crop=mean_abs(crop(frames[0],0,80,168,154),crop(frames[-1],0,80,168,154))
    shore_crop=mean_abs(crop(frames[0],179,104,320,180),crop(frames[-1],179,104,320,180))
    if surf_crop<1.0:raise ValueError('Decoded surf region did not change meaningfully')
    if max(abs(x-y) for x,y in zip(means,means[1:]))>10:raise ValueError('Abrupt mean-frame luminance change')
    qa=root/'qa';qa.mkdir(mode=0o700,exist_ok=False)
    chosen=[0,count//5,2*count//5,3*count//5,4*count//5,count-1]
    select='+'.join(f'eq(n\\,{i})' for i in chosen)
    sheet=qa/'contact-sheet.png'
    subprocess.run(['ffmpeg','-v','error','-i',str(movie),'-vf',f'select={select},scale=640:360,tile=3x2:padding=2:margin=2',
                    '-frames:v','1','-threads','2',str(sheet)],check=True,timeout=90)
    assert sheet.stat().st_size>0
    record={'schema_version':1,'video_sha256':manifest['sha256'],'decoded_frame_count':count,'decoded_rate':'24/1',
            'decoded_width':1920,'decoded_height':1080,'duration_seconds':count/24,'audio_streams':0,'color':'BT.709 limited',
            'contact_frame_indices':chosen,'contact_sheet_sha256':sha(sheet),'qa_downsample':[width,height],
            'mean_luma_min':min(means),'mean_luma_max':max(means),'mean_adjacent_luma_mae':statistics.mean(adjacent),
            'max_adjacent_luma_mae':max(adjacent),'max_adjacent_mean_luma_change':max(abs(x-y) for x,y in zip(means,means[1:])),
            'first_last_full_luma_mae':mean_abs(frames[0],frames[-1]),'first_last_sky_luma_mae':sky_crop,
            'first_last_surf_luma_mae':surf_crop,'first_last_shore_luma_mae':shore_crop,
            'note':'Temporal numeric checks are not photorealism/comfort proof; contact sheet requires visual inspection.'}
    (qa/'visual-qa.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    print(json.dumps(record,indent=2,sort_keys=True))


if __name__=='__main__':main()
