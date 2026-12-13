#!/usr/bin/env python3
"""Final assembly: cinema splash + the composed walkthrough, with the music bed mixed under the narration.

Inputs (all inside <project>):
  splash/splash.mp4          from make_splash.py (has its own sound; no music is laid over it)
  <slug>-demo.mp4 + .srt     from compose_demo.py (narration only)
  music/bed.wav              from make_music.py (loopable)
  render/manifest.json       scene times; a scene with "music": false in storyboard.json plays without music
                             (use it for scenes whose sound IS the result: generated speech, a song, a video with audio)
Outputs:
  <slug>-walkthrough.mp4     1920x1080, 30 fps, H.264 + AAC, narration at about -16 LUFS
  <slug>-walkthrough.srt     the demo's captions shifted by the splash length

The music is looped to length, ducked by the narration (side-chain), fades in after the splash and out
under the end card.
"""
import argparse, json, math, re, shutil, subprocess, sys
from pathlib import Path


def duration(path):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)], text=True))


def shift_srt(text, seconds):
    def bump(m):
        h, mi, s, ms = map(int, m.groups())
        total_ms = round((h*3600 + mi*60 + s + ms/1000 + seconds)*1000)
        hours, remainder = divmod(total_ms, 3600000)
        minutes, remainder = divmod(remainder, 60000)
        secs, millis = divmod(remainder, 1000)
        return f'{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}'
    return re.sub(r'(\d\d):(\d\d):(\d\d),(\d\d\d)', bump, text)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--project', type=Path, default=Path('.'))
    p.add_argument('--music-level', type=float, default=0.20, help='music gain before ducking (0 to 1); 0 leaves it out')
    p.add_argument('--no-splash', action='store_true')
    a = p.parse_args()
    if not math.isfinite(a.music_level) or not 0 <= a.music_level <= 1:
        p.error('--music-level must be between 0 and 1')
    for tool in ('ffmpeg', 'ffprobe'):
        if not shutil.which(tool):
            p.error(f'{tool} must be installed on PATH')
    project = a.project.resolve()
    brand = json.loads((project/'brand.json').read_text())
    slug = brand.get('slug') or re.sub(r'[^a-z0-9]+', '-', brand['name'].lower()).strip('-')
    if not isinstance(slug, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', slug):
        p.error('Brand slug must contain only letters, numbers, underscores and hyphens')
    demo, splash, bed = project/f'{slug}-demo.mp4', project/'splash'/'splash.mp4', project/'music'/'bed.wav'
    out = project/f'{slug}-walkthrough.mp4'
    for f in [demo] + ([] if a.no_splash else [splash]):
        if not f.exists():
            raise RuntimeError(f'missing {f}')
    use_music = a.music_level > 0 and bed.exists()
    if a.music_level > 0 and not bed.exists():
        print('WARNING: no music/bed.wav; rendering without music (run make_music.py)', file=sys.stderr)
    total = duration(demo)
    scenes = json.loads((project/'render'/'manifest.json').read_text())['scenes']
    quiet = [(s['start'], s['end']) for s in scenes if s.get('music') is False]

    inputs, graph = ['-i', str(demo)], []
    fmt = 'aformat=sample_rates=48000:channel_layouts=stereo'
    if use_music:
        inputs += ['-stream_loop', '-1', '-i', str(bed)]
        mute = ''.join(f",volume=0:enable='between(t,{s-0.25:.2f},{e+0.25:.2f})'" for s, e in quiet)
        graph += [
            f'[0:a]{fmt},asplit=2[nar][key]',
            f"[1:a]{fmt},atrim=0:{total:.3f},volume={a.music_level}{mute},afade=t=in:d=1.5,afade=t=out:st={max(0, total-2.5):.2f}:d=2.5[bed]",
            '[bed][key]sidechaincompress=threshold=0.02:ratio=10:attack=30:release=700:makeup=1[duck]',
            '[nar][duck]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11[main]',
        ]
    else:
        graph += [f'[0:a]{fmt},loudnorm=I=-16:TP=-1.5:LRA=11[main]']
    offset = 0.0
    if a.no_splash:
        graph += ['[0:v]null[v]', '[main]anull[a]']
    else:
        offset = duration(splash)
        inputs += ['-i', str(splash)]
        idx = 2 if use_music else 1
        graph += [
            f'[{idx}:v]scale=1920:1080,fps=30,format=yuv420p,setsar=1[sv]', '[0:v]fps=30,format=yuv420p,setsar=1[dv]',
            f'[{idx}:a]{fmt}[sa]', '[sv][dv]concat=n=2:v=1:a=0[v]', '[sa][main]concat=n=2:v=0:a=1[a]',
        ]
    subprocess.run(['ffmpeg', '-v', 'error', '-stats', '-nostdin', '-y', *inputs, '-filter_complex', ';'.join(graph), '-map', '[v]', '-map', '[a]',
                    '-c:v', 'libx264', '-threads', '4', '-preset', 'fast', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', '30',
                    '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', f'{offset+total:.3f}', '-movflags', '+faststart', str(out)], check=True)
    srt = demo.with_suffix('.srt')
    if srt.exists():
        out.with_suffix('.srt').write_text(shift_srt(srt.read_text(), offset))
    print(f'READY {out}\nDuration {duration(out):.2f}s (splash {offset:.2f}s + walkthrough {total:.2f}s), music {"on" if use_music else "off"}, {len(quiet)} scene(s) without music')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'ERROR: {exc}', file=sys.stderr); sys.exit(1)
