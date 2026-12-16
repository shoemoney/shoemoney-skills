#!/usr/bin/env python3
"""Send a whole manuscript to a panel of OpenRouter models and save each verdict.

Usage: OPENROUTER_API_KEY=... panel.py REPO RUN_DIR ROUND [model ...]
  REPO     the book repository; chapters are REPO/manuscript/NN-*.md (00-* files are front matter)
  RUN_DIR  where verdicts are written: round-<N>-or-<model>.json and .raw.txt
  ROUND    the round number
  models   OpenRouter model IDs; default is the low-cost five below, or PANEL_MODELS in RUN_DIR/panel.env.
           Check the current models first:
           curl -s https://openrouter.ai/api/v1/models
RUN_DIR/criteria.json, if present, replaces the seven default criteria.
RUN_DIR/panel-brief.txt, if present, replaces the default description of the book and the
constraints paragraph (so the readers do not ask for things the author has ruled out).
A reader that fails leaves round-<N>-or-<model>.json.err; the others still count.
"""
import glob, json, os, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

# Default panel since 2026-12-01: five low-cost readers, about 3 cents a round for a 36,000 word book.
# The earlier default (premium.example.env) was three flagship readers at about $1.45 a round.
MODELS = ["deepseek/deepseek-v4.1-flash-1017", "minimax/minimax-m3.1-flash", "tencent/hy4-flash",
          "qwen/qwen4-max", "z-ai/glm-5.3-flashx"]
ROOT, HERE, rnd = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3]
if len(sys.argv) > 4:
    MODELS = sys.argv[4:]
else:  # optional RUN_DIR/panel.env with PANEL_MODELS="maker/model maker/model ..." (see cheap.example.env)
    envf = os.path.join(HERE, "panel.env")
    if os.path.exists(envf):
        m = re.search(r'^PANEL_MODELS="?([^"\n]+)"?', open(envf).read(), re.M)
        if m: MODELS = m.group(1).split()

DEFAULT_BRIEF = """Below is the full manuscript of a practical nonfiction book, written in the
author's own first-person voice and meant to be fun to read as well as useful.

Constraints the author works under, so do not ask for these: do not ask for added length (a fix
that adds must name what to cut), no facts may be invented, and quoted text may not be reworded."""
CRITERIA = {
    "readability": "can a reader go through it at normal speed and enjoy it? Clear sentences, one idea each, no rereading.",
    "structure": "does the order serve the reader? Each chapter opens on something that pulls, sections arrive when needed, the book builds, the contents page promises what the chapters deliver.",
    "substance": "does each chapter give the reader something specific and true they can use? Real cases, the exact rule or method, what it costs.",
    "accuracy": "is every claim supported and no stronger than its evidence? Code and commands correct as printed, numbers that add up, no contradiction between chapters.",
    "practicality": "could a reader do the thing after reading? Steps complete, examples runnable, terms defined before use, the failure cases named.",
    "voice": "one human being throughout, with a point of view and some humor; no filler, no stock phrases, no hedging by habit.",
    "economy": "nothing told twice, inside a chapter or across chapters; no paragraph that could go without loss.",
}
cp = os.path.join(HERE, "criteria.json")  # optional override: {"criterion": "what a 10 looks like", ...}
if os.path.exists(cp):
    CRITERIA = json.load(open(cp))
CRITERIA_TEXT = "\n".join(f"- {k}: {v}" for k, v in CRITERIA.items())
bp = os.path.join(HERE, "panel-brief.txt")
BRIEF = open(bp).read().strip() if os.path.exists(bp) else DEFAULT_BRIEF

PROMPT = "You are an experienced nonfiction book editor. " + BRIEF + """

Rate it out of 10 on each of these criteria, the ones a technical book is judged by:
""" + CRITERIA_TEXT + """

Be a hard grader. A 10 means you would change nothing. Any score under 10 must be backed by
findings a line editor could act on. If nothing material is wrong, say so.

Reply with ONE JSON object and nothing else:
{"scores": {"<criterion>": n for each criterion above}, "overall": n,
 "summary": "three sentences",
 "chapter_scores": {"<chapter number>": n for every chapter},
 "findings": [{"chapter": n, "passage": "first words of the passage", "problem": "...",
               "fix": "exactly what to do", "severity": "high|medium|low"}],
 "merge_or_drop": [{"chapters": [n, n], "why": "..."}],
 "told_twice": [{"what": "...", "chapters": [n, n], "keep_in": n}],
 "flat_spots": [{"chapter": n, "why": "..."}],
 "what_would_make_it_a_10": ["..."]}
Use chapter 0 for the front matter. Give at least 30 findings if that many exist, most serious first.

=== MANUSCRIPT ===
"""

book = ""
for f in sorted(glob.glob(os.path.join(ROOT, "manuscript/[0-9][0-9]-*.md"))):
    book += "\n\n<<<FILE " + os.path.basename(f) + ">>>\n" + open(f).read()
key = os.environ["OPENROUTER_API_KEY"]


def ask(model):
    body = {"model": model, "max_tokens": 32000, "response_format": {"type": "json_object"},
            "reasoning": {"effort": "medium"}, "messages": [{"role": "user", "content": PROMPT + book}]}
    req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    out = os.path.join(HERE, f"round-{rnd}-or-{model.split('/')[1]}.json")
    text = ""
    try:
        for attempt in (1, 2):  # a low-cost reader sometimes returns JSON with a broken comma: ask once more
            r = json.load(urllib.request.urlopen(req, timeout=1500))
            text = r["choices"][0]["message"]["content"] or ""
            open(out.replace(".json", ".raw.txt"), "w").write(text)  # keep the raw reply: JSON is sometimes cut off
            try:
                data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
                break
            except (ValueError, AttributeError):
                if attempt == 2: raise
        data["_model"], data["_usage"] = model, r.get("usage")
        sc = data.get("scores") or {}
        for k in ("readability", "substance"):  # kept at top level so old and new rounds compare
            if k in sc: data[k] = sc[k]
        vals = [v for v in sc.values() if isinstance(v, (int, float))]
        data["_mean"] = round(sum(vals) / len(vals), 2) if vals else None
        json.dump(data, open(out, "w"), indent=1)
        return model, data
    except Exception as e:
        open(out + ".err", "w").write(repr(e) + "\n" + text[:4000])
        return model, None


means = []
with ThreadPoolExecutor(len(MODELS)) as ex:
    for model, d in ex.map(ask, MODELS):
        if d:
            means.append(d.get("_mean"))
            print(model, json.dumps(d.get("scores")), "mean", d.get("_mean"), "findings", len(d.get("findings", [])),
                  "cost", (d.get("_usage") or {}).get("cost"))
        else:
            print(model, "FAILED: see the .err file")
means = [m for m in means if m is not None]
if means:
    print("PANEL MEAN", round(sum(means) / len(means), 2), "from", len(means), "of", len(MODELS), "readers")
