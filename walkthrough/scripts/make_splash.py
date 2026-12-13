#!/usr/bin/env python3
# Timeline (30 fps): black/drone 0-.7; presenter .7-4.2; fade/riser
# 4.2-5.4 (last .1667 seconds silent); flash/storm 5.4-8.1; logo rises
# 8.1-8.9; prefix 8.6; letters from 9.5, taking 1-2.6s; final boom,
# shimmer/rule, 1.3s hold, .5s fade. All transients use shared frame events.
"""Render a deterministic, branded film ident using Pillow, numpy and ffmpeg."""
import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
import wave

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont, ImageChops

FPS = 30
SR = 48000
RESAMPLE = Image.Resampling.LANCZOS


def ease(x):
    x = max(0., min(1., x))
    return x * x * (3 - 2 * x)


def font_path(requested, serif=False):
    candidates = ([requested] if requested else []) + (
        ['/System/Library/Fonts/Supplemental/Georgia Bold.ttf',
         '/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf',
         '/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf',
         '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'] if serif else
        ['/System/Library/Fonts/Supplemental/Arial Bold.ttf',
         '/System/Library/Fonts/Helvetica.ttc',
         '/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf',
         '/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf',
         '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'])
    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate
    try:
        match = subprocess.check_output(['fc-match', '-f', '%{file}',
                                         'serif:weight=bold' if serif else 'sans:weight=bold'], text=True)
        if Path(match).is_file():
            return match
    except (OSError, subprocess.CalledProcessError):
        pass
    raise ValueError('No suitable fonts installed; supply --font-serif and --font-sans.')


def text_layout(text, path, size, spacing, limit, color):
    """Fit the complete tracked line, with room for the 1.6x letter overshoot."""
    while True:
        font = ImageFont.truetype(path, max(1, int(size)))
        widths = [font.getlength(c) for c in text]
        width = sum(widths) + spacing * max(0, len(text) - 1)
        if width <= limit or size <= 2:
            break
        ratio = min(.97, limit / width)
        size *= ratio
        spacing *= ratio
    bbox = font.getbbox(text or 'A')
    height = bbox[3] - bbox[1]
    # Keep individual glyphs separate for the letter slam.
    glyphs = []
    x = 0
    for c, advance in zip(text, widths):
        glyph = Image.new('RGBA', (max(1, int(math.ceil(advance)) + 4), height + 6))
        ImageDraw.Draw(glyph).text((2, 3 - bbox[1]), c, font=font, fill=color)
        glyphs.append((x, advance, glyph))
        x += advance + spacing
    line = Image.new('RGBA', (max(1, int(math.ceil(width)) + 6), height + 6))
    for x, _, glyph in glyphs:
        line.alpha_composite(glyph, (round(x), 0))
    return line, glyphs, width


def place(canvas, layer, center, opacity=1., scale=1.):
    if opacity <= 0:
        return
    if abs(scale - 1) > .001:
        layer = layer.resize((max(1, round(layer.width * scale)),
                              max(1, round(layer.height * scale))), RESAMPLE)
    if opacity < .999:
        layer = layer.copy()
        layer.putalpha(layer.getchannel('A').point(lambda v: round(v * opacity)))
    canvas.paste(layer, (round(center[0] - layer.width / 2),
                         round(center[1] - layer.height / 2)), layer)


def sweep(layer, progress):
    """A narrow diagonal white specular band clipped to the actual glyph alpha."""
    w, h = layer.size
    x = np.arange(w)[None, :]
    y = np.arange(h)[:, None]
    band = np.exp(-((x + .35*y - progress * (w + h) + h*.5) / max(8, w*.035))**2)
    mask = Image.fromarray(np.uint8(band * 220))
    mask = ImageChops.multiply(mask, layer.getchannel('A'))
    result = layer.copy()
    result.alpha_composite(Image.merge('RGBA', (Image.new('L', (w,h),255),)*3 + (mask,)))
    return result


def metallic(layer, accent, warm=False):
    """Paint a vertical metal ramp through the original antialiased alpha."""
    h, w = layer.height, layer.width
    stops = ([0., .38, .52, 1.], [(255,250,226), (232,205,147),
                                 (255,255,245), (175,141,84)]) if warm else (
        [0., .40, .48, .60, 1.], [(255,255,255), (203,229,244),
                                  (255,255,255), (234,246,255), accent])
    y = np.linspace(0, 1, h)
    ramp = np.stack([np.interp(y, stops[0], np.array(stops[1])[:, c])
                     for c in range(3)], axis=1)
    result = Image.fromarray(np.uint8(np.broadcast_to(ramp[:,None,:], (h,w,3)).copy())).convert('RGBA')
    result.putalpha(layer.getchannel('A'))
    return result


def soft_glow(layer, accent, radius):
    pad = max(2, round(radius * 3))
    mask = Image.new('L', (layer.width+2*pad, layer.height+2*pad))
    mask.paste(layer.getchannel('A'), (pad,pad))
    mask = mask.filter(ImageFilter.GaussianBlur(radius)).point(lambda v: min(155, v*2))
    result = Image.new('RGBA', mask.size, (*accent,0))
    result.putalpha(mask)
    return result


def timeline(last):
    span = max(30, min(78, round(len(last) * .24 * FPS)))
    letters = [285 + round(i * span / max(1, len(last))) for i in range(len(last))]
    final = 285 + span
    events = [('strike', f, i) for i, f in enumerate([162, 179, 196, 215, 233])]
    events += [('letter', f, i) for i, f in enumerate(letters)]
    events += [('final', final, 0)]
    return events, final, final + 75


def filtered_noise(rng, n, cutoff):
    # Frequency-domain low pass avoids a Python loop over every audio sample.
    noise = rng.standard_normal(n)
    freq = np.fft.rfftfreq(n, 1/SR)
    return np.fft.irfft(np.fft.rfft(noise) / (1 + (freq / cutoff)**4), n)


def audio_track(events, total, seed, output):
    rng = np.random.default_rng(seed + 100)
    n = total * (SR // FPS)
    t = np.arange(n) / SR
    bed = filtered_noise(rng, n, 190)
    drone = (.11*np.sin(2*np.pi*43*t) + .045*np.sin(2*np.pi*65.1*t)
             + .04*np.sin(2*np.pi*87.2*t) + .18*bed)
    drone *= np.minimum(t / 1.5, 1) * np.exp(-t/19)
    audio = np.column_stack([drone, drone*.96 + .035*np.roll(bed, 421)])

    def add(frame, signal, gain=1.):
        start = frame * (SR // FPS)
        length = min(len(signal), n-start)
        if length > 0:
            signal = signal[:length] * gain
            audio[start:start+length, 0] += signal
            # Direct attack in both channels; delayed low-level reflection adds width.
            reflection = np.concatenate([np.zeros(337), signal])[:length]
            audio[start:start+length, 1] += .91*signal + .13*reflection

    def boom(seconds, gain):
        q = np.arange(round(seconds*SR))/SR
        phase = 2*np.pi*(35*q + 55*.13*(1-np.exp(-q/.13)))
        return gain*np.sin(phase)*np.exp(-q/.52)*np.minimum(q/.003, 1)

    riser_n = round(1.1*SR)
    q = np.arange(riser_n)/SR
    riser = filtered_noise(rng, riser_n, 4700)*(.1 + q)**2
    riser *= np.minimum(q/.15, 1) * np.minimum((1.1-q)/.04, 1)
    add(124, riser, .6)
    for kind, frame, index in events:
        if kind == 'strike':
            q = np.arange(round(3*SR))/SR
            thunder = filtered_noise(rng, len(q), 240)*np.exp(-q/1.05)
            crack = rng.standard_normal(len(q))*np.exp(-q/.024)
            crack *= .6 + .4*np.sin(2*np.pi*1300*q)**2
            add(frame, thunder*1.7 + crack*.38, 1 if index == 0 else .56)
            if index == 0:
                add(frame, boom(2.5, 1.5))
        elif kind == 'letter':
            q = np.arange(round(.3*SR))/SR
            kick = np.sin(2*np.pi*((75+index*4)*q + 5*(1-np.exp(-q/.02))))
            click = rng.standard_normal(len(q))*np.exp(-q/.008)
            add(frame, .45*kick*np.exp(-q/.058) + .14*click)
        else:
            add(frame, boom(2.2, 1.3))
            q = np.arange(round(1.8*SR))/SR
            shimmer = filtered_noise(rng, len(q), 6500)
            shimmer -= filtered_noise(rng, len(q), 500)
            add(frame, .12*shimmer*np.sin(np.pi*np.minimum(q/1.8,1))**2)
    # A literal five-frame silence immediately before the flash/hit.
    audio[157*(SR//FPS):162*(SR//FPS)] = 0
    fade = np.minimum((total/FPS-t)/.5, 1).clip(0,1)
    audio *= fade[:,None]
    audio = np.tanh(audio * .5)
    audio *= 10**(-1.5/20) / max(1e-8, np.abs(audio).max())
    # Two-pass EBU loudness normalisation; temporary PCM stays in the output folder.
    with tempfile.TemporaryDirectory(prefix='.splash-audio-', dir=output.parent) as tmp:
        raw = Path(tmp)/'source.wav'
        with wave.open(str(raw), 'wb') as wav:
            wav.setnchannels(2); wav.setsampwidth(2); wav.setframerate(SR)
            wav.writeframes((audio*32767).astype('<i2').tobytes())
        first = subprocess.run(['ffmpeg','-hide_banner','-nostdin','-i',str(raw),'-af',
                                'loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json',
                                '-f','null','-'], capture_output=True, text=True, check=True)
        stats = json.loads(first.stderr[first.stderr.rfind('{'):first.stderr.rfind('}')+1])
        af = ('loudnorm=I=-16:TP=-1.5:LRA=11:linear=true:'
              f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
              f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
              f"offset={stats['target_offset']}")
        subprocess.run(['ffmpeg','-v','error','-nostdin','-y','-i',str(raw),'-af',af,
                        '-ar',str(SR),'-c:a','pcm_s24le',str(output)], check=True)
    check = subprocess.run(['ffmpeg','-hide_banner','-nostdin','-i',str(output),'-af',
                            'loudnorm=I=-16:TP=-1.5:print_format=summary','-f','null','-'],
                           capture_output=True, text=True, check=True)
    print(check.stderr[check.stderr.rfind('[Parsed_loudnorm'):], flush=True)


class Renderer:
    def __init__(self, brand, project, args):
        self.w, self.h = (960,540) if args.preview else (1920,1080)
        self.s = self.w/1920
        self.rng = np.random.default_rng(args.seed)
        colors = brand.get('colors', {})
        self.accent = ImageColor.getrgb(colors.get('accent','#45B8FF'))[:3]
        self.bg = ImageColor.getrgb(colors.get('background','#050914'))[:3]
        self.ink = ImageColor.getrgb(colors.get('text','#F4F7FF'))[:3]
        name = ' '.join(str(brand.get('name','Untitled')).split()) or 'Untitled'
        words = name.upper().split()
        self.last, prefix = words[-1], ' '.join(words[:-1])
        self.initial = words[0][0]
        self.events, self.final, self.total = timeline(self.last)
        serif, sans = font_path(args.font_serif,True), font_path(args.font_sans)
        presenter = str(brand.get('presented_by') or name).upper()
        # The company name has a deliberate screen presence, rather than a fixed font size.
        self.presenter = text_layout(presenter,serif,110*self.s,14*self.s,
                                     self.w*.62,(255,255,255,255))[0]
        if self.presenter.width < self.w*.62:
            factor = min(self.w*.62/self.presenter.width,1.45)
            self.presenter = self.presenter.resize((round(self.presenter.width*factor),
                                                    round(self.presenter.height*factor)),RESAMPLE)
        self.presenter = metallic(self.presenter,self.accent,warm=True)
        cap = self.presenter.height-6
        self.presents = text_layout('PRESENTS…',serif,cap*.38/.70,10*self.s,
                                    self.w*.45,(241,224,187,255))[0]
        self.prefix = text_layout(prefix,sans,83*self.s,9*self.s,
                                  self.w-310*self.s,(*self.ink,255))[0]
        self.title, glyphs, self.title_width = text_layout(
            self.last,sans,230*self.s,41*self.s,self.w-400*self.s,(*self.ink,255))
        # Six-letter words occupy 58% of the frame; long words shrink to safe margins.
        if len(self.last) == 6:
            factor = self.w*.58/self.title_width
            self.title = self.title.resize((round(self.title.width*factor),
                                             round(self.title.height*factor)),RESAMPLE)
            glyphs = [(x*factor, advance*factor, glyph.resize(
                (max(1,round(glyph.width*factor)),max(1,round(glyph.height*factor))),RESAMPLE))
                for x,advance,glyph in glyphs]
            self.title_width *= factor
        self.title = metallic(self.title,self.accent)
        self.glyphs = [(x,advance,metallic(glyph,self.accent)) for x,advance,glyph in glyphs]
        self.glyph_glows = [soft_glow(glyph,self.accent,10*self.s) for _,_,glyph in self.glyphs]
        self.logo = self.make_logo(brand,project,sans)
        self.bolts = {f:self.make_bolt(i) for kind,f,i in self.events if kind=='strike'}
        y,x = np.mgrid[-1:1:270j,-1:1:480j]
        self.radius = (x*x*.85+y*y*1.25)
        self.halo = np.exp(-self.radius*3)
        self.vignette = np.clip(1-self.radius*.43,.12,1)
        self.cloud = np.zeros((270,480),dtype=np.float32)
        for width,weight in [(5,.52),(11,.27),(23,.14),(47,.07)]:
            noise = Image.fromarray(np.uint8(self.rng.random((width,width))*255))
            self.cloud += np.asarray(noise.resize((480,270),Image.Resampling.BICUBIC))/255*weight
        self.cloud = np.clip((self.cloud-.23)*2.0,0,1)**1.7
        self.grains = [self.rng.normal(0,.85,(270,480,1)).astype(np.float32) for _ in range(16)]
        self.dust = self.rng.random((85,5))
        self.spark_angles = self.rng.uniform(0,math.tau,(len(self.last),16))

    def make_logo(self, brand, project, sans):
        logo_path = project / str(brand.get('logo',''))
        if brand.get('logo') and logo_path.is_file():
            with Image.open(logo_path) as source:
                logo = source.convert('RGBA')
            box = logo.getchannel('A').getbbox()
            if box:
                logo = logo.crop(box)
        else:
            logo = Image.new('RGBA',(600,600))
            d = ImageDraw.Draw(logo)
            d.ellipse((25,25,575,575),outline=(*self.accent,255),width=7)
            font = ImageFont.truetype(sans,360)
            d.text((300,285),self.initial,font=font,anchor='mm',fill=(*self.ink,255))
        # Explicit resize also enlarges small source PNGs; thumbnail never upscales.
        factor = min(self.w*.65/logo.width,self.h*.46/logo.height)
        logo = logo.resize((round(logo.width*factor),round(logo.height*factor)),RESAMPLE)
        pad = round(50*self.s)
        plate = Image.new('RGBA',(logo.width+2*pad,logo.height+2*pad))
        mask = Image.new('L',plate.size)
        mask.paste(logo.getchannel('A'),(pad,pad))
        dilated = mask.filter(ImageFilter.MaxFilter(max(3,round(9*self.s)//2*2+1)))
        glow = dilated.filter(ImageFilter.GaussianBlur(15*self.s))
        plate.paste((*self.accent,255),(0,0,plate.width,plate.height),glow)
        rim = dilated.filter(ImageFilter.GaussianBlur(1.2*self.s))
        plate.paste((215,244,255,255),(0,0,plate.width,plate.height),rim)
        plate.alpha_composite(logo,(pad,pad))
        return plate

    def make_bolt(self, index):
        w,h,s = self.w,self.h,self.s
        rng = self.rng
        core = Image.new('L',(w,h)); d=ImageDraw.Draw(core)
        starts = [(w*.12,-h*.05),(w*.78,-h*.05),(-w*.05,h*.38),
                  (w*1.05,h*.68),(-w*.05,h*.86),(w*1.05,h*.12)]
        for branch in range(3):
            start = np.array(starts[[index%2,2+2*(index%2),3+2*(index%2)][branch]])
            end = np.array([w*(.5+rng.uniform(-.07,.07)),h*(.49+rng.uniform(-.08,.08))])
            delta=end-start
            normal=np.array([-delta[1],delta[0]])/np.linalg.norm(delta)
            points=[tuple(start)]
            for k in range(1,37):
                u=k/37
                offset=rng.normal(0,w*.017)*math.sin(math.pi*u)
                points.append(tuple(start+delta*u+normal*offset))
            points.append(tuple(end))
            for k in range(len(points)-1):
                thickness=max(1,round((9-4*k/(len(points)-1))*s))
                d.line([points[k],points[k+1]],fill=255,width=thickness)
            for k in [5,9,13,18,23,28]:
                p=np.array(points[k]); fork=[tuple(p)]
                direction=delta*.19+normal*rng.choice([-1,1])*w*rng.uniform(.06,.15)
                for j in range(1,13):
                    fork.append(tuple(p+direction*j/12+normal*rng.normal(0,w*.006)))
                d.line(fork,fill=240,width=max(1,round(2.5*s)))
        wide=core.filter(ImageFilter.GaussianBlur(36*s)).point(lambda v:min(255,v*5))
        glow=core.filter(ImageFilter.GaussianBlur(12*s)).point(lambda v:min(255,v*3))
        near=core.filter(ImageFilter.GaussianBlur(3*s))
        layer=Image.new('RGB',(w,h))
        layer.paste(self.accent,(0,0,w,h),wide)
        colored=Image.new('RGB',(w,h)); colored.paste(self.accent,(0,0,w,h),glow)
        layer=ImageChops.add(layer,colored)
        return ImageChops.add(ImageChops.add(layer,Image.merge('RGB',(near,)*3)),
                              Image.merge('RGB',(core,)*3))

    def impact(self, im, center, age, index):
        if not 0 <= age < 9:
            return
        s=self.s
        sparks=Image.new('RGB',im.size); d=ImageDraw.Draw(sparks)
        fade=(1-age/9)**1.5
        radius=(14+age*12)*s
        cx,cy=center
        color=tuple(round(v*fade) for v in self.accent)
        d.ellipse((cx-radius,cy-radius*.55,cx+radius,cy+radius*.55),
                  outline=color,width=max(1,round(3*s)))
        for j,angle in enumerate(self.spark_angles[index]):
            distance=radius*(.65+.5*(j%3)/3)
            length=(9+17*(j%4)/4)*s*fade
            dx,dy=math.cos(angle),math.sin(angle)
            d.line((cx+dx*distance,cy+dy*distance,
                    cx+dx*(distance+length),cy+dy*(distance+length)),
                   fill=tuple(round(v*fade) for v in (235,248,255)),width=max(1,round(2*s)))
        bloom=sparks.filter(ImageFilter.GaussianBlur(5*s))
        im.paste(ImageChops.add(im,ImageChops.add(sparks,bloom)))

    def frame(self, f):
        t=f/FPS; w,h,s=self.w,self.h,self.s
        if f < 21:
            return Image.new('RGB',(w,h))
        if f == 162:
            return Image.new('RGB',(w,h),'white')
        storm=f>=162
        grain=self.grains[f%len(self.grains)]
        light=0.; shake=np.zeros(2)
        for kind,frame,index in self.events:
            dt=f-frame
            if kind=='strike' and 0<=dt<9:
                light=max(light,[1,.50,.85,.32,.16,.08,.04,.02,0][dt])
                shake=np.array([math.sin(f*13),math.cos(f*17)])*8*s*(1-dt/9)
            if kind=='letter' and 0<=dt<4:
                shake=np.array([math.sin(f*11),math.cos(f*14)])*2*s
        if storm:
            pulse=.8+.24*math.sin(t*3.7)+.12*math.sin(t*9)
            cloud=self.cloud
            # Strike illumination exposes cloud depth instead of a flat grey overlay.
            decay=math.exp(-(f-162)/3.0) if f<180 else 0
            field=self.halo*(.28*pulse)+cloud*(.85*light+1.8*decay)
            plate=np.array(self.bg)[None,None,:]*.7+field[:,:,None]*np.array(self.accent)[None,None,:]
            plate+=cloud[:,:,None]*(75*light+125*decay)
            plate=plate*self.vignette[:,:,None]+grain
        else:
            plate=np.repeat(np.maximum(0,grain*.45+self.halo[:,:,None]*.5),3,axis=2)
        im=Image.fromarray(np.uint8(plate.clip(0,255))).resize((w,h),Image.Resampling.BILINEAR)
        if not storm:
            alpha=ease((t-.7)/.75)*(1-ease((t-4.2)/.95))
            scale=1+.06*max(0,min(1,(t-.7)/4.4))
            presenter=self.presenter
            if 1.5<t<3.5:
                presenter=sweep(presenter,(t-1.5)/2)
            place(im,presenter,(w/2,h*.455),alpha,scale)
            place(im,self.presents,(w/2,h*.59),alpha,scale)
            rule=Image.new('RGBA',(w,max(1,round(3*s))))
            rd=ImageDraw.Draw(rule)
            gap=self.presents.width*.62
            for direction in [-1,1]:
                start=w/2+direction*gap
                rd.line((start,0,start+direction*140*s,0),fill=(198,169,109,150),width=max(1,round(s)))
            place(im,rule,(w/2,h*.59),alpha,scale)
            return im
        for kind,frame,index in self.events:
            dt=f-frame
            if kind=='strike' and 0<=dt<7:
                strength=[1,.45,.8,.2,.10,.04,.01][dt]
                bolt=self.bolts[frame]
                im=ImageChops.add(im,bolt if strength==1 else bolt.point(lambda v:round(v*strength)))
        # Dust drifts independently of the camera and gently scintillates through the hold.
        dust=Image.new('RGB',(w,h)); dd=ImageDraw.Draw(dust)
        for px,py,speed,phase,size in self.dust:
            x=(px*w+t*(5+speed*12)*s)%w
            y=(py*h-t*(2+speed*5)*s)%h
            strength=(.35+.65*(.5+.5*math.sin(t*(.5+speed)+phase*math.tau)))
            strength*=.45+light*.55
            color=tuple(round(v*strength*.6) for v in self.accent)
            radius=(.6+size*1.3)*s
            dd.ellipse((x-radius,y-radius,x+radius,y+radius),fill=color)
        im=ImageChops.add(im,dust)
        rise=ease((t-8.1)/.8)
        place(im,self.logo,(w/2+shake[0],h*(.49-.205*rise)+shake[1]),1,1-(1-.26/.46)*rise)
        if f>=258:
            a=ease((t-8.6)/.65)
            place(im,self.prefix,(w/2+shake[0],h*.565+shake[1]),a,1+.035*(1-a))
        letter_events=[e for e in self.events if e[0]=='letter']
        for (_,frame,index),(x,advance,glyph) in zip(letter_events,self.glyphs):
            dt=f-frame
            if dt<0:
                continue
            scale=1+.6*(1-ease(dt/4))
            center=(w/2-self.title_width/2+x+advance/2+shake[0],h*.74+shake[1])
            self.impact(im,center,dt,index)
            place(im,self.glyph_glows[index],center,.7,scale)
            gl=glyph
            if dt<2:
                gl=Image.new('RGBA',glyph.size,'white'); gl.putalpha(glyph.getchannel('A'))
            place(im,gl,center,1,scale)
        if f>=self.final:
            elapsed=(f-self.final)/FPS
            if elapsed<.7:
                place(im,sweep(self.title,elapsed/.7),(w/2,h*.74))
            length=(w-400*s)*ease(elapsed/.65)
            d=ImageDraw.Draw(im)
            d.line((w/2-length/2,h*.875,w/2+length/2,h*.875),fill=self.accent,width=max(1,round(4*s)))
            hot=Image.new('RGB',(max(1,round(length)),max(1,round(34*s))))
            hx=np.linspace(-1,1,hot.width); hy=np.linspace(-1,1,hot.height)
            intensity=np.exp(-hx[None,:]**2*28-hy[:,None]**2*14)
            hot=Image.fromarray(np.uint8(intensity[:,:,None]*np.array((190,225,255))[None,None,:]))
            hotspot=Image.new('RGB',(w,h))
            hotspot.paste(hot,(round(w/2-hot.width/2),round(h*.875-hot.height/2)))
            im=ImageChops.add(im,hotspot)
        if f>=self.total-15:
            im=Image.blend(im,Image.new('RGB',(w,h)),ease((f-(self.total-15))/14))
        return im


def main():
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument('--project',required=True,type=Path,help='Directory containing brand.json and optional logo')
    parser.add_argument('--seed',type=int,default=7,help='Deterministic picture and sound seed')
    parser.add_argument('--font-serif',help='Presenter TrueType/OpenType font; missing files fall back to installed fonts')
    parser.add_argument('--font-sans',help='Heavy title TrueType/OpenType font; missing files fall back to installed fonts')
    parser.add_argument('--preview',action='store_true',help='Render at 960x540 instead of 1920x1080')
    args=parser.parse_args()
    if not shutil.which('ffmpeg'):
        parser.error('ffmpeg must be installed on PATH')
    project=args.project.resolve()
    try:
        brand=json.loads((project/'brand.json').read_text())
        renderer=Renderer(brand,project,args)
    except (OSError,ValueError,KeyError) as exc:
        parser.error(str(exc))
    output=project/'splash'; output.mkdir(parents=True,exist_ok=True)
    wav,video,contact=[output/name for name in ['splash.wav','splash.mp4','contact.jpg']]
    audio_track(renderer.events,renderer.total,args.seed,wav)
    print('Timeline: presenter 0.700; fade 4.200; ' + '; '.join(
        f'{kind}{index if kind != "final" else ""} {f/FPS:.3f}' for kind,f,index in renderer.events),flush=True)
    command=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','rgb24',
             '-s',f'{renderer.w}x{renderer.h}','-r',str(FPS),'-i','pipe:0','-i',str(wav),
             '-map','0:v:0','-map','1:a:0','-c:v','libx264','-threads','2','-preset','fast','-crf','18',
             '-pix_fmt','yuv420p','-c:a','aac','-ar',str(SR),'-ac','2','-b:a','192k',
             '-movflags','+faststart','-t',f'{renderer.total/FPS:.6f}',str(video)]
    thumbs=[]
    with subprocess.Popen(command,stdin=subprocess.PIPE) as encoder:
        try:
            for f in range(renderer.total):
                frame=renderer.frame(f)
                encoder.stdin.write(frame.tobytes())
                if f%15==0:
                    thumb=frame.resize((384,216),RESAMPLE)
                    tile=Image.new('RGB',(384,240),(9,12,18)); tile.paste(thumb)
                    ImageDraw.Draw(tile).text((8,220),f'{f/FPS:.2f}s',fill='white')
                    thumbs.append(tile)
                if f%90==0:
                    print(f'Rendered {f}/{renderer.total} frames',flush=True)
        finally:
            encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError('ffmpeg encoding failed')
    cols=4; sheet=Image.new('RGB',(384*cols,240*math.ceil(len(thumbs)/cols)),(9,12,18))
    for i,thumb in enumerate(thumbs):
        sheet.paste(thumb,((i%cols)*384,(i//cols)*240))
    sheet.save(contact,quality=92)
    print(f'Duration: {renderer.total/FPS:.3f} seconds\n{video}\n{wav}\n{contact}')


if __name__=='__main__':
    main()
