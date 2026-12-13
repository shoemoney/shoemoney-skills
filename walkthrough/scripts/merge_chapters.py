#!/usr/bin/env python3
"""Merge the capture workers' chapters into storyboard.json and capturemapping.json.

Layout it reads (all inside <project>):
  chapters/<NN-slug>/scenes.json    written by one capture worker (see references/capture-brief.example.md)
  outline.json                      {"chapters": {"<NN-slug>": "Chapter title"},
                                     "presenters": [{"id": "P00", "at": "start" | "end" | "before:<NN-slug>",
                                                     "title": "...", "narration": "..."}]}
It writes storyboard.json and capturemapping.json for synth_voice.py and compose_demo.py.

Narration: a scene's `narration` wins, else its `suggested_narration`. Once storyboard.json exists, the
narration already in it is kept for every scene id (so edits made there survive a re-merge) unless
--reset-narration is given.
A scene with `result_audio` is followed by a "result" scene `<id>R`: the product's own sound plays over the
scene's last capture, without music; `result_caption` (optional) is its caption.
"""
import argparse, json, re, sys
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--project', type=Path, default=Path('.'))
    p.add_argument('--reset-narration', action='store_true')
    a = p.parse_args()
    project = a.project.resolve()
    outline = json.loads((project/'outline.json').read_text())
    brand = json.loads((project/'brand.json').read_text())
    story_path = project/'storyboard.json'
    kept = {}
    if story_path.exists() and not a.reset_narration:
        kept = {s['id']: s['narration'] for s in json.loads(story_path.read_text())['scenes']}
    presenters = outline.get('presenters', [])
    scenes, mapping, problems = [], {}, []

    def valid_name(value):
        return isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', value)

    def chapter_file(folder, name):
        root = project/'chapters'/folder
        path = (root/name).resolve()
        if Path(name).is_absolute() or not path.is_relative_to(root):
            raise ValueError(f'Expected a local file inside {folder}: {name}')
        if not path.is_file():
            problems.append(f'{folder}: missing {name}')
        return str(path.relative_to(project))

    slots = {'start', 'end'} | {'before:' + key for key in outline['chapters']}
    for pr in presenters:
        if pr['at'] not in slots:
            problems.append(f"Unknown presenter position: {pr['at']}")

    def add_presenters(slot, chapter):
        for pr in presenters:
            if pr['at'] == slot:
                scenes.append({'id': pr['id'], 'kind': 'presenter', 'chapter': chapter, 'title': pr.get('title', ''),
                               'narration': kept.get(pr['id'], pr['narration']), 'actions': []})

    names = list(outline['chapters'].items())
    add_presenters('start', f'00 · {brand["name"]}')
    for number, (folder, title) in enumerate(names, 1):
        if not valid_name(folder):
            problems.append(f'Invalid chapter folder: {folder}')
            continue
        chapter = f'{number:02d} · {title}'
        add_presenters(f'before:{folder}', chapter)
        source = project/chapter_file(folder, 'scenes.json')
        if not source.exists():
            continue
        entries = json.loads(source.read_text())
        if not entries:
            problems.append(f'{folder}: empty scene list')
        for s in entries:
            sid = s['id']
            clips = [{**c, 'path': chapter_file(folder, c['path'])} for c in s.get('clips', [])]
            if not clips:
                problems.append(f'{sid}: no clips')
                continue
            clips[0].pop('at', None); clips[0]['at_fraction'] = 0
            narration = kept.get(sid) or s.get('narration') or s.get('suggested_narration') or ''
            scene = {'id': sid, 'kind': 'app', 'chapter': chapter, 'title': s.get('title', ''), 'narration': narration,
                     'actions': s.get('labels', []), 'feature': s.get('feature', '')}
            scenes.append(scene)
            entry = {'clips': clips}
            if s.get('result_audio'):
                # Narrate the set-up first, then let the product's own sound play on the result capture.
                rid = sid + 'R'
                scenes.append({'id': rid, 'kind': 'app', 'chapter': chapter, 'title': f"Result: {s.get('title', '')}",
                               'narration': kept.get(rid) or s.get('result_caption') or f"Playing the real result: {s.get('title', sid)}.",
                               'actions': [], 'audio_source': chapter_file(folder, s['result_audio']),
                               'audio_source_seconds': s.get('result_audio_seconds', 10), 'music': False, 'hold_after': 0.4})
                last = dict(clips[-1])
                last.pop('at', None)
                mapping[rid] = {'clips': [{**last, 'at_fraction': 0}]}
            if s.get('callouts'):
                entry['callouts'] = s['callouts']
            if s.get('disclosure'):
                entry['disclosure'] = s['disclosure']
            mapping[sid] = entry
    add_presenters('end', f'{len(names)+1:02d} · Wrap up')
    for order, s in enumerate(scenes, 1):
        s['order'] = order
    ids = [s['id'] for s in scenes]
    if len(ids) != len(set(ids)):
        problems.append('duplicate scene ids')
    if not scenes:
        problems.append('No scenes to render')
    for scene in scenes:
        if not valid_name(scene['id']) or not scene['narration'].strip():
            problems.append(f"Invalid scene id or empty narration: {scene['id']}")
    if problems:
        for line in problems:
            print('PROBLEM', line, file=sys.stderr)
        return 1
    story_path.write_text(json.dumps({'product': brand['name'], 'scenes': scenes}, indent=2, ensure_ascii=False)+'\n')
    (project/'capturemapping.json').write_text(json.dumps(mapping, indent=2, ensure_ascii=False)+'\n')
    words = sum(len(s['narration'].split()) for s in scenes if not s.get('audio_source'))
    print(f'{len(scenes)} scenes ({sum(s["kind"] == "presenter" for s in scenes)} presenter, {sum(bool(s.get("audio_source")) for s in scenes)} result-audio); '
          f'{words} narrated words, about {words/3.2/60:.1f} min of narration')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (KeyError, OSError, TypeError, ValueError) as exc:
        sys.exit(f'Check your outline and chapter files: {exc}')
