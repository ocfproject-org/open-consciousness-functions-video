# SPDX-License-Identifier: Apache-2.0
"""Run the bounded native coastal proof on the authorized personal GPU.

No external inputs, no downloads. Source clock, both script hashes and renderer
controls are persisted in an immutable job; per-frame sidecar hashes resume
only identical jobs. Stop only this owned child process on thermal breach.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import signal
import shutil
import subprocess
import time

ROOT=Path(__file__).resolve().parents[1]
VULKAN_ICD=Path('/usr/share/vulkan/icd.d/nvidia_icd.json')
GPU_DEVICE='10de/2520/0'
SCRIPTS=ROOT/'renderers'/'blender'
QUOTA=2_000_000_000


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def frame(ms, reduced=False):
    t=Fraction(ms)
    if not 0<=t<=180000:
        raise ValueError('Coastal proof clock out of range')
    return {'scene_id':'coast','source_time_ms':{'numerator':t.numerator,'denominator':t.denominator},
            'source_ms':float(t),'source_sample':int(t*48),'camera_distance_m':float(t*Fraction(22,100000)),
            'reduced_motion':reduced,'motion_scale':0.0 if reduced else 1.0}


def gpu_state():
    result=subprocess.run(['nvidia-smi','--query-gpu=name,temperature.gpu,memory.used,utilization.gpu','--format=csv,noheader,nounits'],
                          text=True,capture_output=True,timeout=8,check=True)
    rows=result.stdout.strip().splitlines()
    if len(rows)!=1 or 'RTX 3060' not in rows[0]:
        raise RuntimeError('Authorized sole personal RTX 3060 is not present')
    name,temp,mem,util=map(str.strip,rows[0].split(','))
    return {'gpu':name,'temp_c':float(temp),'memory_mib':int(mem),'utilization_pct':int(util)}


def stop_owned(proc):
    if proc.poll() is None:
        os.killpg(proc.pid,signal.SIGINT)
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid,signal.SIGTERM)
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGKILL)
                proc.wait()


def atomic_json(path,obj):
    tmp=path.with_name(path.name+'.partial')
    if tmp.is_symlink() or path.is_symlink():
        raise ValueError('Unsafe proof receipt')
    with tmp.open('w',encoding='utf-8') as stream:
        json.dump(obj,stream,indent=2,sort_keys=True)
        stream.write('\n')
        stream.flush();os.fsync(stream.fileno())
    os.replace(tmp,path)


def run(blender,job_path,output):
    attempts=[]
    thermal=output/'gpu-thermal.jsonl'
    with thermal.open('a',encoding='utf-8') as tm:
        def record(state, event):
            row={'wall_unix':time.time(),'event':event,**state}
            tm.write(json.dumps(row,sort_keys=True)+'\n');tm.flush()
        for attempt in range(4):
            # Require a cool starting device even after a process stop.
            cool_deadline=time.monotonic()+300
            while True:
                state=gpu_state();record(state,'before_launch')
                if state['temp_c']<70:
                    break
                if time.monotonic()>cool_deadline:
                    raise RuntimeError('Personal GPU did not cool below 70 C')
                time.sleep(8)
            # Runtime renderer is bounded to this exact process group.
            log_path=output/'blender.log'
            with log_path.open('a',encoding='utf-8') as log:
                proc=subprocess.Popen([str(blender),'--background','--factory-startup','--disable-autoexec','--threads','4',
                                       '--gpu-backend','vulkan','--gpu-device',GPU_DEVICE,'--gpu-device-no-fallback',
                                       '--python-exit-code','1','--python',str(SCRIPTS/'coastal_probe.py'),'--',str(job_path)],
                                      stdout=log,stderr=subprocess.STDOUT,start_new_session=True,
                                      env={**os.environ, 'VK_ICD_FILENAMES':str(VULKAN_ICD)})
                started=time.monotonic();hot_since=None;thermal_stop=False;peak=state['temp_c'];peak_mem=state['memory_mib']
                try:
                    while proc.poll() is None:
                        time.sleep(3)
                        if proc.poll() is not None:
                            break
                        now=time.monotonic();state=gpu_state();record(state,'running')
                        peak=max(peak,state['temp_c']);peak_mem=max(peak_mem,state['memory_mib'])
                        if state['temp_c']>=88:
                            if hot_since is None: hot_since=now
                        else: hot_since=None
                        if state['temp_c']>90 or (hot_since is not None and now-hot_since>=15):
                            record(state,'thermal_stop');thermal_stop=True;stop_owned(proc);break
                        if now-started>2700:
                            stop_owned(proc);raise RuntimeError('Owned proof process exceeded 45 minutes')
                except BaseException:
                    stop_owned(proc);raise
                finally:
                    if proc.poll() is None: stop_owned(proc)
                attempts.append({'attempt':attempt+1,'returncode':proc.returncode,'elapsed_s':round(time.monotonic()-started,3),
                                 'peak_temp_c':peak,'peak_memory_mib':peak_mem,'thermal_stop':thermal_stop})
                atomic_json(output/'run-receipt.json',{'attempts':attempts})
            if thermal_stop:
                continue
            if proc.returncode!=0:
                raise RuntimeError(f'Owned Blender proof failed; inspect {log_path}')
            state=gpu_state();record(state,'finished')
            return
    raise RuntimeError('Repeated thermal stops; identical checkpoint job retained')


def compose(output,job):
    count=len(job['frames']); movie=output/'silent-coastal-proof.mp4'
    if movie.exists() or movie.is_symlink():
        raise FileExistsError('Do not overwrite existing verified movie')
    partial=output/'silent-coastal-proof.partial.mp4'
    if partial.exists() or partial.is_symlink():
        raise FileExistsError('Inspect prior unverified partial movie before resuming composition')
    color='scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p,setsar=1,setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709'
    subprocess.run(['ffmpeg','-v','error','-framerate','24','-start_number','0','-i',str(output/'frame-%06d.png'),
                    '-vf',color,'-frames:v',str(count),'-an','-c:v','libx264','-preset','medium','-crf','19',
                    '-pix_fmt','yuv420p','-threads','4','-x264-params','colorprim=bt709:transfer=bt709:colormatrix=bt709:fullrange=off',
                    '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv','-movflags','+faststart',str(partial)],
                   check=True,timeout=600)
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',str(partial)],text=True,timeout=90))
    streams=probe['streams']
    if len(streams)!=1 or streams[0]['codec_type']!='video':
        raise ValueError('Unexpected nonvideo stream')
    stream=streams[0]
    if ((stream['width'],stream['height'])!=(1920,1080) or int(stream['nb_read_frames'])!=count or
        Fraction(stream['avg_frame_rate'])!=24 or Fraction(stream['duration'])!=Fraction(count,24) or
        stream.get('color_space')!='bt709' or stream.get('color_primaries')!='bt709' or stream.get('color_transfer')!='bt709' or stream.get('color_range')!='tv'):
        raise ValueError('Decoded proof timing or metadata differs')
    os.replace(partial,movie)
    atomic_json(output/'motion-proof-receipt.json',{'file':movie.name,'sha256':digest(movie),'bytes':movie.stat().st_size,
                'width':1920,'height':1080,'fps':24,'frame_count':count,'duration_seconds':count/24,'streams':1,'audio_streams':0,
                'color':'BT.709 limited','codec':'h264','first_source_time_ms':job['frames'][0]['source_time_ms'],
                'last_source_time_ms':job['frames'][-1]['source_time_ms']})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--blender',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    p.add_argument('--seed',type=int,default=20261225);p.add_argument('--samples',type=int,default=16)
    p.add_argument('--engine',choices=['eevee','cycles-optix'],default='eevee');p.add_argument('--reduced-motion',action='store_true')
    p.add_argument('--resume',action='store_true')
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--still-ms',nargs='+',type=int);mode.add_argument('--clip-ms',nargs=2,type=int)
    a=p.parse_args()
    if a.still_ms:
        if len(a.still_ms)>2:raise ValueError('At most two stills')
        frames=[frame(t,a.reduced_motion) for t in a.still_ms]
    else:
        start,duration=a.clip_ms
        if not 6000<=duration<=9000 or Fraction(start*24,1000).denominator!=1 or Fraction(duration*24,1000).denominator!=1:
            raise ValueError('Only 6–9 second exact 24 fps clips')
        frames=[frame(Fraction(start)+Fraction(i*1000,24),a.reduced_motion) for i in range(duration*24//1000)]
    if a.output.is_symlink():raise ValueError('Unsafe output root')
    if a.resume:
        output=a.output.resolve(strict=True)
    else:
        a.output.mkdir(parents=True,mode=0o700,exist_ok=False);output=a.output.resolve(strict=True)
    if not output.is_dir() or shutil.disk_usage(output).free<QUOTA*2:raise ValueError('Insufficient local disk reserve')
    blender=a.blender.resolve(strict=True)
    job_path=output/'job.json'
    job={'width':1920,'height':1080,'fps':24,'frames':frames,'seed':a.seed,'engine':a.engine,'samples':a.samples,
         'module_hashes':{n:digest(SCRIPTS/n) for n in ('coastal_scene.py','coastal_probe.py')},
         'runner_sha256':digest(Path(__file__)),'gpu_backend':'VULKAN','gpu_device':GPU_DEVICE,
         'nvidia_icd_sha256':digest(VULKAN_ICD),'output_root':str(output),'max_output_bytes':QUOTA}
    serialized=json.dumps(job,indent=2,sort_keys=True)+'\n'
    if a.resume:
        if job_path.is_symlink() or job_path.read_text(encoding='utf-8')!=serialized:raise ValueError('Resume requires identical job')
    else:
        job_path.write_text(serialized,encoding='utf-8')
    run(blender,job_path,output)
    receipt=json.loads((output/'scene-receipt.json').read_text())
    if receipt['job_sha256']!=digest(job_path) or len(receipt['frames'])!=len(frames):raise ValueError('Incomplete frame receipt')
    for i,f in enumerate(frames):
        rec=json.loads((output/f'frame-{i:06d}.receipt.json').read_text())
        path=output/f'frame-{i:06d}.png'
        if rec['job_sha256']!=digest(job_path) or rec['source']!=f or rec['file']['sha256']!=digest(path) or rec['file']['bytes']!=path.stat().st_size:
            raise ValueError('Frame hash/source mismatch')
    if a.clip_ms:compose(output,job)
    print('OCF_COASTAL_VERIFIED',output,flush=True)


if __name__=='__main__':main()
