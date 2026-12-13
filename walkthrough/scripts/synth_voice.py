#!/usr/bin/env python3
"""Create audio/<id>.wav and measured storyboard timings using local speech or supplied WAVs.

Requires ffmpeg/ffprobe and espeak-ng, espeak, or macOS say. --source-dir uses
<id>.wav recordings. --command (or WALKTHROUGH_TTS_COMMAND) runs an explicitly
supplied speech tool as argv, without a shell; placeholders: {text_file}, {output},
{voice}. Only use voices and recordings you are authorized to use.
"""
import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def spoken(text, brand):
    for src, dst in (brand.get('pronunciation') or {}).items():
        text = text.replace(src, dst)
    return text


def duration(path):
    value = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries',
                  'format=duration', '-of', 'csv=p=0', str(path)], text=True))
    if not 0 < value < float('inf'):
        raise ValueError(f'Invalid audio duration: {path}')
    return value


def convert(source, out, seconds=None):
    args = ['ffmpeg', '-v', 'error', '-y', '-i', str(source)]
    if seconds is not None:
        if seconds <= 0:
            raise ValueError('audio_source_seconds must be positive')
        args += ['-t', str(seconds)]
    subprocess.run(args + ['-ar', '48000', '-ac', '2', '-c:a', 'pcm_s16le', str(out)], check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project', type=Path, default=Path('.'))
    p.add_argument('--voice', default='', help='engine voice name; omitted uses the local engine default')
    p.add_argument('--engine', choices=['auto', 'espeak-ng', 'espeak', 'say'], default='auto')
    p.add_argument('--source-dir', type=Path, help='directory containing supplied <scene-id>.wav recordings')
    p.add_argument('--command', default=os.environ.get('WALKTHROUGH_TTS_COMMAND'), help='speech command argv template')
    p.add_argument('--force', action='store_true')
    p.add_argument('scenes', nargs='*', help='scene IDs to (re)record; default all')
    a = p.parse_args()
    if a.source_dir and a.command:
        p.error('choose --source-dir or --command')
    for tool in ('ffmpeg', 'ffprobe'):
        if not shutil.which(tool):
            p.error(f'{tool} missing; install it, then rerun (or exit with Ctrl-C)')
    command_hash = hashlib.sha256(a.command.encode()).hexdigest() if a.command else None
    project = a.project.resolve()
    story_path = project/'storyboard.json'
    story = json.loads(story_path.read_text())
    brand = json.loads((project/'brand.json').read_text()) if (project/'brand.json').exists() else {}
    ids = [s['id'] for s in story['scenes']]
    if len(set(ids)) != len(ids) or any(not re.fullmatch(r'[A-Za-z0-9_-]+', sid) for sid in ids):
        p.error('scene IDs must be unique and contain only letters, digits, underscores, or hyphens')
    wanted = set(a.scenes) or set(ids)
    if wanted - set(ids):
        p.error(f'unknown scene IDs: {sorted(wanted - set(ids))}')
    folder = project/'audio'
    folder.mkdir(exist_ok=True)
    manifest_path = folder/'manifest.json'
    entries = {x['id']: x for x in json.loads(manifest_path.read_text())} if manifest_path.exists() else {}
    for scene in story['scenes']:
        sid = scene['id']
        if sid not in wanted:
            continue
        text = spoken(scene['narration'], brand)
        local = folder/f'{sid}.wav'
        prev = entries.get(sid)
        # Supplied sources are always read again, so replacing a recording takes effect.
        reuse = not a.force and not a.source_dir and not scene.get('audio_source') and local.exists() and prev and prev.get('source') == 'synthesis' and prev.get('spoken_text') == text and prev.get('voice', '') == a.voice and prev.get('engine', 'auto') == a.engine and prev.get('command_hash') == command_hash
        if reuse:
            timing = {'duration': duration(local)}
            print(f'REUSE {sid} {timing["duration"]:.2f}s', flush=True)
        else:
            start = time.monotonic()
            with tempfile.TemporaryDirectory(prefix='walkthrough-tts-') as tmp:
                tmp = Path(tmp)
                output = tmp/'speech.wav'
                if scene.get('audio_source'):
                    source = (project/scene['audio_source']).resolve()
                    convert(source, output, scene.get('audio_source_seconds', 12))
                    scene.setdefault('music', False)
                elif a.source_dir:
                    convert(a.source_dir.resolve()/f'{sid}.wav', output)
                else:
                    text_file = tmp/'speech.txt'
                    text_file.write_text(text, encoding='utf-8')
                    if a.command:
                        args = [part.format(text_file=str(text_file), output=str(output), voice=a.voice) for part in shlex.split(a.command)]
                        if not args:
                            raise ValueError('--command cannot be empty')
                    else:
                        engine = a.engine if a.engine != 'auto' else next((x for x in ('espeak-ng', 'espeak', 'say') if shutil.which(x)), None)
                        if not engine or not shutil.which(engine):
                            raise RuntimeError('No speech engine found. Install espeak-ng, supply --source-dir WAV_DIR, or set --command TOOL; Ctrl-C exits.')
                        args = [engine, '-f', str(text_file)]
                        if a.voice:
                            args += ['-v', a.voice]
                        args += ['-o', str(output), '--data-format=LEI16@48000'] if engine == 'say' else ['-w', str(output)]
                    subprocess.run(args, check=True)
                normalized = tmp/'normalized.wav'
                convert(output, normalized)
                timing = {'duration': duration(normalized), 'synthesis_seconds': round(time.monotonic()-start, 2)}
                shutil.copyfile(normalized, local)
            print(f'READY {sid} {timing["duration"]:.2f}s', flush=True)
        entries[sid] = {'id': sid, 'text': scene['narration'], 'spoken_text': text,
                        'path': f'audio/{sid}.wav', 'voice': a.voice, 'engine': a.engine,
                        'source': 'recording' if a.source_dir or scene.get('audio_source') else 'synthesis',
                        'command_hash': command_hash, **timing}
        scene['audio'] = f'audio/{sid}.wav'
        scene['measured_duration_seconds'] = timing['duration']
        manifest_path.write_text(json.dumps([entries[k] for k in sorted(entries)], indent=2, ensure_ascii=False)+'\n')
        story_path.write_text(json.dumps(story, indent=2, ensure_ascii=False)+'\n')
    total = sum(entries[sid]['duration'] for sid in ids if sid in entries)
    print(f'RECORDED {len(entries)} scenes; narration total {total:.2f}s. Next: prepare presenter clips or compose the walkthrough.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f'ERROR: {exc}\nNext: correct the input and rerun, choose --source-dir WAV_DIR, or exit with Ctrl-C.', file=sys.stderr)
        sys.exit(1)
