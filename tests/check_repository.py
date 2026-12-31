"""Offline portable skill/navigation and dictionary contract checks."""
import csv
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit, unquote

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"(?<!!)\[[^\]\n]+\]\(([^)\s]+)\)")
VOWELS = set("аеёиоуыэюяАЕЁИОУЫЭЮЯ")
ACUTE = "\u0301"

def main():
    required = ["AGENTS.md", "START_HERE.md", "README.md", "AI_VOICE_RULES.md",
                "pronunciation.tsv", "generation-settings.md", "episodes/README.md"]
    for p in required:
        assert (ROOT/p).is_file(), p
    links = 0
    for p in ROOT.rglob("*.md"):
        if ".git" in p.parts:
            continue
        s = re.sub(r"(?ms)^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?^ {0,3}\1[ \t]*$", "", p.read_text(encoding="utf-8"))
        for href in LINK.findall(s):
            url = urlsplit(href)
            if url.scheme or url.netloc:
                continue
            target = (p.parent / unquote(url.path)).resolve() if url.path else p.resolve()
            assert ROOT in (target, *target.parents) and target.exists(), (p, href)
            links += 1
    skills = {p.parent.name: p for p in (ROOT/"skills").glob("*/SKILL.md")}
    assert set(skills) == {"ruaccent", "silero-stress", "rutranscript"}
    catalog = (ROOT/"skills/README.md").read_text(encoding="utf-8")
    assert set(re.findall(r"\]\(([^()/#]+)/SKILL\.md\)", catalog)) == set(skills)
    for n, p in skills.items():
        front = p.read_text(encoding="utf-8").split("---", 2)[1]
        assert re.search(r"^name: "+re.escape(n)+r"$", front, re.M)
        assert re.search(r"^description: .+", front, re.M)
        assert re.search(r'^  version: "1\.0\.0"$', front, re.M)
    seen = set()
    with (ROOT/"pronunciation.tsv").open(encoding="utf-8", newline="") as f:
        rows = csv.DictReader(f, delimiter="\t")
        assert rows.fieldnames == ["form", "reading", "context", "source", "status"]
        for row in rows:
            assert all(row.values()) and None not in row, row
            key = (row["form"], row["context"])
            assert key not in seen, key
            seen.add(key)
            r = unicodedata.normalize("NFC", row["reading"])
            assert r.replace(ACUTE, "") == unicodedata.normalize("NFC",row["form"]), row
            assert all(i > 0 and r[i-1] in VOWELS for i,c in enumerate(r) if c == ACUTE), row
            assert row["status"] in {"confirmed", "working", "rejected"}, row
            assert urlsplit(row["source"]).scheme == "https", row
    assert seen
    print(f"PASS: {links} local Markdown links, {len(skills)} Skills, {len(seen)} dictionary rows")

if __name__ == "__main__":
    main()
