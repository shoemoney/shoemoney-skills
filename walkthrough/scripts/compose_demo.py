#!/usr/bin/env python3
"""Compose a narrated product demo from real app captures and presenter clips.

Inputs (all paths relative to --project):
  storyboard.json      scenes: id, order, kind (app|presenter), chapter, title, narration, audio, optional caption_segments
  capturemapping.json  per scene: clips [{path,type,at|at_fraction,source_start,crop}], callouts, disclosure
  brand.json           product name, url, colors, tagline, highlight words (see assets/brand.example.json)

Every visual must be a real file. Presenter scenes require one continuous video at least as long as the narration.
Scene renders are cached by a fingerprint of their inputs, so --resume re-renders only what changed.
"""
from __future__ import annotations
import argparse, hashlib, json, math, re, shutil, subprocess, sys, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT, FPS = 1920, 1080, 30
FRAME = (240, 90, 1440, 810)          # the app opening inside the matte
IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp', '.tif', '.tiff'}
BRAND = {}
PROJECT = Path('.')
GRAPHICS = Path('.')


def command(args, *, capture=False, logfile=None):
    argv = list(map(str, args))
    if capture:
        return subprocess.run(argv, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True).stdout
    if logfile:
        with open(logfile, 'w') as log:
            subprocess.run(argv, check=True, stdout=log, stderr=subprocess.STDOUT)
    else:
        subprocess.run(argv, check=True)


def ffmpeg(args, logfile):
    command(['ffmpeg', '-hide_banner', '-loglevel', 'warning', '-y', *args], logfile=logfile)


def probe(path):
    return json.loads(command(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', path], capture=True))


def measured_duration(path):
    info = probe(path)
    stream = next((s for s in info['streams'] if s.get('codec_type') == 'audio'), None)
    if not stream:
        raise ValueError(f'No audio stream: {path}')
    value = float(stream.get('duration') or info['format'].get('duration') or 0)
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f'Invalid audio duration: {path}')
    return value


def locate(path, base):
    candidate = Path(path).expanduser()
    return (candidate if candidate.is_absolute() else base / candidate).resolve()


FONTS = {  # first existing file wins: macOS, then Linux (Inter / Liberation / DejaVu)
    'sans': ['/System/Library/Fonts/Supplemental/Arial.ttf', '/usr/share/fonts/opentype/inter/Inter-Regular.otf', '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'],
    'bold': ['/System/Library/Fonts/Supplemental/Arial Bold.ttf', '/usr/share/fonts/opentype/inter/Inter-Bold.otf', '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'],
    'serif': ['/System/Library/Fonts/Supplemental/Georgia.ttf', '/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf'],
    'italic': ['/System/Library/Fonts/Supplemental/Georgia Italic.ttf', '/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf'],
}
_font_cache = {}


def font(size, role='sans'):
    key = (size, role)
    if key not in _font_cache:
        file = next((f for f in FONTS[role] if Path(f).exists()), None)
        if not file:
            raise FileNotFoundError(f'No {role} font found; looked in: {", ".join(FONTS[role])}')
        _font_cache[key] = ImageFont.truetype(file, size)
    return _font_cache[key]


def fit_font(text, size, width, role='sans'):
    while size > 15 and ImageDraw.Draw(Image.new('RGB', (1, 1))).textlength(text, font=font(size, role)) > width:
        size -= 1
    return font(size, role)


def color(key, default):
    return BRAND.get('colors', {}).get(key, default)


def base_frame(scene, total):
    gold, white, muted, black = color('accent', '#dfbd62'), color('text', '#f7f1df'), color('muted', '#a99a72'), color('background', '#080907')
    dim, rule = color('accent_dim', '#473a1e'), color('rule', '#3b321c')
    image = Image.new('RGBA', (WIDTH, HEIGHT), black)
    draw = ImageDraw.Draw(image)
    x, y, w, h = FRAME
    for inset in (0, 36, 74):
        draw.arc((1730-inset, 310-inset, 2040+inset, 680+inset), 105, 255, fill=(115, 93, 43, 40), width=1)
    draw.line((68, 76, 1852, 76), fill=rule, width=1)
    draw.line((68, 76, 248, 76), fill=gold, width=2)
    mark, rest = BRAND.get('wordmark', [BRAND['name'], ''])[:2]
    draw.text((68, 21), mark, fill=gold, font=font(32, 'bold'))
    edge = 68 + draw.textlength(mark, font=font(32, 'bold'))
    if rest:
        draw.text((edge, 21), ' ' + rest.strip(), fill=white, font=font(32))
        edge += draw.textlength(' ' + rest.strip(), font=font(32))
    title_x = max(344, int(edge) + 44)     # the scene title starts after the wordmark, whatever its length
    draw.text((title_x, 23), scene['title'], fill=white, font=fit_font(scene['title'], 30, 1740-title_x, 'serif'))
    number = scene['display_number']
    draw.text((1781, 28), f'{number:02d} / {total:02d}', fill=gold, font=font(20))
    draw.text((73, 401), f'{number:02d}', fill=dim, font=font(92, 'serif'))
    draw.line((77, 522, 162, 522), fill=color('accent_dim2', '#584824'), width=2)
    for i, text in enumerate(scene['chapter'].split()):
        draw.text((76, 547+i*23), text, fill=muted, font=font(15, 'bold'))
    for yy in range(154, 846, 34):
        draw.line((1735, yy, 1743 if yy % 68 else 1751, yy), fill=color('accent_dim3', '#4b3d20'), width=1)
    draw.text((1772, 820), mark, fill=color('accent_faint', '#6e592b'), font=fit_font(mark, 38, 132, 'serif'))
    draw.rectangle((x, y, x+w-1, y+h-1), fill=(0, 0, 0, 0))
    draw.rectangle((x-2, y-2, x+w+1, y+h+1), outline=color('frame_outline', '#675225'), width=1)
    for left, top, sx, sy in ((x-5, y-5, 1, 1), (x+w+4, y-5, -1, 1), (x-5, y+h+4, 1, -1), (x+w+4, y+h+4, -1, -1)):
        draw.line((left, top, left+sx*28, top), fill=gold, width=2)
        draw.line((left, top, left, top+sy*28), fill=gold, width=2)
    return image


def footer_base(scene):
    image = Image.new('RGB', (WIDTH, 180), color('background', '#080907'))
    draw = ImageDraw.Draw(image)
    draw.line((240, 17, 1680, 17), fill=color('rule', '#3e341d'), width=1)
    draw.line((240, 17, 344, 17), fill=color('accent', '#dfbd62'), width=2)
    default = BRAND.get('presenter_disclosure', 'AI PRESENTER') if scene['kind'] == 'presenter' else BRAND.get('app_disclosure', 'DEMONSTRATION · SAMPLE DATA')
    draw.text((240, 145), scene.get('disclosure') or default, fill=color('muted', '#a99a72'), font=font(14, 'bold'))
    url = BRAND.get('url', '')
    draw.text((1680 - draw.textlength(url, font=font(18)), 143), url, fill=color('accent', '#dfbd62'), font=font(18))
    return image


def wrap_caption(text, limit=62):
    words = text.split()
    if len(text) > limit and len(words) > 1:
        choices = [(' '.join(words[:i]), ' '.join(words[i:])) for i in range(1, len(words))]
        fitting = [pair for pair in choices if max(map(len, pair)) <= limit]
        if fitting:
            return list(min(fitting, key=lambda pair: abs(len(pair[0])-len(pair[1]))))
    lines, current = [], ''
    for word in words:
        if current and len(current)+len(word)+1 > limit:
            lines.append(current); current = word
        else:
            current = (current+' '+word).strip()
    if current:
        lines.append(current)
    return lines


def highlight_pattern():
    words = BRAND.get('highlight_words') or [BRAND['name']]
    return re.compile('(' + '|'.join(re.escape(w) for w in words) + ')', re.I)


def caption_layer(text):
    image = Image.new('RGBA', (WIDTH, 180), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    lines = wrap_caption(text)
    if len(lines) > 2:
        raise ValueError(f'Caption is too long for two lines: {text}')
    face = font(38, 'bold')
    white, gold = color('text', '#f7f1df'), color('accent', '#dfbd62')
    pattern = highlight_pattern()
    start_y = 64 if len(lines) == 1 else 42
    for index, line in enumerate(lines):
        x = (WIDTH-draw.textlength(line, font=face))/2
        position = 0
        for match in pattern.finditer(line):
            prefix = line[position:match.start()]
            draw.text((x, start_y+index*45), prefix, font=face, fill=white)
            x += draw.textlength(prefix, font=face)
            draw.text((x, start_y+index*45), match.group(), font=face, fill=gold)
            x += draw.textlength(match.group(), font=face)
            position = match.end()
        draw.text((x, start_y+index*45), line[position:], font=face, fill=white)
    return image


def split_phrases(text, maximum=68):
    if any(len(word) > maximum for word in text.split()):
        raise ValueError('A narration token exceeds the caption character limit')
    chunks = []
    for sentence in re.split(r'(?<=[.!?;])\s+', text.strip()):
        pieces = textwrap.wrap(sentence, width=maximum, break_long_words=False, break_on_hyphens=False)
        if len(pieces) > 1 and (len(pieces[-1]) < 20 or len(pieces[-1].split()) <= 2):
            words = (' '.join(pieces[-2:])).split()
            choices = [(' '.join(words[:i]), ' '.join(words[i:])) for i in range(1, len(words))]
            choices = [pair for pair in choices if max(map(len, pair)) <= maximum]
            if choices:
                pieces[-2:] = min(choices, key=lambda pair: abs(len(pair[0])-len(pair[1])))
        chunks.extend(pieces)
    return [c.strip() for c in chunks if c.strip()]


def scene_captions(scene):
    supplied = scene.get('caption_segments')
    if supplied:
        previous, cues = 0, []
        for cue in supplied:
            start, end, text = float(cue['start']), float(cue['end']), str(cue['text']).strip()
            if not text or start < previous or end <= start or end > scene['audio_duration']+.05 or len(text) > 70:
                raise ValueError(f"Invalid timed caption for scene {scene['id']}: {cue}")
            cues.append({'start': start, 'end': end, 'text': text}); previous = end
        return cues, 'supplied_phrase_timings'
    phrases = split_phrases(scene['narration'])
    weights = [len(p.split()) + (0.6 if re.search(r'[.!?;]$', p) else 0) for p in phrases]
    usable = max(.1, scene['audio_duration']-.08)
    position, result, total = .04, [], sum(weights)
    for phrase, weight in zip(phrases, weights):
        end = position + usable*weight/total
        result.append({'start': position, 'end': min(end, scene['audio_duration']), 'text': phrase})
        position = end
    return result, 'phrase_estimates_within_measured_scene_audio'


def srt_time(seconds):
    ms = int(round(seconds*1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'


def concat_file(path, files):
    if any('\n' in str(f) or '\r' in str(f) for f in files):
        raise ValueError('Media paths cannot contain line breaks')
    path.write_text('ffconcat version 1.0\n' + ''.join("file '"+str(f).replace("'", "'\\''")+"'\n" for f in files))
    return path


def render_caption_band(scene, folder):
    output = folder / 'captions.mp4'
    base = footer_base(scene)
    layers = [caption_layer(cue['text']) for cue in scene['captions']]
    cache, logfile = {}, folder / 'captions.log'
    args = ['ffmpeg', '-hide_banner', '-loglevel', 'warning', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{WIDTH}x180', '-r', str(FPS), '-i', 'pipe:0', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-threads', '4', str(output)]
    with logfile.open('wb') as log:
        process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT)
        try:
            for frame in range(scene['frames']):
                t = frame/FPS
                current = next((i for i, cue in enumerate(scene['captions']) if cue['start'] <= t < cue['end']), None)
                alpha = 0
                if current is not None:
                    cue = scene['captions'][current]
                    alpha = max(0, min(1, (t-cue['start'])/.10, (cue['end']-t)/.08))
                step = int(round(alpha*10)); key = (current, step)
                if key not in cache:
                    composed = base.copy()
                    if current is not None and step:
                        layer = layers[current]
                        composed.paste(layer, (0, round(3*(1-step/10))), layer.getchannel('A').point(lambda a: a*step//10))
                    cache[key] = composed.tobytes()
                process.stdin.write(cache[key])
            process.stdin.close()
            if process.wait() != 0:
                raise RuntimeError(f'Caption render failed; see {logfile}')
        except Exception:
            process.kill(); process.wait(); raise
    return output


def normalize_clip(clip, seconds, output, presenter=False, needed_speech=0):
    source = Path(clip['path'])
    kind = clip.get('type') or ('image' if source.suffix.lower() in IMAGE_EXTENSIONS else 'video')
    if presenter and kind != 'video':
        raise ValueError(f'Presenter requires a real talking-head video: {source}')
    inputs = ['-loop', '1', '-framerate', str(FPS), '-i', str(source)] if kind == 'image' else ['-ss', str(float(clip.get('source_start', 0))), '-i', str(source)]
    info = probe(source)
    video = next((s for s in info['streams'] if s.get('codec_type') == 'video'), None)
    if not video:
        raise ValueError(f'No video/image stream: {source}')
    if presenter:
        available = float(video.get('duration') or info['format'].get('duration') or 0)-float(clip.get('source_start', 0))
        if available+.06 < needed_speech:
            raise ValueError(f'Presenter clip is too short for narration ({available:.3f}s available, {needed_speech:.3f}s needed): {source}')
    filters = []
    crop = clip.get('crop')
    if crop:
        x, y, w, h = [int(crop[k]) for k in ('x', 'y', 'width', 'height')]
        if min(x, y) < 0 or min(w, h) <= 0 or x+w > video['width'] or y+h > video['height']:
            raise ValueError(f'Crop outside source bounds: {source}')
        filters.append(f'crop={w}:{h}:{x}:{y}')
    filters += [f'scale={FRAME[2]}:{FRAME[3]}:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos', f'pad={FRAME[2]}:{FRAME[3]}:(ow-iw)/2:(oh-ih)/2:color=black', 'setsar=1', f'fps={FPS}', f'tpad=stop_mode=clone:stop_duration={seconds:.6f}', f'trim=duration={seconds:.6f}', 'setpts=PTS-STARTPTS', 'format=yuv420p']
    ffmpeg([*inputs, '-vf', ','.join(filters), '-t', f'{seconds:.6f}', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', '-threads', '4', output], output.with_suffix('.log'))


def callout_asset(callout):
    gold, muted, black = color('accent', '#dfbd62'), color('muted', '#a99a72'), color('background', '#080907')
    image = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0)); draw = ImageDraw.Draw(image)
    rect = callout.get('target_rect')
    focus_y = round(FRAME[1]+FRAME[3]*(rect[1]+rect[3]/2)) if rect else 460
    label_y = max(130, min(720, focus_y-35))
    draw.rounded_rectangle((1700, label_y-16, 1893, label_y+106), radius=10, fill=black, outline=color('frame_outline', '#65522b'), width=1)
    draw.text((1714, label_y), BRAND.get('callout_kicker', 'FOCUS'), font=font(12, 'bold'), fill=muted)
    for index, line in enumerate(textwrap.wrap(callout['label'], width=16, break_long_words=False)):
        draw.text((1714, label_y+25+index*24), line, font=fit_font(line, 19, 166, 'bold'), fill=gold)
    draw.line((1689, focus_y, 1700, focus_y), fill=gold, width=2)
    draw.polygon(((1686, focus_y), (1692, focus_y-4), (1692, focus_y+4)), fill=gold)
    if rect:
        x, y, w, h = rect; x = round(FRAME[0]+x*FRAME[2]); y = round(FRAME[1]+y*FRAME[3]); w = round(w*FRAME[2]); h = round(h*FRAME[3])
        for left, top, sx, sy in ((x, y, 1, 1), (x+w, y, -1, 1), (x, y+h, 1, -1), (x+w, y+h, -1, -1)):
            draw.line((left, top, left+sx*min(16, w/3), top), fill=gold, width=2)
            draw.line((left, top, left, top+sy*min(16, h/3)), fill=gold, width=2)
    return image


def render_scene(scene, folder):
    folder.mkdir(parents=True, exist_ok=True)
    pieces = []
    for index, clip in enumerate(scene['clips']):
        end = scene['clips'][index+1]['at'] if index+1 < len(scene['clips']) else scene['duration']
        span = end-clip['at']
        part = folder/f'visual-{index:02d}.mp4'
        normalize_clip(clip, span, part, presenter=scene['kind'] == 'presenter', needed_speech=max(0, min(span, scene['audio_duration']-clip['at'])))
        pieces.append(part)
    visual_list = concat_file(folder/'visual.ffconcat', pieces)
    caption_video = render_caption_band(scene, folder)
    frame_path = GRAPHICS/f"frame-{scene['id']}.png"
    base_frame(scene, scene['total_scenes']).save(frame_path)
    silent = folder/'scene.mp4'
    inputs = ['-f', 'concat', '-safe', '0', '-i', visual_list, '-loop', '1', '-framerate', str(FPS), '-i', frame_path, '-i', caption_video]
    graph = [f'[0:v]pad={WIDTH}:{HEIGHT}:{FRAME[0]}:{FRAME[1]}:color=black[matte]', '[matte][1:v]overlay=0:0[framed]', '[framed][2:v]overlay=0:900:shortest=1[captioned]']
    previous = 'captioned'
    for index, callout in enumerate(scene.get('callouts', [])):
        asset = GRAPHICS/f"callout-{scene['id']}-{index:02d}.png"; callout_asset(callout).save(asset)
        inputs.extend(['-loop', '1', '-framerate', str(FPS), '-i', asset])
        fade = min(.20, (callout['end']-callout['start'])/3)
        graph.append(f"[{index+3}:v]format=rgba,fade=t=in:st={callout['start']:.3f}:d={fade:.3f}:alpha=1,fade=t=out:st={callout['end']-fade:.3f}:d={fade:.3f}:alpha=1[focus{index}]")
        graph.append(f'[{previous}][focus{index}]overlay=0:0[called{index}]'); previous = f'called{index}'
    graph.append(f'[{previous}]format=yuv420p[out]')
    ffmpeg([*inputs, '-filter_complex', ';'.join(graph), '-map', '[out]', '-an', '-t', f"{scene['duration']:.6f}", '-r', str(FPS), '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-threads', '4', '-movflags', '+faststart', silent], folder/'compose.log')
    wav = folder/'scene.wav'
    ffmpeg(['-i', scene['audio'], '-af', f"aresample=48000,apad,atrim=duration={scene['duration']:.6f},asetpts=PTS-STARTPTS", '-ac', '2', '-ar', '48000', '-c:a', 'pcm_s16le', wav], folder/'audio.log')
    return silent, wav


def end_card():
    gold, white, muted, black = color('accent', '#dfbd62'), color('text', '#f7f1df'), color('muted', '#a99a72'), color('background', '#080907')
    image = Image.new('RGB', (WIDTH, HEIGHT), black); draw = ImageDraw.Draw(image)
    for inset in (0, 60, 125):
        draw.ellipse((555-inset, 170-inset, 1365+inset, 980+inset), outline=color('rule', '#302817'), width=1)
    mark, rest = BRAND.get('wordmark', [BRAND['name'], ''])[:2]
    f1, f2 = font(114, 'bold'), font(102, 'serif')
    total = draw.textlength(mark, font=f1) + (draw.textlength(' '+rest, font=f2) if rest else 0)
    x = (WIDTH-total)/2
    draw.text((x, 380), mark, font=f1, fill=gold)
    if rest:
        draw.text((x+draw.textlength(mark, font=f1), 388), ' '+rest, font=f2, fill=white)
    draw.line((720, 538, 1200, 538), fill=gold, width=2)
    draw.text((WIDTH/2, 605), BRAND.get('url', ''), anchor='mm', font=font(46), fill=white)
    draw.text((WIDTH/2, 707), BRAND.get('tagline', '').upper(), anchor='mm', font=font(25, 'bold'), fill=muted)
    return image


def render_end_hold(seconds, folder):
    image = GRAPHICS/'end-card.png'; end_card().save(image)
    video, audio = folder/'end-hold.mp4', folder/'end-hold.wav'
    ffmpeg(['-loop', '1', '-framerate', str(FPS), '-i', image, '-t', str(seconds), '-an', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-threads', '4', video], folder/'end-hold.log')
    ffmpeg(['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo', '-t', str(seconds), '-c:a', 'pcm_s16le', audio], folder/'end-hold-silence.log')
    return video, audio


def check_environment():
    for tool in ('ffmpeg', 'ffprobe'):
        if not shutil.which(tool):
            raise RuntimeError(f'Required command unavailable: {tool}')
    filters = command(['ffmpeg', '-hide_banner', '-filters'], capture=True)
    for required in ('overlay', 'scale', 'pad', 'fps', 'tpad', 'trim', 'aresample', 'apad', 'atrim'):
        if not re.search(r'\s'+required+r'\s', filters):
            raise RuntimeError(f'FFmpeg filter unavailable: {required}')


def load_scenes(path, selected=None):
    data = json.loads(path.read_text())
    sources = data['scenes'] if isinstance(data, dict) else data
    if not sources:
        raise ValueError('Storyboard has no scenes')
    sources = sorted(sources, key=lambda s: s['order'])
    ids = [s['id'] for s in sources]
    if any(not isinstance(sid, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', sid) for sid in ids):
        raise ValueError('Scene IDs must contain only letters, numbers, underscores and hyphens')
    if len(set(ids)) != len(ids) or (selected and selected-set(ids)):
        raise ValueError('Duplicate or unknown scene IDs')
    result = []
    for index, source in enumerate(sources):
        if selected and source['id'] not in selected:
            continue
        kind = source.get('kind', 'app')
        if kind not in ('app', 'presenter'):
            raise ValueError(f"Scene {source['id']}: kind must be app or presenter")
        audio = locate(source['audio'], path.parent)
        if not audio.is_file():
            raise FileNotFoundError(f"Audio missing for {source['id']}: {audio}")
        narration = (source.get('narration') or '').strip()
        if not narration:
            raise ValueError(f"Scene {source['id']} has no narration")
        scene = {'id': source['id'], 'order': source['order'], 'display_number': index+1, 'total_scenes': len(sources), 'kind': kind,
                 'chapter': source.get('chapter', ''), 'title': source.get('title', ''), 'narration': narration,
                 'audio': str(audio), 'audio_duration': measured_duration(audio), 'caption_segments': source.get('caption_segments'), 'music': source.get('music', True)}
        hold = 0 if kind == 'presenter' else float(source.get('hold_after', .30))
        scene['frames'] = math.ceil((scene['audio_duration']+hold)*FPS-1e-6)
        scene['duration'] = scene['frames']/FPS
        scene['captions'], scene['caption_timing_method'] = scene_captions(scene)
        result.append(scene)
    if not result:
        raise ValueError('Selection contains no renderable scenes')
    return result


def map_captures(scenes, path):
    raw = json.loads(path.read_text()); source = raw.get('modules', raw.get('scenes', raw))
    for scene in scenes:
        entry = source.get(scene['id'])
        if entry is None and scene['kind'] == 'presenter':
            entry = {'path': f"talkinghead/{scene['id']}.mp4", 'type': 'video'}
        if entry is None:
            raise ValueError(f"No real capture mapping for {scene['id']}")
        entry = json.loads(json.dumps(entry))
        if isinstance(entry, dict) and entry.get('disclosure'):
            if len(entry['disclosure']) > 100:
                raise ValueError('Keep the footage disclosure under 100 characters')
            scene['disclosure'] = str(entry['disclosure'])
        clips = entry.get('clips', [entry]) if isinstance(entry, dict) else entry
        if not clips:
            raise ValueError(f"Empty capture timeline for {scene['id']}")
        normalized = []
        for clip in clips:
            copy = dict(clip); copy['path'] = str(locate(copy['path'], path.parent))
            if 'at_fraction' in copy:
                copy['at'] = float(copy.pop('at_fraction'))*scene['audio_duration']
            copy['at'] = round(float(copy.get('at', 0))*FPS)/FPS
            if not Path(copy['path']).is_file():
                raise FileNotFoundError(f"Missing {scene['id']} footage: {copy['path']}")
            normalized.append(copy)
        normalized.sort(key=lambda c: c['at'])
        if normalized[0]['at'] != 0 or any(c['at'] < 0 or c['at'] >= scene['duration'] for c in normalized) or len({c['at'] for c in normalized}) != len(normalized):
            raise ValueError(f"Invalid capture timeline for {scene['id']}")
        if scene['kind'] == 'presenter' and len(normalized) != 1:
            raise ValueError('Presenter scenes require one continuous talking-head clip')
        scene['clips'] = normalized
        callouts = entry.get('callouts', []) if isinstance(entry, dict) else []
        for callout in callouts:
            if 'start_fraction' in callout:
                callout['start'] = float(callout.pop('start_fraction'))*scene['audio_duration']
            if 'end_fraction' in callout:
                callout['end'] = float(callout.pop('end_fraction'))*scene['audio_duration']
            start, end = float(callout['start']), float(callout['end'])
            if start < 0 or end <= start or end > scene['duration'] or not str(callout.get('label', '')).strip() or len(callout['label']) > 38:
                raise ValueError(f"Invalid callout for {scene['id']} (label max 38 chars, inside scene)")
            callout.update(start=start, end=end)
            rect = callout.get('target_rect')
            if rect is not None:
                if len(rect) != 4 or any(not isinstance(v, (float, int)) or not math.isfinite(v) for v in rect):
                    raise ValueError('target_rect requires four normalized numbers')
                x, y, w, h = rect
                if min(x, y) < 0 or min(w, h) <= 0 or x+w > 1 or y+h > 1:
                    raise ValueError('target_rect must fit inside the app frame')
            if scene['kind'] == 'presenter':
                raise ValueError('Callouts belong on app scenes only')
        scene['callouts'] = callouts
        for clip in normalized:
            info = probe(clip['path']); video = next((v for v in info['streams'] if v.get('codec_type') == 'video'), None)
            if not video:
                raise ValueError(f"No image/video stream: {clip['path']}")
            if scene['kind'] == 'presenter':
                if clip.get('type') == 'image' or Path(clip['path']).suffix.lower() in IMAGE_EXTENSIONS:
                    raise ValueError('Presenter requires real talking-head video, never a still')
                available = float(video.get('duration') or info['format'].get('duration') or 0)-float(clip.get('source_start', 0))
                if available+.06 < scene['audio_duration']:
                    raise ValueError(f"Talking-head {scene['id']} is shorter than its narration")
    return scenes


def scene_signature(scene):
    sources = [scene['audio'], *[c['path'] for c in scene['clips']]]
    payload = {'scene': scene, 'brand': BRAND, 'renderer': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               'sources': [{'path': p, 'size': Path(p).stat().st_size, 'mtime_ns': Path(p).stat().st_mtime_ns} for p in sources]}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def cached_scene(scene, folder):
    receipt, video, audio = folder/'receipt.json', folder/'scene.mp4', folder/'scene.wav'
    if not all(p.is_file() for p in (receipt, video, audio)):
        return None
    if json.loads(receipt.read_text()).get('signature') != scene_signature(scene):
        return None
    return video, audio


def main():
    global BRAND, PROJECT, GRAPHICS
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--project', type=Path, default=Path('.'), help='demo working directory holding storyboard.json, capturemapping.json, brand.json')
    parser.add_argument('--output', type=Path, help='final MP4 (default <project>/<slug>-demo.mp4)')
    parser.add_argument('--scenes', help='comma-separated scene IDs to render; never assembles a partial final')
    parser.add_argument('--validate-only', action='store_true')
    parser.add_argument('--resume', action='store_true', help='reuse scene renders whose inputs have not changed')
    args = parser.parse_args()
    PROJECT = args.project.resolve()
    BRAND = json.loads((PROJECT/'brand.json').read_text())
    GRAPHICS = PROJECT/'graphics'; GRAPHICS.mkdir(parents=True, exist_ok=True)
    work = PROJECT/'render'; work.mkdir(parents=True, exist_ok=True)
    slug = BRAND.get('slug') or re.sub(r'[^a-z0-9]+', '-', BRAND['name'].lower()).strip('-')
    if not isinstance(slug, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', slug):
        raise ValueError('Brand slug must contain only letters, numbers, underscores and hyphens')
    output = (args.output or PROJECT/f'{slug}-demo.mp4').resolve()
    selected = set(filter(None, (x.strip() for x in args.scenes.split(',')))) if args.scenes else None
    check_environment()
    scenes = load_scenes(PROJECT/'storyboard.json', selected)
    map_captures(scenes, PROJECT/'capturemapping.json')
    elapsed, cues = 0, []
    for scene in scenes:
        scene['start'] = elapsed; scene['end'] = elapsed+scene['duration']
        cues.extend({**c, 'start': elapsed+c['start'], 'end': elapsed+c['end']} for c in scene['captions'])
        elapsed += scene['duration']
    manifest = {'width': WIDTH, 'height': HEIGHT, 'fps': FPS, 'duration': elapsed+2, 'partial': bool(selected), 'scenes': scenes}
    (work/('manifest-selected.json' if selected else 'manifest.json')).write_text(json.dumps(manifest, indent=2, ensure_ascii=False)+'\n')
    if args.validate_only:
        print(f'Validated {len(scenes)} scenes; schedule {elapsed+2:.2f}s. No video rendered.'); return
    videos, audio = [], []
    for scene in scenes:
        folder = work/scene['id']
        cached = cached_scene(scene, folder) if args.resume else None
        print(f'{"REUSE" if cached else "RENDER"} {scene["id"]} {scene["kind"]} {scene["duration"]:.2f}s', flush=True)
        v, a = cached or render_scene(scene, folder)
        videos.append(v); audio.append(a)
        (folder/'receipt.json').write_text(json.dumps({'signature': scene_signature(scene), 'duration': scene['duration']}, indent=2)+'\n')
    if selected:
        print(f'Rendered {len(scenes)} scenes. Full assembly needs every scene.'); return
    v, a = render_end_hold(2, work); videos.append(v); audio.append(a)
    vf = concat_file(work/'video.ffconcat', videos); af = concat_file(work/'audio.ffconcat', audio)
    ffmpeg(['-f', 'concat', '-safe', '0', '-i', vf, '-f', 'concat', '-safe', '0', '-i', af, '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2', '-movflags', '+faststart', '-metadata', f"title={BRAND['name']} — {BRAND.get('video_title', 'Product demo')}", output], work/'final-mux.log')
    subtitle = output.with_suffix('.srt')
    subtitle.write_text('\n\n'.join(f'{i+1}\n{srt_time(c["start"])} --> {srt_time(c["end"])}\n{c["text"]}' for i, c in enumerate(cues))+'\n')
    measured = probe(output); (work/'final-probe.json').write_text(json.dumps(measured, indent=2))
    video = next((s for s in measured['streams'] if s.get('codec_type') == 'video'), {})
    sound = next((s for s in measured['streams'] if s.get('codec_type') == 'audio'), {})
    if (video.get('codec_name'), video.get('width'), video.get('height'), video.get('r_frame_rate')) != ('h264', WIDTH, HEIGHT, f'{FPS}/1') or sound.get('codec_name') != 'aac':
        raise RuntimeError('Final video does not match the H.264/AAC 1080p30 delivery spec')
    if abs(float(measured['format']['duration'])-(elapsed+2)) > .1:
        raise RuntimeError('Final duration differs from the scene schedule; inspect render/final-probe.json')
    print(f'READY {output}\nSRT {subtitle}\nDuration {measured["format"]["duration"]}s')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'ERROR: {exc}', file=sys.stderr); sys.exit(1)
