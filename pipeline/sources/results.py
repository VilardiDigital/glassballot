"""Election night results for county commission and school board races.

Source: each county Supervisor of Elections' results page. Most counties use enr.electionsfl.org
(VR Systems), found by tools/probe_enr.py. A few (Pinellas) use Clarity Elections, which publishes a
summary file (json/sum.json); tools/probe_clarity.py finds those. Volusia uses Enhanced Voting (a public JSON file) and Broward
its own results page. All are listed in data/enr_ids.json. We record exactly what the page shows:
votes, percentages, precincts reporting, and whether the county calls the results unofficial or official.
We never call a winner ourselves before every precinct is counted.

    python -m pipeline.sources.results            # pull every county with a results page
"""
from __future__ import annotations

import html
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENR = "https://enr.electionsfl.org"


def _num(s: str) -> float:
    s = (s or "").replace(",", "").replace("%", "").strip()
    try:
        return float(s)
    except ValueError:
        return 0.0


PARTIES = r"REP|DEM|NPA|NOP|NON|LPF|GRE|GRN|IND|CPF|ECO|PSL|REF|AIP|FPP|JPF|PEO|SPF|WRI"


def _split_party(name: str, party):
    """Some results pages put the party in front of the name ("REP Walter Shea DeLoach"). Keep them apart."""
    m = re.match(rf"^({PARTIES})\s+(.+)$", name or "")
    if not m:
        return name, party
    tag = m.group(1)
    return m.group(2).strip(), party or (None if tag in ("NON", "NOP", "NPA") else tag)


OFFICIAL = re.compile(r"(?<!un)\bofficial (?:final |election )?results\b(?!\s+(?:will|to be|are expected|expected|pending))|\bresults are official\b", re.I)


def _status(head: str, page: str) -> str:
    """'official' only when the county's own banner says so: a heading, or the message box each county writes
    under its summary (id="BottomMessage", usually a <p>, not a heading). Any 'unofficial' there wins."""
    box = re.search(r'id="BottomMessage"[\s\S]*?</div>\s*</div>', page)
    text = head + " " + (re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", box.group(0)[18:]))) if box else "")
    if re.search(r"\bunofficial\b", text, re.I):
        return "unofficial"
    return "official" if OFFICIAL.search(text) else "unofficial"


def parse(page: str) -> dict:
    """Turn an enr.electionsfl.org Summary page into races."""
    head = " ".join(re.sub(r"<[^>]+>", " ", h) for h in re.findall(r"<h\d[^>]*>[\s\S]{0,200}?</h\d>", page))
    head = re.sub(r"\s+", " ", html.unescape(head))
    status = _status(head, page)
    m = re.search(r"Last Updated:?\s*([^|<]+?)(?:\s{2}|$)", head)
    races = []
    blocks = re.split(r'<div id="\d+" class="Race row">', page)[1:]
    for b in blocks:
        nm = re.search(r'<label>([^<]+)</label>\s*</label>', b) or re.search(r'class="row RaceName">[\s\S]*?<label>([^<]+)</label>', b)
        if not nm:
            continue
        rep = re.search(r'class="numPrecinctsReported">(\d+)</span>\s*/\s*<span[^>]*class="numPrecinctsParticipating">(\d+)', b)
        graph = b.split('class="row GraphicalResults"', 1)[-1]
        cands = []
        for cm in re.finditer(r'<div class="ChoiceColumn col-xs-4">\s*([^<]+?)\s*</div>(?:(?!ChoiceColumn)[\s\S])*?<div class="ResultsColumn notranslate col-xs-2">([\d.,]+)(?:%|&#37;)</div>\s*<div class="ResultsColumn notranslate col-xs-2"[^>]*>([\d,]+)</div>', graph):
            name = re.sub(r"\s+", " ", html.unescape(cm.group(1))).strip()
            pm = re.match(r"(.*?)\s*\((\w+)\)$", name)
            cands.append({"name": pm.group(1) if pm else name, "party": pm.group(2) if pm else None, "pct": _num(cm.group(2)), "votes": int(_num(cm.group(3)))})
        if not cands:
            # Nov 2026 layout: the totals live in the "DetailResults" table (one row per choice).
            table = (re.search(r'<table class="DetailResults"[\s\S]*?</table>', b) or [""])[0]
            for row in re.findall(r"<tr>\s*<td class=\"ChoiceColumn\">([\s\S]*?)</tr>", table):
                name = re.sub(r"\s+", " ", html.unescape(re.sub(r"<div[\s\S]*", "", row))).strip()
                tot = re.search(r'class="DetailResultsColumn notranslate TotalVotes">([\d,]+)<', row)
                pct = re.findall(r'class="DetailResultsColumn notranslate">([\d.]+)%<', row)
                if not name or not tot:
                    continue
                pm = re.match(r"(.*?)\s*\((\w+)\)$", name)
                party = pm.group(2) if pm else None
                cands.append({"name": pm.group(1) if pm else name, "party": None if party in ("NON", "NPA") and "School Board" in b[:3000] else party,
                              "pct": _num(pct[-1]) if pct else 0.0, "votes": int(_num(tot.group(1)))})
        races.append({"office": html.unescape(nm.group(1)).strip(), "reported": int(rep.group(1)) if rep else None,
                      "precincts": int(rep.group(2)) if rep else None, "candidates": cands})
    for r in races:
        for c in r["candidates"]:
            c["name"], c["party"] = _split_party(c["name"], c["party"])
    return {"status": status, "updated": m.group(1).strip() if m else None, "races": races}


def parse_clarity(summary: dict) -> dict:
    """Turn a Clarity Elections json/sum.json file into races. Clarity doesn't mark results official,
    so these stay 'unofficial' until the county certifies and we check the certified report."""
    races = []
    for c in summary.get("Contests", []):
        names, votes, pcts, parties = c.get("CH") or [], c.get("V") or [], c.get("PCT") or [], c.get("P") or []
        cands = []
        for i, n in enumerate(names):
            party = parties[i] if i < len(parties) else None
            name = re.sub(r"\s+", " ", n).strip()
            if party and name.upper().startswith(party.upper() + " "):
                name = name[len(party) + 1:].strip()  # Clarity puts the party in front of the name: "REP Brian Scott"
            cands.append({"name": name, "party": None if party in (None, "", "NON", "NPA") else party,
                          "pct": round(float(pcts[i]), 2) if i < len(pcts) and pcts[i] is not None else 0.0, "votes": int(votes[i]) if i < len(votes) else 0})
        races.append({"office": re.sub(r"\s+", " ", c.get("C", "")).strip(), "reported": c.get("PR"), "precincts": c.get("TP"), "candidates": cands})
    return {"status": "unofficial", "updated": None, "races": races}


def parse_enhanced(election: dict, data: dict) -> dict:
    """Turn an Enhanced Voting results site's public JSON (Volusia) into races. The county's own file says whether the results are official."""
    text = lambda names: next((n["text"] for n in names if n.get("languageId") == "en"), names[0]["text"] if names else "")
    heads = {g["id"]: text(g["groupHeading"]) for g in election.get("contestGroups", [])}
    races = []
    for b in data.get("ballotItems", []):
        office = re.sub(r"\s+", " ", text(b["name"])).strip()
        opts = b["summaryResults"]["ballotOptions"]
        total = sum(o["voteCount"] for o in opts)
        cands = []
        for o in opts:
            name, party = _split_party(re.sub(r"\s+", " ", text(o["name"])).strip(), (o.get("party") or {}).get("abbreviation"))
            cands.append({"name": name, "party": None if party in ("", "NON", "NOP", "NPA") else party,
                          "pct": round(100 * o["voteCount"] / total, 2) if total else 0.0, "votes": o["voteCount"]})
        st = b.get("reportingStatus") or {}
        race = {"office": office, "reported": st.get("reportingUnits"), "precincts": st.get("totalUnits"), "candidates": cands}
        # City and county charter questions are also called "Amendment 1": only the state's own group holds statewide ones.
        if b.get("contestType") == "BallotMeasure" and heads.get(b.get("contestGroupId")) not in ("State", "Judicial"):
            race["group"] = "measure"
        elif office.startswith("Chief Financial Office"):
            race["group"] = "statewide"
        races.append(race)
    return {"status": "official" if election.get("isOfficialResults") is True else "unofficial", "updated": None, "races": races}


def parse_broward(page: str) -> dict:
    """Turn Broward's own results page (results.browardvotes.gov) into races. It lists every contest twice: countywide totals,
    then one block per precinct. We read the totals, and count the precinct blocks to know how many precincts vote in each."""
    tally = re.search(r"\['reporting',(\d+)\],\['partial',(\d+)\],\['remaining',(\d+)\]", page)
    all_in = bool(tally) and int(tally.group(1)) > 0 and tally.group(2) == tally.group(3) == "0"
    per = {}
    for i in re.findall(r'id="pRL_\d+_(\d+)"', page):
        per[i] = per.get(i, 0) + 1
    cells = {}
    for i, n, kind, v in re.findall(r'<td data-race="(\d+)" data-contestant="(\d+)" data-(candidate|votes|percent)="true"[^>]*>([\s\S]*?)</td>', page):
        v = re.sub(r'<span[^>]*class="sr-only"[\s\S]*?</span>', "", v)
        cells.setdefault(i, {}).setdefault(int(n), {})[kind] = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", v))).strip()
    races = []
    for i, office in re.findall(r'id="raceHeading_(\d+)" class="sr-only">Contest: ([^<]+?), VOTE FOR \d+', page):
        office = re.sub(r"\s+", " ", html.unescape(office)).strip()
        cands = []
        for _, c in sorted(cells.get(i, {}).items()):
            name, party = _split_party(c["candidate"], None)
            cands.append({"name": name, "party": party, "pct": _num(c["percent"]), "votes": int(_num(c["votes"]))})
        race = {"office": office, "reported": per.get(i) if all_in else None, "precincts": per.get(i), "candidates": cands}
        if re.search(r", Question\b", office):
            race["group"] = "measure"
        races.append(race)
    box = re.search(r'id="lblOfficialResults"[^>]*>([^<]*)<', page)
    label = box.group(1) if box else ""
    official = bool(re.search(r"\bofficial\b", label, re.I)) and not re.search(r"unofficial", label, re.I)
    return {"status": "official" if official else "unofficial", "updated": None, "races": races}


def apply_recount(res: dict, recount: dict) -> dict:
    """A county that recounted one race may post the recount on its own page (Escambia). Its totals replace that race's first count."""
    new = {_key(r["office"]): r for r in recount["races"] if _key(r["office"]) and sum(c["votes"] for c in r["candidates"])}
    return {**res, "races": [new.get(_key(r["office"]), r) if _key(r["office"]) else r for r in res["races"]]}


NOT_LOCAL = re.compile(r"\b(city|town|village|referendum|millage|surtax|sales tax|ad valorem|amendment|amdt|resolution|charter|funding|expenses|"
                       r"agriculture|single member|question|retention|ballot|residency)\b|amdt", re.I)


def _key(office: str):
    """(kind, district) for a county commission or school board seat; None for anything else.
    Strict on purpose: a city council or a school tax question must never land on a county race."""
    o = re.sub(r"\s+", " ", office).strip()
    o = re.sub(r"\s*-\s*(single member|at large|at-large|countywide)\s*$", "", o, flags=re.I)  # "District 6 - Single Member" is a seat, not a question
    if NOT_LOCAL.search(o):
        return None
    if re.search(r"\b(board of county commissioners|county commissioner|county commission|county council)\b", o, re.I):
        kind = "bcc"
    elif re.search(r"\bschool board\b", o, re.I):
        kind = "sb"
    else:
        return None
    from ..bootstrap import district_of
    return (kind, district_of(o))


def _last(n: str) -> str:
    n = re.sub(r"\bO['\u2019]", "", n)  # O'Keefe is also listed as "O Keefe"
    w = re.sub(r'"[^"]*"|\([^)]*\)|\b(Jr|Sr|II|III|IV)\b\.?|[,.-]', " ", n).split()
    return w[-1].lower() if w else ""


def _match(name: str, ids: list, people: dict):
    """The person on our list a results row is about: same last name, and the same first name when two share a last name."""
    same = [i for i in ids if people.get(i) and _last(people[i]["name"]) == _last(name)]
    if len(same) > 1:
        words = set(re.findall(r"[a-z]+", name.lower())) - {_last(name)}
        same.sort(key=lambda i: -len(words & set(re.findall(r"[a-z]+", people[i]["name"].lower()))))
    return same[0] if same else None


def november_race(seed: dict, race: dict, rows: list, listed: list) -> None:
    """Automatic counties take "on the November ballot" from the candidate list, which stops saying so once the county marks
    people Elected or Defeated. A seat with votes in the county's Nov 3 results was on that ballot, whatever the list says now.
    Keep the people who were on it: anyone in the results, plus anyone the county listed as qualified just before the election
    (`listed`, data/nov_candidates_2026.json: write-ins have no row of their own). The rest lost the August primary."""
    race["onNovBallot"] = True
    race.pop("decided", None)
    people = {p["id"]: p for p in seed["people"]}
    ran = {c["person"] for c in rows if c["person"]}
    out = [i for i in race["people"] if i not in ran and i in people and people[i]["name"] not in listed
           and re.search(r"defeated|withdr", (people[i].get("finance") or {}).get("status", ""), re.I)]
    race["people"] = [i for i in race["people"] if i not in out]
    race["lostPrimary"] = [i for i in out if people[i].get("status") == "incumbent"]  # seat_winners() still needs to know they left
    elsewhere = {i for r in seed["races"] for i in r["people"]} | set(race["lostPrimary"])
    seed["people"] = [p for p in seed["people"] if p["id"] not in out or p["id"] in elsewhere]
    for i in race["lostPrimary"]:
        people[i].pop("race", None)


GROUPS = [
    ("statewide", "Statewide", r"^(united states senator|governor|attorney general|chief financial officer|commissioner of agriculture)\b"),
    ("amendment", "Statewide amendments", r"constitutional amendment|^no\.? ?\d+ constitutional|^amendment"),
    ("congress", "U.S. House", r"representative in congress"),
    ("legislature", "State Legislature", r"state senator|state representative"),
    ("courts", "Judges and court retention", r"justice|judge|court of appeal|circuit|county court|retain"),
    ("county", "County offices", r"county commission|board of county|county council|sheriff|clerk|property appraiser|tax collector|supervisor of elections|county mayor"),
    ("schools", "School board", r"school board|superintendent"),
    ("measure", "Local ballot questions", r"referendum|question|millage|charter|ordinance|bond|straw|ad valorem|sales tax|surtax|exemption|shall"),
    ("district", "Special districts", r"\bcdd\b|community development|mosquito|fire (control|rescue|district)|hospital|drainage|water control|improvement district|port authority|soil and water|library district|recreation district"),
    ("city", "City and town", r"city|town|village|mayor|council|commissioner|alderman"),
    ("district", "Special districts", r"cdd|district|fire|hospital|drainage|water|seat|supervisor|trustee"),
]


def group_of(office: str) -> str:
    o = office.lower()
    for k, _, rx in GROUPS:
        if re.search(rx, o):
            return k
    return "other"


def split_blank(cands: list) -> tuple[list, dict]:
    """Some counties (Calhoun) list over- and undervotes as rows of the race ("UnderVotes", party "STATS").
    They aren't votes for anyone, so keep them out of the candidate list and the total, but keep the county's
    own numbers, including its percentages, exactly as posted."""
    real, blank = [], {}
    for c in cands:
        m = re.fullmatch(r"(under|over)\s*votes?", (c.get("name") or "").strip(), re.I)
        if m or (c.get("party") or "").upper() == "STATS":
            kind = m.group(1).lower() if m else re.sub(r"\W", "", c["name"]).lower()
            blank[kind] = blank.get(kind, 0) + int(c.get("votes") or 0)
        else:
            real.append(c)
    return real, blank


def merge(seed: dict, county: str) -> dict:
    """Attach results to the county's races when we have them."""
    f = ROOT / "data" / "results" / f"{county}.json"
    if not f.exists():
        return seed
    d = json.loads(f.read_text())
    seed["sources"].setdefault("enr-2026g", {"title": "2026 General Election results", "url": d["url"],
                                            "publisher": f"{seed['county']['name']} Supervisor of Elections", "tier": 1, "accessed": d["pulledAt"][:10]})
    for r in d["races"] + d.get("all", []):
        r["candidates"], blank = split_blank(r["candidates"])
        if blank:
            r["blank"] = blank
    by = {}
    for r in d["races"]:
        k = _key(r["office"])
        if k:
            by.setdefault(k, r)
    seed["county"]["ballotResults"] = {"status": d["status"], "updated": d.get("updated") or d["pulledAt"], "url": d["url"],
        "races": [{"office": r["office"], "group": r.get("group") or group_of(r["office"]), "reported": r["reported"], "precincts": r["precincts"],
                   "total": sum(c["votes"] for c in r["candidates"]), "candidates": sorted(r["candidates"], key=lambda c: -c["votes"]),
                   **({"blank": r["blank"]} if r.get("blank") else {})}
                  for r in d.get("all", []) if r["candidates"]]}
    nf = ROOT / "data" / "nov_candidates_2026.json"
    listed = json.loads(nf.read_text())["counties"].get(county, {}) if nf.exists() else {}
    people = {p["id"]: p for p in seed["people"]}
    for race in seed["races"]:
        rid = race["id"]
        kind = "sb" if rid.startswith("sb") else "bcc"
        dist = (re.search(r"-d(\d+)$", rid) or [None, None])[1]
        r = by.get((kind, str(int(dist)) if dist else None))
        if not r or not r["candidates"]:
            if race.get("onNovBallot") is not False and d.get("all"):
                race["notInResults"] = {"url": d["url"], "source": "enr-2026g"}  # the county's Nov 3 results don't list this seat
            continue
        total = sum(c["votes"] for c in r["candidates"])
        if not total:
            continue  # the county has posted the race but no votes yet
        rows = []
        for c in r["candidates"]:
            rows.append({**c, "person": _match(c["name"], race["people"], people)})
        if seed["county"].get("auto"):
            november_race(seed, race, rows, listed.get(rid, []))
        done = r["reported"] is not None and r["precincts"] and r["reported"] >= r["precincts"]
        lead = max(rows, key=lambda c: c["votes"]) if total else None
        race["results"] = {"status": d["status"], "reported": r["reported"], "precincts": r["precincts"], "total": total,
                           "candidates": sorted(rows, key=lambda c: -c["votes"]), "counted": bool(done),
                           "leader": lead["person"] if lead else None, "updated": d.get("updated") or d["pulledAt"], "source": "enr-2026g",
                           **({"blank": r["blank"]} if r.get("blank") else {})}
    return seed


def seat_winners(seed: dict, today: str) -> dict:
    """On and after the day new terms begin, and only once the county has certified the race (official results with
    every precinct counted), list the winner as in office and a defeated incumbent as a former official.
    Unofficial counts never change who is shown as holding a seat."""
    ts = seed["county"].get("termStart") or {}
    people = {p["id"]: p for p in seed["people"]}
    for race in seed["races"]:
        x = race.get("results")
        if not x or x.get("status") != "official" or not x.get("counted") or not x.get("leader"):
            continue
        start = (ts.get("schoolBoard" if race["id"].startswith("sb") else "commission") or {}).get("date")
        if not start or today < start:
            continue
        outside = _sitting_in_seat(seed, race, x["leader"])
        if any(_same_person(p["name"], people[x["leader"]]["name"]) for p in outside if x["leader"] in people):
            outside = []  # the winner is already listed in office under another spelling
        for pid in [*race.get("people", []), *race.get("lostPrimary", []), *[p["id"] for p in outside]]:
            p = people.get(pid)
            if not p:
                continue
            if pid == x["leader"]:
                if p.get("status") != "incumbent":
                    p["status"] = "incumbent"
                    p["office"] = "School Board Member" if race["id"].startswith("sb") else "County Commissioner"
                    p["seatedAfter"] = {"race": race["id"], "date": start, "source": x.get("source")}
            elif p.get("status") == "incumbent":
                p["status"] = "former"
                p.pop("contact", None)
                p["leftAfter"] = {"race": race["id"], "date": start, "source": x.get("source")}
    for race in seed["races"]:
        if not race.get("results") and race.get("decided"):
            seat_early_winner(seed, race, people, ts, today)
    return seed


def _same_person(a: str, b: str) -> bool:
    """Two spellings of one name, as county lists give them ("Mark D. Bogen" and "Mark David Bogen", "Sanders Cheryl K")."""
    w = lambda n: set(re.findall(r"[a-z]{2,}", re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", n.lower()))) - {"jr", "sr"}
    return _last(a) == _last(b) or len(w(a) & w(b)) >= 2


def _sitting_in_seat(seed: dict, race: dict, wid: str) -> list:
    """Officials listed in this seat (same board, same district) who weren't candidates in the race, such as a
    commissioner who didn't run again. Their term ends when the winner's begins."""
    sb = race["id"].startswith("sb")
    dist = (re.search(r"-d(\d+)$", race["id"]) or [None, None])[1]
    if not dist:
        return []
    return [p for p in seed["people"] if p.get("status") == "incumbent" and p["id"] != wid and p["id"] not in race.get("people", [])
            and p["id"] not in race.get("lostPrimary", []) and not p.get("race") and str(p.get("district")) == dist
            and bool(re.search(r"school", p.get("office") or "", re.I)) == sb]


def seat_early_winner(seed: dict, race: dict, people: dict, ts: dict, today: str) -> None:
    """A seat settled before November (won outright in the Aug 18 primary, or nobody else qualified) has no Nov 3 results,
    so seat_winners() can't see it. On the day terms begin, list the person the county's records show won it as in office,
    and the person they replace as a former official. If the winner's name is in the county's Nov 3 results after all,
    the seat may have been on that ballot, so it waits until those results are official."""
    sb = race["id"].startswith("sb")
    start = (ts.get("schoolBoard" if sb else "commission") or {}).get("date")
    if not start or today < start:
        return
    name = race["decided"].split(" (")[0].strip()
    wid = _match(name, race.get("people", []), people)
    if not wid:
        return
    br = seed["county"].get("ballotResults") or {}
    board = "schools" if sb else "county"
    on_nov = any(_last(c["name"]) == _last(name) for r in br.get("races", []) if r.get("group") == board for c in r["candidates"])
    if on_nov and br.get("status") != "official":
        return
    src = race.get("decidedSource") or (race.get("sources") or ["soe-vf"])[-1]
    winner = people[wid]
    seat = [p for p in seed["people"] if p.get("status") == "incumbent" and p["id"] != wid and p["id"] in race["people"]]
    outside = _sitting_in_seat(seed, race, wid)
    if any(_same_person(p["name"], winner["name"]) for p in outside):
        return  # already listed in office under another spelling: they won re-election, nothing to change
    seat += outside
    if winner.get("status") != "incumbent":
        winner["status"] = "incumbent"
        winner["office"] = "School Board Member" if sb else "County Commissioner"
        winner["seatedAfter"] = {"race": race["id"], "date": start, "source": src}
    for p in seat:
        p["status"] = "former"
        p.pop("contact", None)
        p["leftAfter"] = {"race": race["id"], "date": start, "source": src}


def pull(county: str, code: str, eid: int, vendor: str = "vr", base: str | None = None, certified: bool = False, recount: int | None = None) -> str:
    from ..refresh import get
    if vendor == "clarity":
        from ..refresh import BROWSERISH
        hdr = {**BROWSERISH, "Referer": f"{base}/{eid}/"}
        ver = get(f"{base}/{eid}/current_ver.txt", as_json=False, tries=6, headers=hdr).strip()
        if not ver.isdigit():
            raise ValueError(f"no current version number from {base}/{eid}/current_ver.txt: {ver[:60]!r}")
        res = parse_clarity(get(f"{base}/{eid}/{ver}/json/sum.json", tries=6, headers=hdr))
        url = f"{base}/{eid}/"
    elif vendor == "enhanced":
        url = f"{base}/elections/{eid}"
        host, place = base.rsplit("/", 1)
        api = f"{host}/api/elections/{place}/{eid}"
        res = parse_enhanced(get(api), get(f"{api}/data"))
    elif vendor == "broward":
        url = f"{base}/{eid}/en/Index_{eid}.html"
        from ..refresh import UA
        res = parse_broward(get(url, as_json=False, headers={**UA, "Accept": "text/html"}))  # it answers 406 to our usual "send JSON"
    else:
        url = f"{ENR}/{code}/{eid}/Summary/"
        res = parse(get(url, as_json=False))
        if recount:
            res = apply_recount(res, parse(get(f"{ENR}/{code}/{recount}/Summary/", as_json=False)))
    if certified:
        res["status"] = "official"  # set by hand in data/enr_ids.json once the canvassing board certifies (Clarity pages never say so)
    keep = [r for r in res["races"] if _key(r["office"])]
    out = ROOT / "data" / "results"
    out.mkdir(exist_ok=True)
    (out / f"{county}.json").write_text(json.dumps({"county": county, "url": url, "pulledAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                                    "status": res["status"], "updated": res["updated"], "races": keep,
                                                    "all": [r for r in res["races"] if r["candidates"]]}, indent=1, ensure_ascii=False))
    votes = sum(c["votes"] for r in keep for c in r["candidates"])
    return f"{county}: {len(keep)} local races, {votes:,} votes counted ({res['status']})"


def main(argv: list[str]):
    ids = json.loads((ROOT / "data" / "enr_ids.json").read_text())
    log = []
    for county, v in ids.items():
        if argv and county not in argv:
            continue
        if v.get("saved") and county not in argv:
            continue  # already saved, and the site blocks scripts or is too big to pull nightly: re-read it by hand (see "saved" in data/enr_ids.json)
        if v.get("general"):
            try:
                log.append(pull(county, v.get("code"), v["general"], v.get("vendor", "vr"), v.get("base"), bool(v.get("certified")), v.get("recount")))
            except Exception as e:
                log.append(f"{county}: results pull failed: {e}")
    print("\n".join(log))


if __name__ == "__main__":
    main(sys.argv[1:])
