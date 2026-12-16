#!/usr/bin/env python3
"""Remove merged chapters, renumber the rest, and rewrite every "Chapter NN" pointer.

Usage: renumber.py <removed:absorber,...>   e.g. 4:1,6:7
Run once, from the repo root, on a clean tree. Needs build/chapters.json (a list of
{"n", "title", "target", ...}). Front matter files (00-*) are NOT remapped: fix their chapter
numbers by hand afterwards, and regenerate the contents page from chapters.json.
"""
import glob, json, os, re, subprocess, sys

absorb = {int(a): int(b) for a, b in (x.split(":") for x in sys.argv[1].split(","))}
chapters = json.load(open("build/chapters.json"))
keep = [c for c in chapters if c["n"] not in absorb]
newnum = {c["n"]: i + 1 for i, c in enumerate(keep)}
for old, into in absorb.items():
    newnum[old] = newnum[into]

def remap(text):
    # one pass: "Chapter 7", "Chapters 14, 45 and 48", "Chapters 5 to 8"
    def lst(m):
        return re.sub(r"\d+", lambda d: str(newnum.get(int(d.group(0)), int(d.group(0)))), m.group(0))
    return re.sub(r"Chapters? \d+(?:(?:, | and | to | or |, and )\d+)*", lst, text)

files = {int(os.path.basename(f)[:2]): f for f in glob.glob("manuscript/[0-9][0-9]-*.md")}
files.pop(0, None)
for old in absorb:
    subprocess.run(["git", "rm", "-q", files[old]], check=True)
    r = f"receipts/{old:02d}.md"
    into = f"receipts/{absorb[old]:02d}.md"
    if os.path.exists(r) and os.path.exists(into):
        open(into, "a").write("\n\n" + open(r).read().replace("# Receipts:", "## Carried from:"))
        subprocess.run(["git", "rm", "-q", "-f", r], check=True)
# two passes through temp names so no file overwrites another
moves = []
for c in keep:
    old, new = c["n"], newnum[c["n"]]
    text = remap(open(files[old]).read())
    lines = text.split("\n")
    title = re.sub(r"^# \d+\.\s*", "", lines[0])
    lines[0] = f"# {new}. {title}"
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    target = f"manuscript/{new:02d}-{slug}.md"
    open(files[old], "w").write("\n".join(lines))
    moves.append((files[old], target, f"receipts/{old:02d}.md", f"receipts/{new:02d}.md"))
    c["n"], c["title"], c["target"] = new, title, target
for a, b, ra, rb in moves:
    subprocess.run(["git", "mv", a, a + ".tmp"], check=True)
    if os.path.exists(ra): subprocess.run(["git", "mv", ra, ra + ".tmp"], check=True)
for a, b, ra, rb in moves:
    subprocess.run(["git", "mv", a + ".tmp", b], check=True)
    if os.path.exists(ra + ".tmp"):
        subprocess.run(["git", "mv", ra + ".tmp", rb], check=True)
        t = open(rb).read().split("\n")
        t[0] = "# Receipts: " + open(b).readline().lstrip("# ").strip()
        open(rb, "w").write(remap("\n".join(t)))
json.dump(keep, open("build/chapters.json", "w"), indent=1, ensure_ascii=False)
print(len(keep), "chapters;", {o: newnum[o] for o in sorted(newnum)})
