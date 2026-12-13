# Working directory layout and schemas

Everything for one demo lives in one folder, `~/videos/walkthroughs/<slug>-<YYYYMMDD>/`
(or wherever the user points). Scripts take `--project <that dir>`.

```
<project>/
├── brand.json            product name, url, colors, highlight words, disclosures (copy assets/brand.example.json)
├── storyboard.json       the cut: ordered scenes with narration, kind, chapter, title
├── capturemapping.json   which real files show during each scene, plus callouts
├── presenter.png         the 16:9 portrait every talking-head clip is generated from
├── audio/<id>.wav        one narration WAV per scene (+ manifest.json), from synth_voice.py
├── captures/             real screenshots / screen recordings of the product, named <id>-<nn>-<what>.png
├── talkinghead/<id>.mp4  full-motion presenter clips, from make_presenters.sh
├── render/               per-scene renders, receipts, manifest.json, final-probe.json
├── graphics/             generated frames, callouts, end card
├── qc/                   contact sheet + per-scene frames from qc.sh
└── <slug>-demo.mp4 + .srt
```

## storyboard.json

```json
{
  "product": "Trail Notes",
  "scenes": [
    {
      "id": "S01",
      "order": 1,
      "kind": "presenter",
      "chapter": "01 · Welcome",
      "title": "Meet the product",
      "narration": "I use Trail Notes to map a hike. Let me show you how I save a new trail.",
      "actions": [],
      "audio": "audio/S01.wav"
    },
    {
      "id": "S02",
      "order": 2,
      "kind": "app",
      "chapter": "02 · Your account",
      "title": "Create an account or sign in",
      "narration": "Create account takes my name, email, and matching passwords. Returning users choose Log in.",
      "actions": [
        "From home, click Create account; capture the empty form",
        "Fill name/email/passwords with demo values; capture before submit",
        "Click Log in; capture the login screen"
      ],
      "audio": "audio/S02.wav",
      "hold_after": 0.3,
      "caption_segments": [
        {"start": 0, "end": 3.8, "text": "Create account takes my name, email, and matching passwords."},
        {"start": 3.8, "end": 6.1, "text": "Returning users choose Log in."}
      ]
    }
  ]
}
```

- `id` a unique alphanumeric ID with optional internal underscores or hyphens (`S01`, `E14`). `order` drives sequence; the on-screen number is the position.
- `kind`: `presenter` (one continuous talking-head clip, no hold) or `app` (captures, optional `hold_after` seconds).
- `narration` is what the voice says and what captions show. Keep sentences short; captions wrap at 62
  characters and refuse more than two lines.
- `actions` is for the capture pass: literal, checkable steps in the real UI. Not rendered.
- `audio` is filled by `synth_voice.py`; `measured_duration_seconds` too. Never hand-guess durations.
- `caption_segments` optional. Without them captions are phrase-split and spread across the measured audio.

## capturemapping.json

```json
{
  "S02": {
    "clips": [
      {"path": "captures/S02-01-signup-form.png", "type": "image", "at_fraction": 0},
      {"path": "captures/S02-02-filled.png", "type": "image", "at_fraction": 0.45},
      {"path": "captures/S02-03-login.mp4", "type": "video", "at_fraction": 0.75, "source_start": 1.2}
    ],
    "disclosure": "SIGNUP EXPLAINED · CONTINUING IN A DEMO ACCOUNT",
    "callouts": [
      {"start_fraction": 0.1, "end_fraction": 0.4, "label": "Use your own account", "target_rect": [0.62, 0.30, 0.20, 0.06]}
    ]
  },
  "S01": {"path": "talkinghead/S01.mp4", "type": "video"}
}
```

- Paths are relative to the mapping file. The first clip must start at 0. `at` (seconds) or `at_fraction`
  (of measured narration) place later clips. A clip holds its last frame until the next one.
- Optional `crop` `{x,y,width,height}` in source pixels. Captures are scaled into a 1440×810 opening,
  so shoot the browser at a 16:9 viewport (1440×810 or 1920×1080) and no crop is needed.
- Callout `label` ≤ 38 chars, lives in the right matte. `target_rect` is normalized to the app frame and
  draws corner brackets on a real control. Presenter scenes take no callouts.
- Presenter scenes may be omitted; they default to `talkinghead/<id>.mp4`.
- `disclosure` (≤ 100 chars) replaces the footer's default disclosure line for that scene.

## brand.json

See `assets/brand.example.json`. `wordmark` is `[accent part, plain part]`. `highlight_words` are
painted in the accent color inside captions (product name, feature names, key verbs). `pronunciation`
maps spellings to how the TTS should say them (`GPS` → `G P S`).
`presenter_prompt` supplies optional direction to a custom presenter command.

## Additions for /walkthrough

- `outline.json` and `chapters/<NN-slug>/scenes.json` are merged into `storyboard.json` and
  `capturemapping.json` by `merge_chapters.py`; see its header and `capture-brief.example.md`.
- Scene field `audio_source` (path): the scene plays that file (the product's own generated sound)
  instead of narration; `narration` is then only the caption. `audio_source_seconds` caps it (default 12).
- Scene field `music` (`false`): `finish.py` mutes the music bed for that scene. Set automatically for
  `audio_source` scenes.
- `brand.json`: `presented_by` and `logo` feed the splash; `music_prompt` feeds the music bed.
- Extra folders: `splash/` (splash.mp4, splash.wav, contact.jpg), `music/` (raw.mp3, bed.wav).
  Final outputs: `<slug>-walkthrough.mp4` and `.srt`.
