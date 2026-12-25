"""Original high-detail CPU procedural landscape (optional M1 quality profile).

Native-resolution matte painting, not an AI image or an enlarged low-poly
frame. Independent depth layers are evaluated from the absolute scene clock.
The optional dependencies are imported only for this explicit profile.
"""
from __future__ import annotations

from functools import lru_cache
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def _noise(rng, w, h, nx, ny):
    grid = rng.random((ny, nx), dtype=np.float32)
    return np.asarray(Image.fromarray(grid).resize((w, h), Image.Resampling.BICUBIC), np.float32).clip(0, 1)


def _fbm(rng, w, h):
    return (.42 * _noise(rng, w, h, 7, 5) + .27 * _noise(rng, w, h, 23, 14)
            + .17 * _noise(rng, w, h, 67, 39) + .09 * _noise(rng, w, h, 177, 100)
            + .05 * _noise(rng, w, h, 380, 220))


def _mix(a, b, t):
    return a * (1 - t[..., None]) + b * t[..., None]


def _rgb(arr):
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def _color(a, b, t):
    return tuple(int(x + (y-x)*t) for x, y in zip(a, b))


def _shade(rgb, amount):
    return tuple(max(0, min(255, round(v + amount))) for v in rgb)


def _curve(rng, w, amplitude, frequency):
    x = np.linspace(0, 1, w, dtype=np.float32)
    result = np.zeros(w, np.float32)
    for octave in range(7):
        result += np.sin(x * math.tau * frequency * (1.89 ** octave) + rng.uniform(0, math.tau)) * amplitude * .52**octave
    return result


def _world_noise(x,z,seed):
    ix=np.floor(x).astype(np.int32);iz=np.floor(z).astype(np.int32)
    fx=x-ix;fz=z-iz;fx=fx*fx*(3-2*fx);fz=fz*fz*(3-2*fz)
    def h(i,j):
        q=i.astype(np.uint32)*np.uint32(0x85ebca6b)^j.astype(np.uint32)*np.uint32(0xc2b2ae35)^np.uint32(seed)
        q ^= q >> np.uint32(16);q *= np.uint32(0x7feb352d);q ^= q >> np.uint32(15)
        return q.astype(np.float32)/np.float32(4294967295)*2-1
    a=h(ix,iz)*(1-fx)+h(ix+1,iz)*fx;b=h(ix,iz+1)*(1-fx)+h(ix+1,iz+1)*fx
    return (a*(1-fz)+b*fz).astype(np.float32)


def _ground_and_sky(w, h, seed, forest):
    """Atmospheric matte with a perspective ground plane, native texture."""
    rng = np.random.default_rng(seed + 711)
    x, y = np.meshgrid(np.linspace(0, 1, w, dtype=np.float32), np.linspace(0, 1, h, dtype=np.float32))
    horizon = .49 if forest else .47
    sunx, suny = .68, .19
    t = np.clip(y / horizon, 0, 1)
    sky = _mix(np.array([52, 91, 116]), np.array([210, 203, 163]), t**.72)
    dist = ((x - sunx) * w/h)**2 + (y-suny)**2
    glow = np.exp(-dist/.035)
    halo = np.exp(-dist/.0042)
    sky = _mix(sky, np.array([246, 202, 128]), .44*glow)
    sky = _mix(sky, np.array([255, 238, 173]), .7*halo)
    sun_core=np.exp(-dist/.000095)
    sky = _mix(sky,np.array([255,245,202]),sun_core*.90)
    n = _fbm(rng, w, h)
    cloud = np.clip((n-.48)*2.5, 0, 1) * np.clip((horizon-y)*5, 0, 1)
    cloud *= .72 + .28*np.exp(-dist/.15)
    cloud_rgb = _mix(np.broadcast_to(np.array([153, 171, 169]), sky.shape), np.array([247, 225, 185]), np.clip(n + glow*.4, 0, 1))
    sky = _mix(sky, cloud_rgb, cloud*.58)
    # Foggy stacked terrain ridges, varying topology and native material grain.
    result = sky.copy()
    noise = _fbm(rng,w,h)
    for i,(base, amp, freq, clr, fog) in enumerate([
        (.42,.057,1.7,(111,146,151),.54),
        (.48,.040,1.1,(77,122,124),.43),
        (.52,.032,1.3,(58,101,98),.27),
        (.555,.018,2.1,(54,90,72),.18),
    ]):
        crest = base + _curve(rng,w,amp,freq)[None,:]
        edge = np.clip((y-crest)*h/3,0,1)
        slope = np.clip((y-crest)*7,0,1)
        terrain = np.broadcast_to(np.asarray(clr,dtype=np.float32),result.shape).copy()
        relief=np.sin((x*35+y*26+noise*6)*math.pi)*np.clip(1-slope*1.8,0,1)
        terrain += ((noise-.5)*35 + slope*8 + relief*3)[...,None]
        terrain = _mix(terrain,np.array([169,184,160]),np.clip(fog*(1-slope*.7),0,1))
        result = _mix(result,terrain,edge)
    # World-space repeating-but-aperiodic grain projected onto perspective.
    # Distance grows toward the horizon, giving finer detail in the far field.
    low = np.maximum((y-horizon),.011)
    z = 1.8/low
    wx = (x-.5)*z*2.35
    wz = z
    # Meandering trail in world units: widening naturally in screen space.
    centre = .42*np.sin(wz*.22) + .19*np.sin(wz*.67)
    path_half = 1.0 if forest else .7
    pathdist = np.abs(wx-centre)
    path = np.clip((path_half + .38 - pathdist)/.65,0,1)
    path *= np.clip((y-horizon)*19,0,1)
    # Native random field plus world-space patterns give dirt/grass texture.
    gr = _fbm(rng,w,h)
    fine = rng.random((h,w),dtype=np.float32)-.5
    world = .65*_world_noise(wx*.9,wz*.75,seed+19)+.35*_world_noise(wx*4.3,wz*3.7,seed+81)
    dapple = np.clip(.5+1.9*(gr-.5)+.26*world+.38*glow,0,1)
    if forest:
        ground = _mix(np.broadcast_to(np.array([35,63,46]),result.shape), np.array([124,136,70]),dapple)
        trail = _mix(np.broadcast_to(np.array([73,68,48]),result.shape),np.array([187,161,110]),dapple)
    else:
        ground = _mix(np.broadcast_to(np.array([60,95,50]),result.shape),np.array([160,169,83]),dapple)
        trail = _mix(np.broadcast_to(np.array([99,96,59]),result.shape),np.array([185,165,112]),dapple)
    grit = (gr-.5)*42 + fine*17*np.clip((y-horizon)*4,0,1) + world*5
    ground += grit[...,None]
    trail += (grit*1.1)[...,None]
    ground = _mix(ground,trail,path*(.40 if not forest else .92))
    fog = np.exp(-np.maximum(y-horizon,0)*15)*.60
    ground = _mix(ground,np.array([147,165,132]),fog)
    ground_y=horizon+.044+_curve(rng,w,.012,1.25)[None,:]
    ground_alpha = np.clip((y-ground_y)*h/6,0,1)
    result = _mix(result,ground,ground_alpha)
    # Slight painterly grain and lens-like edge falloff (no hard vignette).
    grain = rng.normal(0,.9,(h,w)).astype(np.float32)
    result += grain[...,None]
    vignette = np.clip(((x-.5)*1.25)**2+((y-.44)*.82)**2,0,1)*(.23 if forest else .12)
    result *= (1-vignette[...,None])
    return _rgb(result), horizon


def _line_segment(draw, a, b, width, color):
    """Tapered organic limb with a warm-side bark highlight."""
    if width < 1: return
    dx,dy=b[0]-a[0],b[1]-a[1]; length=math.hypot(dx,dy) or 1
    px,py=-dy/length*width/2,dx/length*width/2
    poly=[(a[0]+px,a[1]+py),(a[0]-px,a[1]-py),(b[0]-px*.72,b[1]-py*.72),(b[0]+px*.72,b[1]+py*.72)]
    draw.polygon(poly,fill=_shade(color,-12))
    if width>2:
        # Directional bark roundness across the taper, not a flat strip.
        for low,high,light in [(-.78,-.28,-5),(-.28,.18,7),(.18,.60,21),(.60,.88,9)]:
            draw.polygon([(a[0]+px*low,a[1]+py*low),(a[0]+px*high,a[1]+py*high),
                          (b[0]+px*high*.72,b[1]+py*high*.72),(b[0]+px*low*.72,b[1]+py*low*.72)],fill=_shade(color,light))


def _leaf_cluster(draw,cx,cy,rx,ry,rng,palette,detail):
    """Fractal irregular leaf bunches, tiny angled blades and dappled highlights."""
    if rx < .7 or ry < .7: return
    # Dense asymmetric, silhouette-shaping small bunches. Unlike circles,
    # jagged varying polygons admit gaps and discontinuous leaf edges.
    count=max(17,int(28*detail))
    bunches=[]
    for _ in range(count):
        a=rng.random()*math.tau;r=math.sqrt(rng.random())*.91
        x=cx+math.cos(a)*r*rx;y=cy+math.sin(a)*r*ry
        rw=rx*rng.uniform(.09,.23);rh=ry*rng.uniform(.09,.24)
        # Directional illumination: warm highlights above and to the right,
        # cooler/darker foliage within and below the crown.
        light=max(0.,min(1.,.38+(x-cx)/max(1,rx)*.25-(y-cy)/max(1,ry)*.30+rng.uniform(-.25,.25)))
        base=_color(palette[0],palette[3],float(light))
        points=[]
        for j in range(13):
            p=math.tau*j/13; r2=rng.uniform(.60,1.16)
            points.append((x+math.cos(p)*rw*r2,y+math.sin(p)*rh*r2))
        draw.polygon(points,fill=base)
        bunches.append((x,y,rw,rh,base))
    # Each bunch contains little leaves (not circles with flat fill).
    # Near crowns receive hundreds of micro-strokes with variable orientation,
    # color and size; distant silhouettes keep their atmospheric texture.
    for x,y,rw,rh,base in bunches:
        n=max(5,int(9*detail + math.sqrt(rw*rh)*1.4))
        for _ in range(n):
            a=rng.random()*math.tau;r=math.sqrt(rng.random())
            lx=x+math.cos(a)*rw*r;ly=y+math.sin(a)*rh*r
            le=max(.45,min(5.5,rng.uniform(.08,.20)*min(rw,rh)))
            aspect=rng.uniform(.44,.83);angle=rng.uniform(-math.pi,math.pi)
            dx,dy=math.cos(angle)*le,math.sin(angle)*le
            nx,ny=-dy*aspect,dx*aspect
            amount=rng.uniform(-21,24)+(1-r)*7-(ly-y)/max(rh,1)*7
            color=_shade(base,amount)
            draw.polygon([(lx-dx,ly-dy),(lx+nx*.58,ly+ny*.58),(lx+dx,ly+dy),
                          (lx-nx,ly-ny)],fill=color)
            if le>2 and rng.random()<.09:
                draw.line((lx-dx*.65,ly-dy*.65,lx+dx*.3,ly+dy*.3),fill=_shade(color,12),width=1)


def _tree(trunk_image, leaf_image, x, foot, height, rng, depth, evergreen=False):
    """Unique tree with articulated branching, bark and mixed crown shapes."""
    td=ImageDraw.Draw(trunk_image); ld=ImageDraw.Draw(leaf_image)
    if height < 5: return
    w=height*rng.uniform(.055,.090) * (1.45 if depth<.22 else 1)
    fog=min(.70,depth*.78)
    bark=_color((52,44,32),(120,139,124),fog)
    green0=(21,47,32) if not evergreen else (18,47,36)
    green1=(52,82,47) if not evergreen else (40,77,51)
    green2=(85,112,54) if not evergreen else (68,98,54)
    green3=(139,153,73) if not evergreen else (105,128,66)
    palette=[_color(c,(132,155,135),fog) for c in (green0,green1,green2,green3,_shade(green3,18))]
    # Trunk tapered and gently bent with irregular bark edges.
    lean=rng.uniform(-.11,.11)*height
    pts=[]
    for i in range(8):
        t=i/7
        pts.append((x+lean*t+rng.uniform(-.012,.012)*height*math.sin(t*math.pi),foot-height*.84*t))
    for i,(a,b) in enumerate(zip(pts,pts[1:])):
        width=max(.6,w*(1-i/7)**1.35)
        _line_segment(td,a,b,width,_shade(bark,rng.uniform(-7,7)))
        if width>6:
            for j in range(max(3,int(width*.7))):
                shift=rng.uniform(-.43,.43)*width
                color=_shade(bark,rng.uniform(-20,23))
                q=rng.uniform(.18,.7); lx=a[0]+(b[0]-a[0])*q+shift*(1-q*.18); ly=a[1]+(b[1]-a[1])*q
                tx=rng.uniform(.2,.8);td.line([(a[0]+shift,a[1]),(lx+rng.uniform(-1.5,1.5),ly),
                    (lx+(b[0]+shift*.80-lx)*tx,ly+(b[1]-ly)*tx)],fill=color,width=max(1,int(width*.019)))
    # Ground roots, tangent to perspective ground. Distinct near trees.
    if depth<.35:
        for sign in (-1,1):
            start=(x+sign*w*.24,foot-w*.06);end=(x+sign*w*rng.uniform(.63,1.0),foot+w*.12)
            _line_segment(td,start,end,w*.28,_shade(bark,-8))
    clusters=[]
    for i in range(rng.randint(7,11)):
        t=(.29 if evergreen else .43)+i*(.045 if evergreen else .038) + rng.uniform(0,.025)
        t=min(t,.77)
        idx=min(6, max(1,round(t/.84*7)))
        bx,by=pts[idx]
        sign=(-1 if i%2 else 1)
        spread=height*(.20 if evergreen else .27)*(1-.62*t)*rng.uniform(.68,1.35)
        end=(bx+sign*spread,by-height*rng.uniform(.072,.18))
        mid=(bx+sign*spread*.43,by-height*rng.uniform(.025,.08))
        limb=max(.7,w*(.22+.14*(1-t)))
        _line_segment(td,(bx,by),mid,limb,bark)
        _line_segment(td,mid,end,limb*.62,_shade(bark,6))
        for _ in range(3):
            dx=rng.uniform(-.10,.10)*height;dy=-rng.uniform(.035,.10)*height
            ep=(end[0]+dx,end[1]+dy)
            _line_segment(td,end,ep,limb*.23,_shade(bark,8))
            clusters.append((ep[0],ep[1],height*rng.uniform(.047,.095),height*rng.uniform(.035,.073)))
        clusters.append((end[0],end[1],height*rng.uniform(.087,.135),height*rng.uniform(.058,.096)))
    clusters.append((pts[-1][0],pts[-1][1]-height*.06,height*.12,height*.13))
    # Outer crown clusters and warm speckles; depth controls texture density.
    detail=max(.35,min(2.6,height/250))
    for cx,cy,rx,ry in clusters:
        _leaf_cluster(ld,cx,cy,rx,ry,rng,palette,detail)


def _grass_layer(w,h,seed,forest,horizon):
    rng=random.Random(seed+6314)
    image=Image.new('RGBA',(w,h)); d=ImageDraw.Draw(image)
    # Thousands of native-resolution, perspective-scaled curved blades;
    # clustered rather than uniformly repeating across the field.
    for _ in range(17000 if forest else 23000):
        y=h*(horizon+.06 + (.94-horizon)*rng.random()**.57)
        x=rng.random()*w
        near=max(0,(y/h-horizon)/(1-horizon))
        z=1.8/max(.011,y/h-horizon); wx=(x/w-.5)*z*2.35
        centre=.42*math.sin(z*.22)+.19*math.sin(z*.67)
        if abs(wx-centre)<(1.08 if forest else .73) and rng.random()<.95:continue
        length=h*rng.uniform(.0017,.014)*near**1.75
        if forest: length*=1.03
        lean=rng.uniform(-1.1,1.1)*length
        width=max(1,round(length*rng.uniform(.045,.12)))
        base=_color((47,82,43),(154,155,78),rng.random()**1.3)
        fog=(1-near)*.48
        base=_color(base,(135,153,121),fog)
        d.line([(x,y),(x+lean*.42,y-length*.63),(x+lean,y-length)],fill=(*base,225),width=width)
        if near>.38 and rng.random()<.09:
            d.line([(x,y),(x+lean*.38,y-length*.6)],fill=(*_shade(base,-12),205),width=1)
        if not forest and near>.48 and rng.random()<.021:
            r=max(.65,near*rng.uniform(1.3,3.5)*h/1080)
            color=rng.choice([(235,218,154),(242,235,196),(182,173,197),(224,204,110)])
            cx,cy=x+lean,y-length
            for a in (0,1.57,3.14,4.71):
                px=cx+math.cos(a)*r*.60;py=cy+math.sin(a)*r*.60
                d.ellipse((px-r*.55,py-r*.55,px+r*.55,py+r*.55),fill=(*color,220))
            d.ellipse((cx-r*.3,cy-r*.3,cx+r*.3,cy+r*.3),fill=(169,135,67,240))
    # Larger foreground native fronds and tuft clusters frame the shot, not a
    # repetitive lawn. Leaves grow outward along a curved tapered stem.
    for _ in range(180 if forest else 100):
        y=h*rng.uniform(.81,1.06);x=w*rng.uniform(0,1)
        z=1.8/max(.011,y/h-horizon);wx=(x/w-.5)*z*2.35
        if abs(wx-(.42*math.sin(z*.22)+.19*math.sin(z*.67)))<1.18:continue
        scale=h*rng.uniform(.018,.065)*(max(0,(y/h-horizon)/(1-horizon))**1.5)
        if forest:
            for j in range(rng.randint(4,8)):
                angle=rng.uniform(-1.1,1.1);length=scale*rng.uniform(.55,1.25)
                endx=x+math.sin(angle)*length;endy=y-math.cos(angle)*length
                baseclr=_color((37,76,43),(126,149,75),rng.random())
                d.line([(x,y),(x+(endx-x)*.35,y+(endy-y)*.55),(endx,endy)],fill=(*_shade(baseclr,12),235),width=max(1,int(length*.019)))
                for k in range(1,9):
                    t=k/9;px=x+(endx-x)*t*t;py=y+(endy-y)*t
                    blade=length*.18*math.sin(math.pi*t)*rng.uniform(.7,1.3)
                    for sign in (-1,1):
                        tx=px+sign*blade*math.cos(angle)+(endx-x)*.08;ty=py+sign*blade*math.sin(angle)-blade*.30
                        d.polygon([(px,py),(px+sign*blade*.42,py-blade*.35),(tx,ty),(px+sign*blade*.58,py+blade*.20)],fill=(*_shade(baseclr,rng.uniform(-10,15)),220))
        else:
            for j in range(4):
                le=scale*rng.uniform(.5,1.1);lean=rng.uniform(-.7,.7)*le
                clr=_color((57,98,48),(168,173,81),rng.random())
                d.line([(x,y),(x+lean*.3,y-le*.58),(x+lean,y-le)],fill=(*clr,225),width=max(1,int(le*.055)))
                if rng.random()<.28:
                    petal=rng.uniform(.9,2.2)*h/720
                    cx,cy=x+lean,y-le
                    for a in (0,1.26,2.51,3.77,5.03):
                        px=cx+math.cos(a)*petal;py=cy+math.sin(a)*petal
                        d.ellipse((px-petal*.65,py-petal*.65,px+petal*.65,py+petal*.65),fill=(226,221,174,235))
                    d.ellipse((cx-petal*.45,cy-petal*.45,cx+petal*.45,cy+petal*.45),fill=(194,153,74,245))
    # Pebbles / irregular litter at forest track edges, visible in perspective.
    if forest:
        for _ in range(950):
            y=rng.uniform(.60,.985)*h; x=rng.uniform(.23,.77)*w
            z=1.8/(y/h-horizon);wx=(x/w-.5)*z*2.35
            if abs(wx-(.42*math.sin(z*.22)+.19*math.sin(z*.67)))>1.18:continue
            near=(y/h-horizon)/(1-horizon); r=max(.4,near**2*rng.uniform(1,4.5)*h/720)
            clr=rng.choice([(97,87,59),(133,115,77),(169,152,107),(75,70,51)])
            d.ellipse((x-r,y-r*.4,x+r,y+r*.4),fill=(*clr,190))
            d.line((x-r*.6,y-r*.36,x+r*.25,y-r*.36),fill=(*_shade(clr,22),150),width=1)
    return image


class CinematicScene:
    """Native scenery/depth matte. A bounded crop of each independently moving layer."""
    def __init__(self,width,height,seed,forest):
        self.width,self.height=width,height
        self.pad_x=max(40,int(width*.105));self.pad_y=max(24,int(height*.09))
        w,h=width+2*self.pad_x,height+2*self.pad_y
        self.w,self.h=w,h
        self.forest=forest
        self.background,self.horizon=_ground_and_sky(w,h,seed,forest)
        rng=random.Random(seed+8113+(13 if forest else 0))
        # Atmosphere and progressively closer vegetation planes.
        self.layers=[]
        far_trunk=Image.new('RGBA',(w,h));far_leaf=Image.new('RGBA',(w,h))
        number=76 if forest else 105
        for i in range(number):
            x=(i+rng.uniform(-.9,.9))*w/number
            foot=h*(self.horizon+.087+rng.uniform(-.008,.014));size=h*rng.uniform(.035,.09)
            if forest and .43*w<x<.57*w:continue
            if not forest and .40*w<x<.64*w:continue
            _tree(far_trunk,far_leaf,x,foot,size,rng,.84,rng.random()<.3)
        far_trunk.alpha_composite(far_leaf)
        # A gently rolling grass rise hides the bases of distant trees; their
        # feet stay behind terrain instead of floating above the horizon.
        ground_mask=Image.new("L",(w,h));gd=ImageDraw.Draw(ground_mask)
        crest=[(i*w/48,h*(self.horizon+.077+.006*math.sin(i*.27)+.003*math.sin(i*.71))) for i in range(49)]
        gd.polygon([*crest,(w,h),(0,h)],fill=255)
        occlusion=self.background.convert("RGBA");occlusion.putalpha(ground_mask.filter(ImageFilter.GaussianBlur(.8)))
        far_trunk.alpha_composite(occlusion)
        self.layers.append((far_trunk.filter(ImageFilter.GaussianBlur(.60)),.19,False))
        if forest:
            for plane, (n,y0,y1,minh,maxh) in enumerate(((23,.60,.73,.22,.38),(11,.72,.91,.40,.68),(4,.92,1.17,.90,1.30))):
                trunk=Image.new('RGBA',(w,h));leaves=Image.new('RGBA',(w,h))
                entries=[]
                for i in range(n):
                    side=(-1 if i%2 else 1);foot=rng.uniform(y0,y1)*h;size=h*rng.uniform(minh,maxh)
                    if plane==2:
                        xn=rng.uniform(-.03,.14) if side<0 else rng.uniform(.86,1.04)
                    else:
                        xn=rng.uniform(.04,.39) if side<0 else rng.uniform(.63,.98)
                    entries.append((foot,xn*w,size))
                if plane==2: entries.extend([(1.12*h,.095*w,1.36*h),(1.09*h,.95*w,1.38*h)])
                shadow=Image.new("RGBA",(w,h));sd=ImageDraw.Draw(shadow)
                for foot,x,size in sorted(entries):
                    sd.ellipse((x-size*.23,foot-size*.018,x+size*.06,foot+size*.035),fill=(25,39,25,75))
                    _tree(trunk,leaves,x,foot,size,rng,.65-plane*.23,rng.random()<.18)
                shadow=shadow.filter(ImageFilter.GaussianBlur(max(1,h*.0025)))
                shadow.alpha_composite(trunk); trunk=shadow
                self.layers.append((trunk,.42+plane*.21,False))
                self.layers.append((leaves,.42+plane*.21,True))
        else:
            # A few distant taller copses, leave an open vista and visible sky.
            trunk=Image.new('RGBA',(w,h));leaves=Image.new('RGBA',(w,h))
            for centre in (.13,.81,.94):
                for i in range(4):
                    _tree(trunk,leaves,w*(centre+rng.uniform(-.045,.045)),h*rng.uniform(.579,.62),h*rng.uniform(.09,.16),rng,.58,rng.random()<.15)
            trunk.alpha_composite(leaves);self.layers.append((trunk,.37,False))
        self.layers.append((_grass_layer(w,h,seed,forest,self.horizon),1.08,True))
        # A smooth atmospheric shaft/mist overlay adds back-lit contrast
        # without rapid flashes or artificial outlines.
        yy,xx=np.meshgrid(np.linspace(0,1,h,dtype=np.float32),np.linspace(0,1,w,dtype=np.float32),indexing='ij')
        sun=np.exp(-(((xx-.68)*w/h)**2+(yy-.19)**2)/.057)
        mist=np.exp(-((yy-(self.horizon+.025))/.068)**2)*(.7 if forest else 1.)
        shaft=np.exp(-((xx-(.68-(yy-.19)*.29))/.09)**2)*np.clip((yy-.19)*4,0,1)*np.clip((.88-yy)*2,0,1)
        if forest:
            # Overlapping diffuse warm shafts, fan downward from sunlight.
            for a0,thick,weight in ((.39,.024,1.0),(.62,.036,.67),(.85,.026,.55)):
                shaft+=np.exp(-((xx-(.68-(yy-.19)*a0))/thick)**2)*np.clip((yy-.19)*4,0,1)*np.clip((.94-yy)*2,0,1)*weight
        a=np.clip((sun*19+mist*13+shaft*(25 if forest else 3)),0,61).astype(np.uint8)
        light=np.empty((h,w,4),dtype=np.uint8);light[:,:,:3]=(244,221,171);light[:,:,3]=a
        self.light=Image.fromarray(light)
        # Stable depth-independent cinematic falloff. Cool shadow corners and
        # warm central clearing keep the composition intentional.
        vignette=np.clip(((xx-.5)*1.68)**2+((yy-.46)*.92)**2-.09,0,.60)
        dark=np.empty((h,w,4),dtype=np.uint8);dark[:,:,:3]=(20,41,43);dark[:,:,3]=(vignette*(70 if forest else 39)).astype(np.uint8)
        self.vignette=Image.fromarray(dark)

    def _view(self,img,depth,distance,wind=0):
        # A small true subpixel zoom and depth-weighted lateral motion from
        # the absolute travelled distance; all imagery was painted natively.
        distance=12*(1-math.exp(-max(0,distance)/12))
        zoom=1+min(.16,distance*.017*depth)
        shift=math.sin(distance*.55)*self.width*.020*depth+distance*self.width*.0028*depth+wind
        vshift=distance*self.height*.0018*depth
        sx=self.w/2 - self.width/(2*zoom) + shift
        sy=self.h/2 - self.height/(2*zoom) + vshift
        box=(sx,sy,sx+self.width/zoom,sy+self.height/zoom)
        if zoom==1 and sx.is_integer() and sy.is_integer():
            return img.crop(tuple(round(v) for v in box))
        return img.resize((self.width,self.height),Image.Resampling.BILINEAR,box=box)

    def frame(self,distance,motion_scale,seconds):
        bg=self._view(self.background,.12,distance).convert('RGBA')
        for layer,depth,windy in self.layers:
            wind=math.sin(seconds*.73+depth*3.2)*self.width*(.0045 if depth>1 else .0015)*motion_scale if windy else 0
            bg.alpha_composite(self._view(layer,depth,distance,wind))
        bg.alpha_composite(self._view(self.light,.08,distance))
        bg.alpha_composite(self._view(self.vignette,0,0))
        return bg.convert('RGB').tobytes()


@lru_cache(maxsize=2)
def scenic_matte(width: int, height: int, seed: int, forest: bool) -> CinematicScene:
    """Bounded immutable two-scene process cache; restart regenerates exact art."""
    return CinematicScene(width, height, seed, forest)
