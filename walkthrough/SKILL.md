---
name: walkthrough
description: "Make or revise a narrated product walkthrough, software demo, game tour or tutorial from real captures. Use when asked to show how a product works on video. Produces an HD MP4 and timed SRT with optional presenter footage, cinematic opening and music."
---

# Walkthrough

Take the product name from the request. Find the matching app, build or URL. Use the current project when it is unambiguous. Define the audience and what they should be able to do after watching. Cover the requested journey, or inventory the whole product when the user requests a complete tour.

Aim for a clear result on screen for every claim. Preserve the user's branding and pacing. A short app demo can go straight to the first action. A launch film can open with the studio splash and a presenter, then give the product the whole stage.

## 1. Prepare a project

Read [the setup guide](README.md) for dependencies and [the file formats](references/storyboard-schema.md). Set `S` to the directory containing this SKILL.md. Use a new writable output directory outside the app's source tree. For example, from the skill folder in Bash:

```bash
S="$PWD"
P="$(mktemp -d "${TMPDIR:-/tmp}/walkthrough-XXXXXXXX")"
mkdir -p "$P"/{captures,audio,talkinghead,splash,music,chapters}
cp "$S/assets/brand.example.json" "$P/brand.json"
```

Use durable storage for the final deliverables. Edit the brand file before rendering. Set the product name, slug, wordmark, URL, video title and credit. Take colors from the product. Pick a dark matte and test its contrast with the accent. Supply a transparent logo PNG for the splash. Set accurate disclosure lines for demo data, shortened waits, scripted gameplay and generated presenters. Use a voice and likeness the user has permission to use. Keep private assets and credentials outside the skill.

## 2. Plan and capture

Write an inventory of screens, actions, expected results and known gaps. Group related features by the job a viewer is trying to do. Use routes, menus, documentation and tests to find features. Write `outline.json` in the output directory. Chapter keys give the folder names and insertion order gives the running order.

```json
{
  "chapters": {"01-record": "Record a trail", "02-export": "Share the map"},
  "presenters": [
    {"id": "P00", "at": "start", "title": "Welcome", "narration": "Today I'll record a trail and export the map."}
  ]
}
```

Omit `presenters` for a voiceover-only cut. Other presenter positions are `before:02-export` and `end`. Match the supplied footage to each line.

Follow [the capture brief](references/capture-brief.example.md) for each chapter. For large products, separate chapters can be recorded concurrently when authorized. Give each recorder its own test data, browser profile, port, budget and chapter folder. Record a game with the engine's capture tools or a screen recorder. Use scripted controls when appropriate and disclose the automation.

- Show the state before an action, the real control, the action and the result. Record motion when motion is the point.
- Capture 16:9 footage, ideally 1440×810 or 1920×1080. Mask secrets before recording. Use test accounts and reversible actions. Keep purchases, external uploads and publication within the user's authorization.
- Check numbers against the UI or event log. Save actual sound output as a result scene when the sound matters. Record unavailable features in each chapter's `not_shown.md`.
- Write the chapter's `scenes.json` using unique IDs. Check all captures before moving on.

## 3. Write the narration

```bash
python3 "$S/scripts/merge_chapters.py" --project "$P"
```

Edit `storyboard.json` against the actual footage. The merger preserves narration by ID on subsequent runs. Use `--reset-narration` only when deliberately replacing those edits. Keep each sentence about one visible action. Say the exact control label. Start with 20–40 words per ordinary scene, then use the actual duration of the recording. Leave room for a viewer to see the outcome. Compare the inventory with the chapter reports.

Use `capturemapping.json` to check timing and measured callout positions. Label a control only while it is visible. Keep labels within 38 characters. A result scene plays the supplied sound with its own caption and no music. Keep separate caption spellings and pronunciation overrides for names, abbreviations and numbers.

## 4. Record and assemble

Choose one narration path from the README. The default runs locally. For a custom command, review the command and authorize its use before sharing text or media with any provider.

```bash
python3 "$S/scripts/synth_voice.py" --project "$P"
```

Listen to pronunciations. Fix difficult words in `brand.json`, then repeat the command with the affected scene IDs. Supply presenter footage as `talkinghead/<id>.mp4` when needed. Run `bash "$S/scripts/make_presenters.sh" "$P"` to check those recordings. Watch the opening and sample each clip for speech sync, facial motion and continuity. Replace short or mismatched clips.

For a studio opening, run `python3 "$S/scripts/make_splash.py" --project "$P"`. Inspect `splash/contact.jpg` for legibility, framing and logo contrast. Skip it for a direct opening. To prepare licensed music, run `python3 "$S/scripts/make_music.py" --project "$P" --source "/path/to/music.mp3"`. Listen across the loop boundary.

## 5. Render and verify

```bash
python3 "$S/scripts/compose_demo.py" --project "$P" --validate-only
python3 "$S/scripts/compose_demo.py" --project "$P" --resume
python3 "$S/scripts/finish.py" --project "$P" --no-splash --music-level 0
```

Remove `--no-splash` to prepend the rendered opener. Change `--music-level 0` to `--music-level 0.2` to mix the prepared bed. The finisher ducks music under speech, shifts the SRT by the opener length and writes `<slug>-walkthrough.mp4` and `<slug>-walkthrough.srt`. Use the actual slug in the check below.

```bash
bash "$S/scripts/qc.sh" "$P" "$P/trail-notes-walkthrough.mp4"
```

Check the full decode, duration, streams and contact sheet. Watch the cuts, listen at a narration line, a result and the ending. Check captions at the beginning and end. Make sure every feature in the coverage report has a visible result or an explicit gap. Deliver the video and SRT with their paths, duration, scene count, omissions and any provider spend. Keep distribution separate unless the user requests it.

## Revisions

- For one line, edit the storyboard, regenerate that scene's audio and replace any corresponding presenter clip. Check the caption timing.
- For one visual, replace the capture or change its mapping. Revalidate and compose with `--resume` to reuse unaffected scenes. A `--scenes C1-01,C1-02` selection makes a review cut. Render all scenes again before finishing.
- For new branding, regenerate affected graphics and check the intro and end card. For a music-only change, prepare the replacement bed and rerun the finisher.
- If a command fails, address the reported missing media, timing or dependency. Preserve the last good cut until its replacement passes QC.
