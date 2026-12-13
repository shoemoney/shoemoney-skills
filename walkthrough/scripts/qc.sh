#!/usr/bin/env bash
# Usage: qc.sh <project-dir> [final.mp4]. Requires Python, Pillow and FFmpeg.
set -euo pipefail
if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then
  echo "Usage: qc.sh <project-dir> [final.mp4]" >&2
  exit 2
fi
PROJECT=$(cd "$1" && pwd)
python3 - "$PROJECT" "${2:-}" <<'PY'
import json, math, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw
project = Path(sys.argv[1])
if sys.argv[2]:
    video = Path(sys.argv[2]).resolve()
else:
    candidates = sorted(project.glob('*-walkthrough.mp4')) or sorted(project.glob('*-demo.mp4'))
    if len(candidates) != 1:
        raise SystemExit('Choose a video explicitly: qc.sh <project-dir> <final.mp4>')
    video = candidates[0]
if not video.is_file():
    raise SystemExit(f'Video missing: {video}. Render with compose_demo.py or finish.py, then retry QC.')
subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_name,width,height,r_frame_rate', '-of', 'compact', str(video)], check=True)
subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', str(video), '-f', 'null', '-'], check=True)
print('Full decode clean', flush=True)
manifest = json.loads((project/'render'/'manifest.json').read_text())
if not manifest['scenes']:
    raise SystemExit('Manifest has no scenes. Render a full storyboard, then retry QC.')
total = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(video)], text=True))
offset = max(0.0, total-float(manifest['duration']))
qc = project/'qc'
qc.mkdir(exist_ok=True)
cols = min(6, len(manifest['scenes']))
sheet = Image.new('RGB', (480*cols, 300*math.ceil(len(manifest['scenes'])/cols)), 'black')
for index, scene in enumerate(manifest['scenes']):
    t = offset+float(scene['start'])+min(2.0, float(scene['duration'])/2)
    # Numeric filenames prevent arbitrary manifest IDs from becoming output paths.
    frame = qc/f'scene-{index+1:03d}.png'
    subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-y', '-ss', f'{t:.3f}', '-i', str(video), '-frames:v', '1', '-vf', 'scale=480:270:force_original_aspect_ratio=decrease,pad=480:270:(ow-iw)/2:(oh-ih)/2', str(frame)], check=True)
    x, y = (index%cols)*480, (index//cols)*300
    with Image.open(frame) as image:
        sheet.paste(image.convert('RGB'), (x, y))
    ImageDraw.Draw(sheet).text((x+8, y+276), str(scene['id']), fill='white')
contact = qc/'contact-sheet.jpg'
sheet.save(contact, quality=92)
print(f'Contact sheet: {contact} ({len(manifest["scenes"])} scenes)')
print(f'Next: open {video} in your video player; inspect {contact}; or rerun QC after edits.')
PY
