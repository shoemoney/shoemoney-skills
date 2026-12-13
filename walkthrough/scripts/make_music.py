#!/usr/bin/env python3
"""Generate an upbeat instrumental music bed for the walkthrough and make it loop without a seam.

Reads <project>/brand.json (`music_prompt`, optional) and writes:
  <project>/music/raw.mp3   what the model returned (Replicate stability-ai/stable-audio-2.5, up to 190 s)
  <project>/music/bed.wav   48 kHz stereo, tail cross-faded into the head so finish.py can loop it for any length

The Replicate token comes only from $REPLICATE_API_TOKEN.
To use your own track instead, pass --source FILE (no network call); it is still made loopable.
"""
import argparse, json, os, subprocess, sys, time, urllib.request
from pathlib import Path

import numpy as np

DEFAULT_PROMPT = ('upbeat modern tech background music, bright plucky synths, light punchy drums, warm bass, '
                  'optimistic and confident, steady 118 bpm, instrumental, no vocals, clean mix')
MODEL = 'stability-ai/stable-audio-2.5'
RATE = 48000


def token():
    t = os.environ.get('REPLICATE_API_TOKEN')
    if t:
        return t
    raise RuntimeError('Set REPLICATE_API_TOKEN to generate music, or use --source FILE for offline audio.')


def api(url, key, body=None):
    # Replicate sits behind Cloudflare, which blocks urllib's default User-Agent (HTTP 403, error code 1010).
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={'Authorization': f'Bearer {key}', 'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode(), strict=False)


def generate(prompt, seconds, seed, out):
    key = token()
    body = {'input': {'prompt': prompt, 'duration': seconds, **({'seed': seed} if seed is not None else {})}}
    p = api(f'https://api.replicate.com/v1/models/{MODEL}/predictions', key, body)
    while p['status'] not in ('succeeded', 'failed', 'canceled'):
        time.sleep(4)
        p = api(p['urls']['get'], key)
    if p['status'] != 'succeeded':
        raise RuntimeError(f"music generation {p['status']}: {p.get('error')}")
    url = p['output'] if isinstance(p['output'], str) else p['output'][0]
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    out.write_bytes(urllib.request.urlopen(req, timeout=300).read())


def decode(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 's16le', '-ac', '2', '-ar', str(RATE), '-'], check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).astype(np.float32) / 32768


def loopable(x, fade=4.0):
    """Drop the model's own ending, then lay the tail over the head so the last sample runs into the first."""
    level = np.abs(x).max(axis=1)
    loud = np.nonzero(level > 0.02)[0]
    if not len(loud):
        raise RuntimeError('music contains no audible samples; choose a different --source FILE')
    x = x[loud[0]:loud[-1] + 1]
    x = x[:max(len(x) - int(2.5 * RATE), int(20 * RATE))]          # models fade or stop awkwardly at the end
    n = int(fade * RATE)
    if len(x) < 4 * n:
        raise RuntimeError('music is too short to loop')
    ramp = np.linspace(0, 1, n, dtype=np.float32)[:, None]
    head = x[:n] * np.sqrt(ramp) + x[-n:] * np.sqrt(1 - ramp)
    out = np.concatenate([head, x[n:-n]])
    return out / max(1e-6, np.abs(out).max()) * 0.89


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--project', type=Path, default=Path('.'))
    p.add_argument('--prompt', help='overrides brand.json music_prompt')
    p.add_argument('--seconds', type=int, default=190, help='length to ask the model for (max 190)')
    p.add_argument('--seed', type=int)
    p.add_argument('--source', type=Path, help='use this audio file instead of generating one')
    a = p.parse_args()
    if a.seconds <= 0:
        p.error('--seconds must be positive')
    project = a.project.resolve()
    brand = json.loads((project/'brand.json').read_text()) if (project/'brand.json').exists() else {}
    folder = project/'music'; folder.mkdir(exist_ok=True)
    source = a.source
    if not source:
        source = folder/'raw.mp3'
        prompt = a.prompt or brand.get('music_prompt') or DEFAULT_PROMPT
        print(f'GENERATING {min(a.seconds, 190)}s: {prompt}', flush=True)
        generate(prompt, min(a.seconds, 190), a.seed, source)
    bed = loopable(decode(source))
    out = folder/'bed.wav'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ac', '2', '-ar', str(RATE), '-i', '-', '-c:a', 'pcm_s16le', str(out)], input=bed.tobytes(), check=True)
    print(f'READY {out} ({len(bed)/RATE:.1f}s, loops cleanly). Next: run finish.py.')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'ERROR: {exc}\nNext: [1, default] use --source FILE; [2] set REPLICATE_API_TOKEN and rerun; [3] omit music when rendering. Ctrl-C exits.', file=sys.stderr); sys.exit(1)
