"""Offline v1 content checks. Structure, not truth or pronunciation."""
from pathlib import Path
import json, re, sys, math
import episode

ROOT=Path(__file__).resolve().parents[1]
def j(p):return json.loads((ROOT/p).read_text(encoding="utf-8"))
def require(c,m):
    if not c:raise ValueError(m)

def main():
    m=j("episode_catalog.json")
    entries=[]
    for s in m["seasons"]:
        cards=j(f"seasons/{s['id']}/episode_cards.json")
        require([x["id"] for x in cards]==s["episodes"],f"season {s['id']}")
        entries.extend(cards)
    ids=[x["id"] for x in entries]
    require(ids==[f"EP{i:03}" for i in range(1,len(ids)+1)],"IDs non-sequential")
    require(ids==[x["id"] for x in m["episodes"]],"catalog mismatch")
    required="id season working_title youtube_title period question synopsis poe1_locator poe2_locator_or_limit target_minutes target_words planned_editorial_audio_blocks potential_shorts_min potential_shorts_max short_candidate planned_visual_shots_25s production_difficulty research_entry_points previous next link_to_previous link_to_next".split()
    totals=m["totals"]
    for index,e in enumerate(entries):
        require(all(k in e for k in required),f"{e['id']} fields")
        require(e["youtube_title"]==m["episodes"][index]["youtube_title"], e["id"]+" title mismatch")
        require(e["previous"]==(ids[index-1] if index else None),e["id"]+" prev")
        require(e["next"]==(ids[index+1] if index<len(ids)-1 else None),e["id"]+" next")
        require(e["target_words"]==120*e["target_minutes"],e["id"]+" word budget")
        require(8<=e["target_minutes"]<=60,e["id"]+" duration")
        require(all(u.startswith("https://") for u in e["research_entry_points"]),e["id"]+" sources")
    for k in ("target_minutes","target_words","planned_editorial_audio_blocks","potential_shorts_min","potential_shorts_max","planned_visual_shots_25s"):
        require(sum(e[k] for e in entries)==totals[k],f"sum {k}")
    require(len(entries)==totals["episodes"] and len(m["seasons"])==totals["seasons"],"catalog totals")
    r=j("research/canon_registry.json")
    sids={s["id"] for s in r["sources"]}
    fids={f["id"] for f in r["facts"]}
    require(len(sids)==len(r["sources"]) and len(fids)==len(r["facts"]),"duplicate registry IDs")
    for s in r["sources"]:
        require(s["url"].startswith("https://") and s["locator"],"source missing locator/url")
    for f in r["facts"]:
        require(f["status"] in r["status_labels"] and bool(f["sources"]) and set(f["sources"])<=sids and bool(f["locator"]),"fact "+f["id"])
    p=ROOT/"seasons/S01/EP004"
    script=(p/"script.md").read_text()
    claimsets=re.findall(r"<!--\s*CLAIMS:\s*([^>]+?)\s*-->",script)
    claims={w for x in claimsets for w in x.split()}
    alias=r["episode_evidence_aliases"]["EP004"]
    require(claims<=set(alias) and set(alias)=={f"P{i:02}" for i in range(1,22)},"pilot claims")
    require(all(v and set(v)<=fids for v in alias.values()),"pilot crosswalk")
    sources=(p/"sources.md").read_text()
    require(all(re.search(r"\b"+x+r"\b",sources) for x in alias),"missing evidence card")
    glossary=j("terminology/glossary.json")
    require(len({x["id"] for x in glossary["entries"]})==len(glossary["entries"]),"glossary duplicate")
    for e in glossary["entries"]:
        require(e["source"] in glossary["sources"] and e["tts_trial"] and e["example"],"glossary entry")
    marked=(p/"narration.txt").read_text()
    bare=episode.strip_marks(marked)
    forms=j("seasons/S01/EP004/reading_forms.json")
    for form,reading in forms.items():
        count=len(re.findall(r"(?<!\w)"+re.escape(form)+r"(?!\w)",bare))
        hits=len(re.findall(r"(?<!\w)"+re.escape(reading)+r"(?![\w\u0301])",marked))
        require(count==hits,"pronunciation variant "+form)
    files,a=episode.build(p)
    for path,content in files.items():
        require((p/path).read_text()==content,"stale export "+path)
    require(len(list(ROOT.glob("seasons/*/EP*/script.md")))==1,"only one pilot allowed")
    # Local Markdown links within the project. Voice Rules live one directory above.
    missing=[]
    link_count=0
    for path in ROOT.rglob("*.md"):
        for link in re.findall(r"\]\(([^)]+)\)",path.read_text()):
            if "://" in link or link.startswith("#") or link.startswith("mailto:"):continue
            rel=link.split("#")[0]
            if not rel:continue
            target=(path.parent/rel).resolve()
            if ROOT in target.parents or target==ROOT:
                link_count+=1
                if not target.exists():missing.append((str(path.relative_to(ROOT)),rel))
    require(not missing,"local broken links "+str(missing))
    print(json.dumps({"episodes":len(entries),"seasons":len(m["seasons"]),"fields_per_card":len(required),
          "canon_facts":len(fids),"canon_sources":len(sids),"pilot_claim_groups":len(claimsets),"pilot_aliases":len(alias),
          "glossary_entries":len(glossary["entries"]),"pilot_reading_forms":len(forms),
          "verified_local_links":link_count,"pilot":a["totals"]},ensure_ascii=False,indent=2))

if __name__=="__main__":
    try:main()
    except (ValueError,KeyError,OSError,TypeError) as e:
        print("FAIL",e,file=sys.stderr);sys.exit(1)
