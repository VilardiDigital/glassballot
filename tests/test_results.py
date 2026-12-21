import unittest
from pathlib import Path

from pipeline.sources.results import parse, _key


class Results(unittest.TestCase):
    def test_parse(self):
        r = parse((Path(__file__).parent / "fixtures" / "enr_sample.html").read_text())
        self.assertEqual(r["status"], "official")
        self.assertEqual([x["office"] for x in r["races"]], ["County Commissioner, District 3", "School Board, District 4"])
        a = r["races"][0]
        self.assertEqual((a["reported"], a["precincts"]), (32, 32))
        self.assertEqual(a["candidates"][0], {"name": "John Allocco", "party": "REP", "pct": 64.91, "votes": 68729})
        self.assertEqual(a["candidates"][1]["name"], "Luciano S. Vignali")
        b = r["races"][1]
        self.assertEqual((b["reported"], b["precincts"]), (12, 32))
        self.assertEqual(b["candidates"][0]["votes"], 51229)

    def test_status_from_county_message(self):
        from pipeline.sources.results import _status
        box = '<div class="row" id="BottomMessage"><div class="col-xs-12"><p><span>{}</span></p></div></div>'
        self.assertEqual(_status("", box.format("Official Results")), "official")
        self.assertEqual(_status("", box.format("*****OFFICIAL RESULTS*****")), "official")
        self.assertEqual(_status("", box.format("Results are official. There was a recount")), "official")
        self.assertEqual(_status("", box.format("2026 General Official Results")), "official")
        self.assertEqual(_status("", box.format("UNOFFICIAL RESULTS")), "unofficial")
        self.assertEqual(_status("", box.format("Official results will be posted Nov 13")), "unofficial")
        self.assertEqual(_status("", box.format("Vote-By-Mail Ballots Received: 266")), "unofficial")
        self.assertEqual(_status("", ""), "unofficial")
        self.assertEqual(_status("OFFICIAL RESULTS", ""), "official")

    def test_keys(self):
        self.assertEqual(_key("County Commissioner, District 3"), ("bcc", "3"))
        self.assertEqual(_key("School Board, District 4"), ("sb", "4"))
        self.assertIsNone(_key("Clerk of Circuit Court"))
        self.assertEqual(_key("Board of County Commissioners District 6 - Single Member"), ("bcc", "6"))
        self.assertEqual(_key("Board of County Commissioners District 2 - At Large"), ("bcc", "2"))
        self.assertIsNone(_key("Referendum on single member county commission districts"))




class ClarityTest(unittest.TestCase):
    def setUp(self):
        import json
        from pathlib import Path
        from pipeline.sources.results import parse_clarity
        self.res = parse_clarity(json.loads((Path(__file__).parent / "fixtures" / "clarity_sum.json").read_text()))

    def test_races(self):
        r = {x["office"]: x for x in self.res["races"]}
        bcc = r["Board of County Commissioners - District 4 - Single"]
        self.assertEqual((bcc["reported"], bcc["precincts"]), (40, 62))
        self.assertEqual(bcc["candidates"][0], {"name": "Dave Eggers", "party": "REP", "pct": 78.51, "votes": 35071})
        self.assertIsNone(r["School Board Member - District 2 - At Large"]["candidates"][0]["party"])
        self.assertEqual(self.res["status"], "unofficial")

    def test_keys(self):
        from pipeline.sources.results import _key
        self.assertEqual(_key("Board of County Commissioners - District 4 - Single"), ("bcc", "4"))
        self.assertEqual(_key("School Board Member - District 2 - At Large"), ("sb", "2"))
        self.assertIsNone(_key("REP United States Senator"))

    def test_find_general(self):
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
        from probe_clarity import find_general
        self.assertEqual(find_general([{"EID": "126780", "Name": "2026 Primary Election", "Date": "08/18/2026"},
                                       {"EID": "128001", "Name": "2026 General Election", "Date": "11/03/2026"}]), 128001)
        self.assertIsNone(find_general([]))

class KeyTest(unittest.TestCase):
    def test_strict(self):
        from pipeline.sources.results import _key
        ok = {"County Commissioner, District 4": ("bcc", "4"), "Board of County Commissioners - District 4": ("bcc", "4"),
              "County Commissioner, At Large, Group 2": ("bcc", "2"), "School Board Member, Dist. 5": ("sb", "5"),
              "School Board  - District 5": ("sb", "5"), "County Commissioner, Dist 2": ("bcc", "2")}
        for o, k in ok.items():
            self.assertEqual(_key(o), k, o)
        for o in ["Commissioner of Agriculture", "Brooksville City Council Member, Seat 1", "Port St. Lucie City Council District 1",
                  "Pasco School Board Millage", "School Board Resolution 2026-02", "Wakulla County School Board  Referendum No. 2026-35",
                  "Single Member Districts for County Commissioners", "CntyChatAmdt Residency County Commissioner", "Arcadia City Council",
                  "City of Crystal River - City Council - Seat 2", "REP United States Senator", "1/2 Cent Surtax Gulf School Bd"]:
            self.assertIsNone(_key(o), o)


if __name__ == "__main__":
    unittest.main()


class ClarityNames(unittest.TestCase):
    def test_party_prefix_is_removed_from_names(self):
        from pipeline.sources.results import parse_clarity
        r = parse_clarity({"Contests": [{"C": "Board of County Commissioners District 2 - At Large", "CH": ["REP Brian Scott", "DEM Tim Hughes"],
                                         "P": ["REP", "DEM"], "V": [195523, 199639], "PCT": [49.48, 50.52], "PR": 288, "TP": 288}]})
        self.assertEqual([c["name"] for c in r["races"][0]["candidates"]], ["Brian Scott", "Tim Hughes"])
        self.assertEqual(r["races"][0]["candidates"][0]["party"], "REP")

    def test_nonpartisan_names_are_untouched(self):
        from pipeline.sources.results import parse_clarity
        r = parse_clarity({"Contests": [{"C": "School Board Member District 3 - At Large", "CH": ["Curtis Campogni", "Dawn Peters"],
                                         "P": ["", ""], "V": [175434, 174722], "PCT": [50.1, 49.9], "PR": 288, "TP": 288}]})
        self.assertEqual([c["name"] for c in r["races"][0]["candidates"]], ["Curtis Campogni", "Dawn Peters"])


class Seating(unittest.TestCase):
    def seed(self, status="official"):
        return {"county": {"termStart": {"commission": {"date": "2026-11-17"}}},
                "people": [{"id": "a", "status": "incumbent", "office": "County Commissioner", "contact": {"phone": "1"}},
                           {"id": "b", "status": "challenger", "office": "Candidate, County Commission"}],
                "races": [{"id": "bcc-d2", "people": ["a", "b"], "results": {"status": status, "counted": True, "leader": "b", "source": "x"}}]}

    def test_certified_winner_is_seated_on_term_start(self):
        from pipeline.sources.results import seat_winners
        s = seat_winners(self.seed(), "2026-11-17")
        p = {x["id"]: x for x in s["people"]}
        self.assertEqual((p["b"]["status"], p["b"]["office"]), ("incumbent", "County Commissioner"))
        self.assertEqual(p["a"]["status"], "former")
        self.assertNotIn("contact", p["a"])

    def test_nothing_changes_before_term_start_or_without_certification(self):
        from pipeline.sources.results import seat_winners
        for seed, day in ((self.seed(), "2026-11-16"), (self.seed("unofficial"), "2026-12-01")):
            p = {x["id"]: x for x in seat_winners(seed, day)["people"]}
            self.assertEqual((p["a"]["status"], p["b"]["status"]), ("incumbent", "challenger"))


class EarlyWinners(unittest.TestCase):
    """Seats settled in August or with one qualified candidate have no Nov 3 results; the winner still takes office."""
    def seed(self, status="official", nov=False, old="Ed Old"):
        rows = [{"name": "Ann Lee", "votes": 5}] if nov else []
        return {"county": {"termStart": {"commission": {"date": "2026-11-17"}},
                           "ballotResults": {"status": status, "races": [{"group": "county", "candidates": rows}]}},
                "people": [{"id": "a", "name": "Ann Lee", "status": "open", "race": "bcc-d2"},
                           {"id": "e", "name": old, "status": "incumbent", "office": "County Commissioner", "district": "2", "contact": {"phone": "1"}}],
                "races": [{"id": "bcc-d2", "people": ["a"], "onNovBallot": False, "decided": "Ann Lee (unopposed)", "sources": ["soe-vf"]}]}

    def test_winner_takes_office_and_predecessor_leaves(self):
        from pipeline.sources.results import seat_winners
        p = {x["id"]: x for x in seat_winners(self.seed(), "2026-11-17")["people"]}
        self.assertEqual((p["a"]["status"], p["a"]["office"], p["a"]["seatedAfter"]["source"]), ("incumbent", "County Commissioner", "soe-vf"))
        self.assertEqual(p["e"]["status"], "former")
        self.assertNotIn("contact", p["e"])

    def test_nothing_before_term_start(self):
        from pipeline.sources.results import seat_winners
        p = {x["id"]: x for x in seat_winners(self.seed(), "2026-11-16")["people"]}
        self.assertEqual((p["a"]["status"], p["e"]["status"]), ("open", "incumbent"))

    def test_waits_if_winner_is_in_unofficial_november_results(self):
        from pipeline.sources.results import seat_winners
        p = {x["id"]: x for x in seat_winners(self.seed("unofficial", nov=True), "2026-12-01")["people"]}
        self.assertEqual((p["a"]["status"], p["e"]["status"]), ("open", "incumbent"))
        p = {x["id"]: x for x in seat_winners(self.seed("official", nov=True), "2026-12-01")["people"]}
        self.assertEqual(p["a"]["status"], "incumbent")

    def test_reelected_incumbent_under_another_spelling_is_left_alone(self):
        from pipeline.sources.results import seat_winners
        p = {x["id"]: x for x in seat_winners(self.seed(old="Ann B. Lee"), "2026-12-01")["people"]}
        self.assertEqual((p["a"]["status"], p["e"]["status"]), ("open", "incumbent"))


class SeatHolderWhoDidNotRun(unittest.TestCase):
    def test_leaves_when_the_november_winner_is_seated(self):
        from pipeline.sources.results import seat_winners
        seed = {"county": {"termStart": {"commission": {"date": "2026-11-17"}}},
                "people": [{"id": "b", "name": "Bo Diaz", "status": "open", "race": "bcc-d4"},
                           {"id": "z", "name": "Zed Old", "status": "incumbent", "office": "County Commissioner", "district": "4"},
                           {"id": "y", "name": "Yo Other", "status": "incumbent", "office": "County Commissioner", "district": "3"}],
                "races": [{"id": "bcc-d4", "people": ["b"], "results": {"status": "official", "counted": True, "leader": "b", "source": "x"}}]}
        p = {x["id"]: x for x in seat_winners(seed, "2026-11-17")["people"]}
        self.assertEqual((p["b"]["status"], p["z"]["status"], p["y"]["status"]), ("incumbent", "former", "incumbent"))


class PartyPrefix(unittest.TestCase):
    def test_split(self):
        from pipeline.sources.results import _split_party
        self.assertEqual(_split_party("REP Walter Shea DeLoach", "REP"), ("Walter Shea DeLoach", "REP"))
        self.assertEqual(_split_party("DEM Stefan Blue", None), ("Stefan Blue", "DEM"))
        self.assertEqual(_split_party("Write-in", None), ("Write-in", None))
        self.assertEqual(_split_party("Repp Smith", None), ("Repp Smith", None))


class NovemberRaces(unittest.TestCase):
    """After the election the county's list says only Elected or Defeated; the results say which seats were on the Nov 3 ballot."""
    def setup_race(self):
        person = lambda i, n, st="open", f="Active- Defeated": {"id": i, "name": n, "status": st, "race": "bcc-d2", "finance": {"status": f}}
        seed = {"people": [person("a", "Ann Lee", f="Active- Elected"), person("b", "Bo Diaz"), person("c", "Cy Young"), person("d", "Di Writer"), person("e", "Ed Old", "incumbent")],
                "races": [{"id": "bcc-d2", "people": ["a", "b", "c", "d", "e"], "onNovBallot": False, "decided": "Ann Lee (elected)"}]}
        return seed, seed["races"][0]

    def test_november_candidates_stay_and_primary_losers_go(self):
        from pipeline.sources.results import november_race
        seed, race = self.setup_race()
        november_race(seed, race, [{"name": "Ann Lee", "person": "a"}, {"name": "Bo Diaz", "person": "b"}, {"name": "Write-in", "person": None}], ["Ann Lee", "Bo Diaz", "Di Writer"])
        self.assertIs(race["onNovBallot"], True)
        self.assertNotIn("decided", race)
        self.assertEqual(race["people"], ["a", "b", "d"])  # the write-in has no row of their own, but the county listed them
        self.assertEqual(race["lostPrimary"], ["e"])
        self.assertEqual([p["id"] for p in seed["people"]], ["a", "b", "d", "e"])

    def test_incumbent_who_lost_the_primary_leaves_when_the_winner_is_seated(self):
        from pipeline.sources.results import seat_winners
        seed = {"county": {"termStart": {"commission": {"date": "2026-11-17"}}}, "people": [{"id": "a", "status": "open"}, {"id": "e", "status": "incumbent"}],
                "races": [{"id": "bcc-d2", "people": ["a"], "lostPrimary": ["e"], "results": {"status": "official", "counted": True, "leader": "a"}}]}
        self.assertEqual([p["status"] for p in seat_winners(seed, "2026-12-01")["people"]], ["incumbent", "former"])

    def test_names_match(self):
        from pipeline.sources.results import _last, _match
        for a, b in (("David T. O'Keefe", "David O Keefe"), ("Lois Howell-Hunter", "Lois Howell- Hunter"), ("Jillian Tozer", "Jillian Tozer (N/P)"), ("Victor M.Torres Jr.", "Victor Torres")):
            self.assertEqual(_last(a), _last(b))
        people = {"x": {"name": "Amy Lockhart"}, "y": {"name": "Bob Lockhart"}}
        self.assertEqual(_match("Bob Lockhart", ["x", "y"], people), "y")


class OtherVendors(unittest.TestCase):
    def test_enhanced(self):
        from pipeline.sources.results import parse_enhanced
        t = lambda x: [{"languageId": "en", "text": x}]
        opt = lambda n, v, p=None: {"name": t(n), "voteCount": v, "party": {"abbreviation": p} if p else None}
        item = lambda n, g, kind, *o: {"name": t(n), "contestGroupId": g, "contestType": kind, "reportingStatus": {"reportingUnits": 2, "totalUnits": 2}, "summaryResults": {"ballotOptions": list(o)}}
        e = {"isOfficialResults": True, "contestGroups": [{"id": 1, "groupHeading": t("State")}, {"id": 2, "groupHeading": t("Edgewater")}]}
        r = parse_enhanced(e, {"ballotItems": [item("Attorney General", 1, "Candidate", opt("REP Jo Ray", 3, "REP"), opt("DEM Al Fox", 1, "DEM")),
                                               item("Amendment No. 1 - Budget", 1, "BallotMeasure", opt("Yes", 1), opt("No", 1)), item("Amendment 1 - Edgewater", 2, "BallotMeasure", opt("Yes", 1), opt("No", 1))]})
        self.assertEqual(r["status"], "official")
        self.assertEqual(r["races"][0]["candidates"][0], {"name": "Jo Ray", "party": "REP", "pct": 75.0, "votes": 3})
        self.assertEqual([x.get("group") for x in r["races"]], [None, None, "measure"])  # a city's amendment is not a statewide one
        self.assertEqual(parse_enhanced({**e, "isOfficialResults": False}, {})["status"], "unofficial")

    def test_broward(self):
        from pipeline.sources.results import parse_broward
        row = lambda n, name, v, p: (f'<td data-race="24" data-contestant="{n}" data-candidate="true" class="c"><span aria-hidden="true">{name}</span><span id="l" class="sr-only">{name}</span></td>'
                                     f'<td data-race="24" data-contestant="{n}" data-votes="true" class="c">{v}</td><td data-race="24" data-contestant="{n}" data-percent="true" class="c">{p}</td>')
        page = ('<h2 id="lblOfficialResults">{}</h2>' "['reporting',346],['partial',0],['remaining',0]" '<div id="pRL_1_24"></div><div id="pRL_2_24"></div>'
                '<span id="raceHeading_24" class="sr-only">Contest: School Board, District 6, VOTE FOR 1</span>' + row(1, "Adam Cervera", "47,129", "54.24%") + row(2, "Roberto Fernandez III", "39,754", "45.76%"))
        r = parse_broward(page.replace("{}", "Official Election Results"))
        self.assertEqual(r["status"], "official")
        self.assertEqual(r["races"], [{"office": "School Board, District 6", "reported": 2, "precincts": 2, "candidates": [
            {"name": "Adam Cervera", "party": None, "pct": 54.24, "votes": 47129}, {"name": "Roberto Fernandez III", "party": None, "pct": 45.76, "votes": 39754}]}])
        self.assertEqual(parse_broward(page.replace("{}", "Unofficial Election Results"))["status"], "unofficial")

    def test_recount_page_replaces_only_its_race(self):
        from pipeline.sources.results import apply_recount
        a, b, b2 = ({"office": f"County Commissioner District {d}", "candidates": [{"name": "X", "votes": v}]} for d, v in ((2, 5), (4, 7), (4, 6)))
        self.assertEqual(apply_recount({"status": "official", "races": [a, b]}, {"races": [b2]})["races"], [a, b2])


class BlankRows(unittest.TestCase):
    def test_split_blank_keeps_county_numbers(self):
        from pipeline.sources.results import split_blank
        rows = [{"name": "Jim Fields", "party": "REP", "pct": 39.47, "votes": 150},
                {"name": "Scott Monlyn", "party": "DEM", "pct": 60.0, "votes": 228},
                {"name": "OverVotes", "party": "STATS", "pct": 0.0, "votes": 0},
                {"name": "UnderVotes", "party": "STATS", "pct": 0.53, "votes": 2}]
        real, blank = split_blank(rows)
        self.assertEqual([c["name"] for c in real], ["Jim Fields", "Scott Monlyn"])
        self.assertEqual(real[1]["pct"], 60.0)
        self.assertEqual(blank, {"over": 0, "under": 2})

    def test_split_blank_leaves_write_ins(self):
        from pipeline.sources.results import split_blank
        real, blank = split_blank([{"name": "Write-in", "party": None, "pct": 11.8, "votes": 7782}])
        self.assertEqual(len(real), 1)
        self.assertEqual(blank, {})
