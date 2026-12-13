# Walkthrough

Turn a real session with your product into a narrated **1080p walkthrough with captions**. Ask your agent to record the journey, or give it your own clips and narration. A chapter can show a browser workflow, a terminal session or a complete run down a mountain.

[Watch the Apex Drift demo on YouTube](https://youtu.be/hZ2DXzGf-48) · [Agent instructions](SKILL.md) · [Capture brief](references/capture-brief.example.md) · [File formats](references/storyboard-schema.md)

The Apex Drift video used custom game footage and a personalized presenter. Bring your own voice, presenter and branding. The public kit includes the chapter merger, voice tools, compositor, opening sequence, music mixer and quality checks.

## Install

From the root of a fresh clone, choose the target for your agent. Check for an existing local copy first. The installer creates a link to the clone.

```bash
git clone https://github.com/shoemoney/shoemoney-skills.git
cd shoemoney-skills
bash install.sh --target ~/.codex/skills walkthrough
# For Claude Code instead
# bash install.sh --target ~/.claude/skills walkthrough
```

Use `$walkthrough` in Codex or `/walkthrough` in Claude Code. For example:

> Make a two-minute walkthrough of my game. Capture a real run, explain the first jump, then show how the combo builds. Use my recordings and finish on the score screen.

### Requirements

- Python 3.11+, Pillow and NumPy. Install the Python packages in your active environment with `python3 -m pip install Pillow numpy`.
- FFmpeg and ffprobe on PATH, with H.264 (libx264) and AAC encoding. Use system fonts on macOS or install DejaVu fonts on Linux.
- For offline speech, use eSpeak NG, eSpeak or macOS `say`. You can also supply WAV files. No API key is needed for local rendering.
- For fresh captures, give the agent access to the product and the relevant browser, game or screen recording tools.

## Try one scene

From the repository root, in Bash, point `CAPTURE` at a real 16:9 screenshot. The example narration describes a sample trail app. Change it to match your screenshot. This example runs offline.

```bash
CAPTURE="/path/to/your/screenshot.png"
S="$PWD/walkthrough"
P="$(mktemp -d "${TMPDIR:-/tmp}/walkthrough-XXXXXXXX")"
mkdir -p "$P/chapters/01-start"
cp "$CAPTURE" "$P/chapters/01-start/screen.png"
cp "$S/assets/brand.example.json" "$P/brand.json"
echo '{"chapters":{"01-start":"Getting started"}}' > "$P/outline.json"
cat > "$P/chapters/01-start/scenes.json" <<'JSON'
[{"id":"C1","title":"Your first trail","narration":"Here is my saved trail. I can open it to see the route.","clips":[{"path":"screen.png"}]}]
JSON
python3 "$S/scripts/merge_chapters.py" --project "$P"
python3 "$S/scripts/synth_voice.py" --project "$P"
python3 "$S/scripts/compose_demo.py" --project "$P" --validate-only
python3 "$S/scripts/compose_demo.py" --project "$P" --resume
python3 "$S/scripts/finish.py" --project "$P" --no-splash --music-level 0
bash "$S/scripts/qc.sh" "$P" "$P/trail-notes-walkthrough.mp4"
echo "Video and SRT are in $P"
```

Copy the MP4 and SRT out of the temporary folder before cleanup. The intermediate files let you revise one scene without recording everything again.

## Customize the edit

| Goal | How |
|---|---|
| Record chapters | Follow the [capture brief](references/capture-brief.example.md) and merge the chapter folders with `merge_chapters.py`. |
| Use recorded speech | Run `synth_voice.py --project "$P" --source-dir "$WAV_DIR"` with one WAV per narrated scene, such as `C1.wav`. |
| Add an on-camera host | Include presenter entries in the outline. Supply matching full-motion MP4s in `talkinghead/` and run `bash "$S/scripts/make_presenters.sh" "$P"`. |
| Add a cinematic opener | Set the logo and credits in `brand.json`, run `make_splash.py --project "$P"` and omit `--no-splash` when finishing. |
| Add a music bed | Use `make_music.py --project "$P" --source "$TRACK"` and finish with `--music-level 0.2`. Generating music via Replicate is optional, requires your own token and can incur charges. |
| Check a change | Run the compositor with `--validate-only`, then `--resume`, finish and run QC again. |

Use Python 3 for the Python scripts in [scripts](scripts). See [SKILL.md](SKILL.md) for the full workflow. Inspect the narration and footage before sharing. Disclose synthetic presenters, simulated data, scripted controls and edits where relevant.

### Optional voice and presenter adapters

A custom speech command receives a UTF-8 script path, a destination WAV and optionally a voice name. A presenter command receives the narration WAV, the portrait, a text direction file and an MP4 destination. For example, if you have local tools with these interfaces:

```bash
python3 "$S/scripts/synth_voice.py" --project "$P" \
  --command 'my-tts --input {text_file} --output {output}'
bash "$S/scripts/make_presenters.sh" "$P" "$P/presenter.png" \
  --command 'my-avatar --audio {audio} --image {portrait} --prompt {prompt_file} --out {output}'
```

The example programs are placeholders for your own tools. The scripts pass arguments directly without a shell. Keep credentials out of command strings. Use only voices, portraits and music you have permission to use. Check costs and data sharing before invoking a hosted provider.
