# Capture one walkthrough chapter

Work on **{{product}}**, chapter **{{chapter}}**, in **{{project}}/chapters/{{chapter}}/**. Use the assigned test account, local data folder and port. Read the product's start instructions. Treat the application repository as read-only. Close only the processes you start.

## Coverage

1. List each assigned feature and the result a viewer should see. Use demo data and a disposable browser profile. Cookies can cross ports in the same profile.
2. Use the real app at 1440×810 or another 16:9 size. Capture the initial state, the action and its result. For motion, record video. For sound, save the real audio separately. For games, record a continuous run and check outcomes against the event log.
3. Keep personal information, credentials and unrelated tabs out of frame. Use test mode for purchases, email and publishing. Stay within authorized limits. If a feature cannot be exercised, record why in `not_shown.md`.
4. Check each clip at viewing size. Use the control's actual label. Measure a target rectangle by dividing x and width by viewport width and y and height by viewport height. Verify the control stays there while the callout is visible.

## Hand back

Save one JSON array as `scenes.json`. Each ID must be unique across chapters. Media paths are relative to this chapter. A clip starts at `at` seconds or `at_fraction` of the narration. Use one of the two.

```json
[
  {
    "id": "C1-01",
    "feature": "Save a trail",
    "title": "Save a trail",
    "labels": ["Name", "Save"],
    "facts": ["Ridge Loop appears in the saved list"],
    "suggested_narration": "I name the trail Ridge Loop and choose Save. There it is in my list.",
    "clips": [
      {"path": "name.png", "at_fraction": 0},
      {"path": "save.mp4", "at_fraction": 0.35, "source_start": 0.2}
    ],
    "callouts": [
      {"label": "Save", "start_fraction": 0.1, "end_fraction": 0.32, "target_rect": [0.71, 0.76, 0.12, 0.06]}
    ]
  }
]
```

For an audible result, add `"result_audio": "sample.wav"`, `"result_audio_seconds": 8` and `"result_caption": "Listen to the exported sample."` to that scene. The merger adds a separate result scene with an R suffix and reuses the last clip. Reserve that ID. Watch the capture against the narration, then report what worked, gaps and actual spend.
