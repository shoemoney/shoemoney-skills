#!/usr/bin/env python3
"""Split a round's reviewer verdicts into one findings file per chapter plus a cross-chapter file.
Usage: split_findings.py ROUND CHAPTER_COUNT   (run in the folder that holds round-N-or-*.json)"""
import collections, glob, json, os, sys
R, N = sys.argv[1], int(sys.argv[2])
os.makedirs(f"round-{R}-findings", exist_ok=True)
per, cross = collections.defaultdict(list), []
for f in sorted(glob.glob(f"round-{R}-or-*.json")):
    who = f.split("or-")[1].split(".json")[0]; d = json.load(open(f))
    def ch(x):  # low-cost readers sometimes return a string, a list or "Chapter 7" where a number belongs
        import re
        m = re.search(r"\d+", str(x.get("chapter", 0)))
        return int(m.group(0)) if m else 0
    good = lambda k: [x for x in (d.get(k) or []) if isinstance(x, dict)]
    for x in good("findings"):
        if "problem" not in x: continue
        per[ch(x)].append(f"- **{who}** on \"{x.get('passage','')}\": {x['problem']}\n  Suggested fix: {x.get('fix','')}")
    for x in good("flat_spots"): per[ch(x)].append(f"- **{who}** (flat spot): {x.get('why')}")
    for x in good("merge_or_drop"): cross.append(f"- **{who}** merge or drop {x.get('chapters')}: {x.get('why')}")
    for x in good("told_twice"): cross.append(f"- **{who}** told twice in {x.get('chapters')}, keep in {x.get('keep_in')}: {x.get('what')}")
    for x in (d.get("what_would_make_it_a_10") or []): cross.append(f"- **{who}** what would make it a 10: {x}")
    cross.append(f"- **{who}** scores: {d.get('scores') or {'readability': d.get('readability'), 'substance': d.get('substance')}}. Summary: {d.get('summary')}")
for n in range(0, N + 1):
    open(f"round-{R}-findings/{n:02d}.md", "w").write(f"# Round {R} reader findings, chapter {n}" + (" (front matter)" if n == 0 else "") + "\n\n" + ("\n".join(per.get(n, [])) or "No local findings this round.") + "\n")
open(f"round-{R}-cross.md", "w").write(f"# Round {R}: what the readers found between chapters\n\n" + "\n".join(cross) + "\n")
print(sum(len(v) for v in per.values()), "chapter findings,", len(cross), "cross-chapter lines")
