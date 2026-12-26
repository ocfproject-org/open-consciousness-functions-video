# SPDX-License-Identifier: Apache-2.0
"""Native-resolution, local-only Blender still/clip probe for coastal scenes."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import struct
import sys

import bpy

SOURCE = Path(__file__).resolve()
sys.path.insert(0, str(SOURCE.parent))
import coastal_scene


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def atomic_json(path, obj):
    tmp=path.with_name(path.name+'.partial')
    if path.is_symlink() or tmp.is_symlink():
        raise ValueError('Unsafe local receipt')
    with tmp.open('w',encoding='utf-8') as stream:
        json.dump(obj,stream,indent=2,sort_keys=True)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp,path)


def png_record(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Missing or unsafe frame')
    with path.open('rb') as stream:
        h=stream.read(24)
    if len(h)!=24 or h[:8]!=b'\x89PNG\r\n\x1a\n' or h[12:16]!=b'IHDR' or struct.unpack('>II',h[16:24])!=(1920,1080):
        raise ValueError('Unexpected native frame dimensions')
    return {'name':path.name,'bytes':path.stat().st_size,'sha256':sha(path)}


def quarantine(path):
    if path.is_symlink():
        raise ValueError('Unsafe checkpoint path')
    if path.exists():
        for i in range(1000):
            dest=path.with_name(f'{path.name}.orphan-{i}')
            if not dest.exists() and not dest.is_symlink():
                path.rename(dest)
                return
        raise ValueError('Too many checkpoint orphans')


def render_setup(job):
    s=bpy.context.scene
    s.render.resolution_x=1920
    s.render.resolution_y=1080
    s.render.resolution_percentage=100
    s.render.fps=24
    s.render.image_settings.file_format='PNG'
    s.render.image_settings.color_mode='RGB'
    s.render.image_settings.color_depth='8'
    s.render.film_transparent=False
    s.render.threads_mode='FIXED'
    s.render.threads=4
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure=0.0
    samples=job['samples']
    if type(samples) is not int or not 1<=samples<=64:
        raise ValueError('Invalid bounded proof samples')
    if job['engine']=='eevee':
        s.render.engine='BLENDER_EEVEE'
        s.eevee.taa_render_samples=samples
        s.eevee.use_shadows=True
        s.eevee.shadow_pool_size='512'
        s.eevee.shadow_ray_count=3
        s.eevee.shadow_step_count=8
        s.eevee.use_raytracing=True
        s.eevee.ray_tracing_method='SCREEN'
        s.eevee.use_fast_gi=True
        s.eevee.fast_gi_quality=.5
        s.eevee.fast_gi_distance=6.0
        s.eevee.fast_gi_step_count=12
        s.eevee.fast_gi_ray_count=3
        # Reflections outside the viewport use the procedural world/probe.
    elif job['engine']=='cycles-optix':
        s.render.engine='CYCLES'
        prefs=bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type='OPTIX'
        prefs.refresh_devices()
        gpu=[d for d in prefs.devices if d.type=='OPTIX' and 'RTX 3060' in d.name]
        if len(gpu)!=1:
            raise ValueError('Authorized personal RTX 3060 OptiX unavailable')
        for d in prefs.devices:
            d.use=(d==gpu[0])
        s.cycles.device='GPU'
        s.cycles.samples=samples
        s.cycles.use_denoising=True
        s.cycles.denoiser='OPTIX'
        s.cycles.max_bounces=6
        s.cycles.diffuse_bounces=3
        s.cycles.glossy_bounces=3
    else:
        raise ValueError('Unapproved renderer')


def main():
    job_path=Path(sys.argv[sys.argv.index('--')+1]).resolve(strict=True)
    job=json.loads(job_path.read_text(encoding='utf-8'))
    actual={SOURCE.name:sha(SOURCE), 'coastal_scene.py':sha(SOURCE.with_name('coastal_scene.py'))}
    if job['module_hashes']!=actual:
        raise ValueError('Exact Blender source files differ from admitted job')
    output=Path(job['output_root']).resolve(strict=True)
    if job_path.parent!=output or not 1<=len(job['frames'])<=216:
        raise ValueError('Unexpected output root or proof frame quota')
    if job['max_output_bytes']!=2_000_000_000:
        raise ValueError('Unexpected output quota')
    job_sha=sha(job_path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import gpu
    gpu.init()
    backend=gpu.platform.backend_type_get()
    renderer=gpu.platform.renderer_get()
    if backend != job['gpu_backend'] or 'RTX 3060' not in renderer or 'NVIDIA' not in gpu.platform.vendor_get():
        raise ValueError('Unexpected Blender GPU backend/renderer; refusing fallback')
    print('OCF_COASTAL_GPU',backend,renderer,flush=True)
    coast=coastal_scene.build(job['seed'])
    camera=coastal_scene.create_camera()
    render_setup(job)
    if any(img.source=='FILE' for img in bpy.data.images):
        raise ValueError('Unexpected file-backed images')
    print('OCF_COASTAL_READY',json.dumps(coast['counts'],sort_keys=True),flush=True)
    poses=[]
    total=sum(p.stat().st_size for p in output.iterdir() if p.is_file() and not p.is_symlink() and '.png' in p.name)
    for i,frame in enumerate(job['frames']):
        dest=output/f'frame-{i:06d}.png'
        part=output/f'frame-{i:06d}.partial.png'
        checkpoint=output/f'frame-{i:06d}.receipt.json'
        pose=coastal_scene.update(coast,camera,frame)
        poses.append({**frame,**pose})
        if checkpoint.is_file() and not checkpoint.is_symlink() and dest.is_file() and not dest.is_symlink():
            try:
                record=png_record(dest)
                if json.loads(checkpoint.read_text(encoding='utf-8'))=={'job_sha256':job_sha,'index':i,'source':frame,'pose':pose,'file':record}:
                    print('OCF_COASTAL_REUSED',i,flush=True)
                    continue
            except (OSError,ValueError):
                pass
        for p in (dest,part,checkpoint):
            quarantine(p)
        if total>=job['max_output_bytes']:
            raise ValueError('Output quota exceeded before frame')
        bpy.context.scene.render.filepath=str(part)
        bpy.ops.render.render(write_still=True)
        record=png_record(part)
        if total+record['bytes']>job['max_output_bytes']:
            raise ValueError('Output quota exceeded after frame')
        os.replace(part,dest)
        record['name']=dest.name
        atomic_json(checkpoint,{'job_sha256':job_sha,'index':i,'source':frame,'pose':pose,'file':record})
        total+=record['bytes']
        print('OCF_COASTAL_FRAME',i,record['sha256'],flush=True)
    atomic_json(output/'scene-receipt.json',{'job_sha256':job_sha,'schema_version':1,'module_hashes':actual,
        'counts':coast['counts'],'frames':poses,'renderer_version':bpy.app.version_string,
        'renderer_build':bpy.app.build_hash.decode('ascii'),'gpu_backend':backend,'gpu_renderer':renderer,'engine':job['engine'],'samples':job['samples'],
        'seed':job['seed'],'width':1920,'height':1080,'fps':24,'audio':'none','output':'original procedural coastal scene'})


if __name__=='__main__':
    main()
