"""Offline deterministic export for one lore episode; no network or TTS."""
from __future__ import annotations
import argparse, hashlib, json, math, re, sys, unicodedata
from pathlib import Path

WORD = re.compile(r"[^\W\d_]+(?:[\-‑’'][^\W\d_]+)*", re.UNICODE)
AUDIO = re.compile(r"<!--\s*AUDIO:\s*(EP\d{3}-A\d{3})\s*-->")
COMMENT = re.compile(r"<!--.*?-->", re.S)
ACUTE = "\u0301"
VOWEL = "[АЕЁИОУЫЭЮЯаеёиоуыэюя]"
WPM = 125
PARAGRAPH_PAUSE = 1.0
REQUIRED_SHORT = ("id", "title", "audio_id", "first_sentence", "last_sentence",
                  "game_connection", "vertical_visual", "appeal", "description", "subtitles")


def words(s):
    return len(WORD.findall(s.replace(ACUTE, "")))


def normalize(s):
    return unicodedata.normalize("NFC", s).strip()


def strip_marks(s):
    s = normalize(s)
    if re.search("(?<!"+VOWEL+")"+ACUTE, s):
        raise ValueError("acute not on Russian vowel")
    return s.replace(ACUTE, "")


def norm_text(s):
    return normalize(s).replace("\r\n", "\n")


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def stats(s):
    n = words(s)
    chars = len(s)
    pauses = len(s.split("\n\n")) if s else 0
    return {"words": n, "characters": chars,
            "text_tokens_est_min": math.ceil(chars/4), "text_tokens_est_max": math.ceil(chars/2.5),
            "seconds_est": round(n*60/WPM + pauses*PARAGRAPH_PAUSE, 2),
            "seconds_est_range": [round(n*60/140 + pauses*PARAGRAPH_PAUSE, 2), round(n*60/105 + pauses*PARAGRAPH_PAUSE, 2)]}


def script_blocks(s, ep):
    parts = AUDIO.split(s)
    if len(parts) < 3:
        raise ValueError("no AUDIO markers")
    blocks = {}
    for a, b in zip(parts[1::2], parts[2::2]):
        if a != f"{ep}-A{len(blocks)+1:03}":
            raise ValueError(f"non-sequential/duplicate audio ID {a}")
        b = normalize(COMMENT.sub("", b))
        b = re.sub(r"\n[ \t]*\n(?:[ \t]*\n)*", "\n\n", b)
        if not b or re.search(r"(?m)^\s*(?:#|\||[-*]\s|[0-9]+[.)])|https?://|\[[^\]]+\]\(", b):
            raise ValueError(f"editorial markup in narrative {a}")
        if re.search(r"\d", b):
            raise ValueError(f"numbers not written as words in {a}")
        if b[-1] not in '.!?…»':
            raise ValueError(f"unfinished block {a}")
        blocks[a] = b
    return blocks


def split_sentences(s):
    # Split at end punctuation with optional closing quotation; do not split
    # between abbreviation/number punctuation (script requires numbers spelled).
    return re.split(r'(?<=[.!?…])(?:[ \t]+|\n+)|(?<=[.!?…][»”])(?:[ \t]+|\n+)', s)


def takes(s, aid):
    # Preserve verbatim spaces and paragraphs by slicing original; combine
    # complete sentences up to ~50 words (~25s), no forced mid-sentence cut.
    bounds = [m.end() for m in re.finditer(r'[.!?…][»”]?(?=\s|$)', s)]
    if not bounds or bounds[-1] != len(s):
        bounds.append(len(s))
    result, start, prev = [], 0, 0
    for end in bounds:
        count = words(s[start:end])
        if count > 50 and prev > start:
            result.append(s[start:prev].strip())
            start = prev
        if words(s[start:end]) >= 50:
            result.append(s[start:end].strip())
            start = end
        prev = end
    if start < len(s):
        tail = s[start:].strip()
        if tail:
            if result and words(tail) < 20 and words(result[-1]) + words(tail) <= 50:
                result[-1] += " " + tail
            else:
                result.append(tail)
    offset = 0.0
    records = []
    # Match verbatim normalized text against original for paragraph time.
    canonical = re.sub(r"\s+", " ", s)
    para_word_ends = []
    total = 0
    for paragraph in s.split("\n\n"):
        total += words(paragraph)
        para_word_ends.append(total)
    cumulative = 0
    for i, part in enumerate(result, 1):
        d = stats(part)
        prior = cumulative
        cumulative += d["words"]
        pauses = sum(prior < x <= cumulative for x in para_word_ends)
        d["seconds_est"] = round(d["words"]*60/WPM + pauses*PARAGRAPH_PAUSE, 2)
        d["seconds_est_range"] = [round(d["words"]*60/x + pauses*PARAGRAPH_PAUSE,2) for x in (140,105)]
        records.append({"id": f"{aid}-T{i:03}", **d, "start_seconds_est": offset,
                        "sha256_utf8_no_final_lf": sha(part),
                        "first_sentence": split_sentences(part)[0],
                        "last_sentence": split_sentences(part)[-1],
                        "planned_length_exception": not 15 <= d["seconds_est"] <= 25,
                        "actual_seconds": None, "status": "not_generated"})
        offset = round(offset + d["seconds_est"], 2)
    if words(" ".join(result)) != words(s) or re.sub(r"\s+", " ", " ".join(result)) != re.sub(r"\s+", " ", s):
        raise ValueError("take division lost/changed text")
    return records, result


def locate_short(s, first, last):
    # Literal phrase anchoring, require unique unambiguous ordered selection.
    hay = re.sub(r"\s+", " ", s)
    a, b = (re.sub(r"\s+", " ", x.strip()) for x in (first, last))
    if not a or not b or hay.count(a) != 1 or hay.count(b) != 1:
        raise ValueError("short anchors absent/ambiguous")
    start = hay.index(a)
    end = hay.index(b) + len(b)
    if end < start + len(a):
        raise ValueError("short anchors reversed")
    if start and not re.search(r'[.!?…][»”]?\s+$', hay[:start]):
        raise ValueError("Short begins inside sentence")
    if b[-1] not in ".!?…»":
        raise ValueError("Short ends inside sentence")
    n_start, n_end = words(hay[:start]), words(hay[:end])
    para_word_ends = []
    cumulative = 0
    for paragraph in s.split("\n\n"):
        cumulative += words(paragraph)
        para_word_ends.append(cumulative)
    st = n_start*60/WPM + sum(x <= n_start for x in para_word_ends)*PARAGRAPH_PAUSE
    en = n_end*60/WPM + sum(x <= n_end for x in para_word_ends)*PARAGRAPH_PAUSE
    return st, en, hay[start:end]


def build(ep_dir):
    ep = ep_dir.name
    script = (ep_dir/"script.md").read_text(encoding="utf-8")
    blocks = script_blocks(script, ep)
    clean = "\n\n".join(blocks.values())
    marked = norm_text((ep_dir/"narration.txt").read_text(encoding="utf-8"))
    if strip_marks(marked) != clean:
        raise ValueError("narration differs from clean script after removing acute")
    # Map clean-codepoint ranges to marked ranges exactly; UTF-8 no newline.
    mblocks, pos = {}, 0
    for key, val in blocks.items():
        start, count = pos, 0
        while count < len(val):
            if pos >= len(marked):
                raise ValueError("narration truncated")
            if marked[pos] != ACUTE:
                count += 1
            pos += 1
        while pos < len(marked) and marked[pos] == ACUTE:
            pos += 1
        mblocks[key] = marked[start:pos]
        if strip_marks(mblocks[key]) != val:
            raise ValueError("block mapping changed text")
        if key != list(blocks)[-1]:
            if marked[pos:pos+2] != "\n\n":
                raise ValueError("boundary mismatch")
            pos += 2
    if pos != len(marked):
        raise ValueError("extra material in narration")
    items, files, offsets, elapsed = [], {}, {}, 0.0
    for aid, val in mblocks.items():
        ds = stats(val)
        takes_meta, take_texts = takes(val, aid)
        offsets[aid] = elapsed
        items.append({"id": aid, **ds, "start_seconds_est": elapsed,
                      "end_seconds_est": round(elapsed + ds["seconds_est"],2),
                      "sha256_utf8_no_final_lf": sha(val), "takes": takes_meta,
                      "status": "not_generated", "actual_seconds": None})
        files[f"audio_segments/{aid}.txt"] = val+"\n"
        for rec, tt in zip(takes_meta, take_texts):
            files[f"audio_takes/{rec['id']}.txt"] = tt+"\n"
        elapsed = round(elapsed + ds["seconds_est"], 2)
    short_file = ep_dir/"shorts.json"
    data = json.loads(short_file.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError("shorts must be nonempty list")
    shorts = []
    for ix, sh in enumerate(data, 1):
        if any(not sh.get(k) for k in REQUIRED_SHORT):
            raise ValueError(f"missing Short fields {sh.get('id')}")
        if sh["id"] != f"{ep}-SH{ix:02}" or sh["audio_id"] not in blocks:
            raise ValueError("invalid/duplicate short ID or audio ID")
        aid = sh["audio_id"]
        st, en, excerpt = locate_short(blocks[aid], sh["first_sentence"], sh["last_sentence"])
        dur = en-st
        if not 45 <= dur <= 65:
            raise ValueError(f"{sh['id']} planned duration {dur} outside 45–65s")
        for key in ("measured_start_seconds", "measured_end_seconds"):
            if sh.get(key) is not None:
                raise ValueError("measured timings require separate acceptance; do not overwrite")
        shorts.append({**sh, "estimated_start_seconds": round(offsets[aid]+st,2),
                       "estimated_end_seconds": round(offsets[aid]+en,2),
                       "estimated_duration_seconds": round(dur,2), "words": words(excerpt),
                       "measured_start_seconds": None, "measured_end_seconds": None})
    manifest = {"episode": ep,"version": 1, "status":"text_only",
                "script_sha256_utf8_no_final_lf": sha(clean),"narration_sha256_utf8_no_final_lf": sha(marked),
                "speech_wpm_before_paragraph_pause": WPM, "paragraph_pause_seconds": PARAGRAPH_PAUSE, "effective_wpm": round(words(marked)*60/stats(marked)["seconds_est"], 2), "token_estimate_method":"chars/4 to chars/2.5; heuristic, not model billing",
                "totals": {**stats(marked),"blocks":len(items),"takes":sum(len(i["takes"]) for i in items),"shorts":len(shorts)},
                "blocks":items}
    def j(obj):
        return json.dumps(obj, ensure_ascii=False, indent=2)+"\n"
    files["audio_manifest.json"] = j(manifest)
    files["shorts.json"] = j(shorts)
    return files, manifest


def main():
    p = argparse.ArgumentParser()
    p.add_argument("episode", type=Path)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--export",action="store_true")
    g.add_argument("--check",action="store_true")
    a = p.parse_args()
    try:
        files, manifest = build(a.episode)
        if a.export:
            # refuse stale extra takes, don't delete existing files silently
            for dirname in ("audio_segments", "audio_takes"):
                existing = (a.episode/dirname)
                if existing.is_dir():
                    extras = [x for x in existing.glob("*.txt") if str(x.relative_to(a.episode)) not in files]
                    if extras:
                        raise ValueError("stale files require explicit cleanup: "+str(extras))
            for name, content in files.items():
                path = a.episode/name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
        else:
            for name, content in files.items():
                if (a.episode/name).read_text(encoding="utf-8") != content:
                    raise ValueError(f"stale export {name}")
            for dirname in ("audio_segments", "audio_takes"):
                if any(str(x.relative_to(a.episode)) not in files for x in (a.episode/dirname).glob("*.txt")):
                    raise ValueError("stale extra file")
        print(json.dumps(manifest["totals"],ensure_ascii=False))
    except (ValueError, OSError, KeyError, TypeError) as e:
        print(f"FAIL: {e}",file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
