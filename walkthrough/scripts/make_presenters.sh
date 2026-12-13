#!/usr/bin/env bash
# Validate pre-recorded presenter clips, or run a user-supplied generator.
# Usage: make_presenters.sh PROJECT [PORTRAIT] [--source-dir DIR | --command TEMPLATE]
# Default input/output: PROJECT/talkinghead/<scene-id>.mp4. Requires python3 and ffprobe.
# Command placeholders (argv, no shell): {audio}, {portrait}, {output}, {prompt_file}, {id}.
# WALKTHROUGH_PRESENTER_COMMAND supplies the same template. Use authorized likenesses only.
set -euo pipefail
exec python3 - "$@" <<'PY'
import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def probe(path):
    info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams',
                      '-show_format', '-of', 'json', str(path)], text=True))
    duration = float(info['format']['duration'])
    if not 0 < duration < float('inf'):
        raise ValueError(f'invalid duration: {path}')
    return duration, info['streams']


def main():
    p = argparse.ArgumentParser(description='Prepare presenter clips from supplied MP4s or an explicit generator command.')
    p.add_argument('project', type=Path)
    p.add_argument('portrait', type=Path, nargs='?')
    p.add_argument('--source-dir', type=Path, help='directory containing <scene-id>.mp4 files')
    p.add_argument('--command', default=os.environ.get('WALKTHROUGH_PRESENTER_COMMAND'), help='generator argv template')
    a = p.parse_args()
    if a.command and a.source_dir:
        p.error('choose --source-dir or --command')
    if not shutil.which('ffprobe'):
        p.error('ffprobe missing; install ffmpeg and rerun')
    project = a.project.resolve()
    portrait = a.portrait.resolve() if a.portrait else project/'presenter.png'
    folder = project/'talkinghead'
    scenes = [s for s in json.loads((project/'storyboard.json').read_text())['scenes'] if s.get('kind') == 'presenter']
    if not scenes:
        print('No presenter scenes. Next: compose the walkthrough.')
        return
    ids = [s['id'] for s in scenes]
    if len(set(ids)) != len(ids) or any(not re.fullmatch(r'[A-Za-z0-9_-]+', sid) for sid in ids):
        raise ValueError('scene IDs must be unique and contain only letters, digits, underscores, or hyphens')
    folder.mkdir(exist_ok=True)
    brand = json.loads((project/'brand.json').read_text()) if (project/'brand.json').exists() else {}
    with tempfile.TemporaryDirectory(prefix='walkthrough-presenter-') as tmp:
        prompt_file = Path(tmp)/'prompt.txt'
        prompt_file.write_text(brand.get('presenter_prompt') or 'Presenter speaking directly to camera, natural movement, fixed framing.', encoding='utf-8')
        for scene in scenes:
            sid = scene['id']
            audio = (project/scene['audio']).resolve()
            need, streams = probe(audio)
            if not any(s.get('codec_type') == 'audio' for s in streams):
                raise ValueError(f'no audio stream: {audio}')
            out = folder/f'{sid}.mp4'
            source = a.source_dir.resolve()/f'{sid}.mp4' if a.source_dir else out
            if a.command:
                source = Path(tmp)/f'{sid}.mp4'
                fields = dict(audio=str(audio), portrait=str(portrait), output=str(source), prompt_file=str(prompt_file), id=sid)
                args = [part.format(**fields) for part in shlex.split(a.command)]
                if not args:
                    raise ValueError('--command cannot be empty')
                subprocess.run(args, check=True)
            got, streams = probe(source)
            if not any(s.get('codec_type') == 'video' for s in streams):
                raise ValueError(f'no video stream: {source}')
            if got + 0.06 < need:
                raise ValueError(f'{sid}: clip is {got:.2f}s but narration needs {need:.2f}s')
            if source.resolve() != out.resolve():
                shutil.copyfile(source, out)
            print(f'READY {sid} clip={got:.2f}s narration={need:.2f}s', flush=True)
    print('Presenter clips validated. Next: compose the walkthrough.')


try:
    main()
except (OSError, KeyError, ValueError, subprocess.SubprocessError) as exc:
    print(f'ERROR: {exc}\nNext: [1, default] put recordings in PROJECT/talkinghead and rerun; [2] use --source-dir DIR; [3] use --command TEMPLATE. Ctrl-C exits.', file=sys.stderr)
    sys.exit(1)
PY
