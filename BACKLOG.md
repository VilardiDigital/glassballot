# Glass Ballot: purpose, rules and backlog

This file is the standing brief for whoever works on Glass Ballot next, including the weekly automatic check-in.
Read it first. Work the backlog from the top, tick items off here, and add what you find.

## What the site is for

Glass Ballot (glassballot.org) is a free, nonpartisan guide to Florida local government. It started from a simple
problem: most people vote for county commission and school board without knowing who the candidates are or what
the job does, and only find out what they decided a year later from a headline about taxes or a school closing.

The goal is to make every Florida race, big and small, understandable in plain English: who holds each seat, how they
vote, who funds them, what they promised, and whether they kept it. Florida first (all 67 counties, statewide,
Congress, Legislature, county, city, special districts, ballot questions), then other states.

Between elections the site is an accountability record: how officials vote and whether they keep campaign promises.
Around elections it is a ballot guide, then a results guide.

## Rules that never bend

- Nonpartisan. Never recommend, rank or favor a candidate, party or position. Treat every side the same.
- Every fact has a source, labeled by tier (government record first). A candidate's own claim is shown as a claim.
- Never call a race. Show the county's count, say "unofficial" until certified, and show a projected winner only when
  a named news organization has called it, and say who.
- Never get around a site's bot protection. If a source blocks automated requests, read it in a browser and save it
  with a script (see tools/import_clarity.py), or find another official copy.
- Corrections are public: every change to a fact is listed on /corrections.
- Who runs the site stays citizen-anonymous in public. No names, no agency branding.
- Costs stay at zero: Cloudflare Pages free plan (500 builds a month; we use about 3 a day), GitHub Actions on a
  public repo (free), Web3Forms free plan (250 reports a month), GoatCounter. Don't add anything that bills.
- Never send email from any automated job. Reports to the owner go by app notification.

## How it runs (no one needs to touch it)

- `.github/workflows/refresh.yml`: every night at 5:17 am Eastern, pulls official records, rebuilds, commits.
- `.github/workflows/results.yml`: twice a day through Nov 30, 2026, pulls election results.
- Cloudflare Pages deploys `dist/` on every push to `main` (project "glassballot", Atlas Cloudflare account).
- The report-a-mistake form sends to glassballotinfo@gmail.com through Web3Forms.
- From the day after Election Day the site reads as a results guide (`after()` in site/template.html, `_after()` in
  pipeline/dist.py). Certified winners become "in office" on the term start date (Nov 17, 2026; s. 100.041).

## Backlog, most important first

### Now (November 2026)

- [ ] **Certification.** County official returns were due by noon Mon Nov 16; the state commission certified Nov 17.
      Done Nov 23: the results reader only looked at page headings, but most counties write "Official Results" in a
      message box under the summary (id="BottomMessage"). It now reads that box too (any "unofficial" there wins), so
      31 counties read official on their own, plus Pinellas (Clarity, set by hand) and Lake (its box says the
      canvassing board filed official results Nov 13; `"certified": true` in data/enr_ids.json). 41 winners were
      seated; logged on /corrections. Still "unofficial" because their pages say nothing either way (or Baker, which
      still says "UNOFFICIAL"): baker, bay, charlotte, franklin, gadsden, gilchrist, gulf, hardee, hendry, highlands,
      holmes, lafayette, liberty, osceola, sarasota, suwannee, union, walton, washington (19). For each, confirm on the
      county Supervisor of Elections' own site (canvass/certification notice or official results PDF), then set
      `"certified": true` with a `certifiedNote` naming the source.
      Done Nov 30: Pasco (canvassing board's signed post-certification audit report, Nov 16; the PDF opens in the
      browser now), Lee (SOE press release Nov 17) and Seminole (SOE notice Nov 13). Logged on /corrections.
      Done Dec 7: Alachua (signed canvassing board certificate), Bradford, Calhoun, DeSoto and Glades (post-certification
      audit reports), Columbia, Okeechobee and Wakulla (home page labels the results "OFFICIAL"), Escambia (its full
      results page says official). Charlotte's and Gilchrist's home pages still said "UNOFFICIAL RESULTS" on Dec 7.
      Baker's home page says "OFFICIAL RESULTS" but the results page it links says "UNOFFICIAL", so it stays unofficial.
      Gulf, Suwannee and Lafayette have a "View Official Results" button, which could be standard wording; look for a
      certificate or audit report before counting it.
      Done Dec 21: Charlotte and Gilchrist (home pages now link the results as "OFFICIAL RESULTS"; both said
      "UNOFFICIAL" on Dec 7). Logged on /corrections. 17 left: baker, bay, franklin, gadsden, gulf, hardee, hendry,
      highlands, holmes, lafayette, liberty, osceola, sarasota, suwannee, union, walton, washington. Walton's results,
      notices and canvassing board pages and Hendry's home page had nothing on Dec 21. Hardee's results page was last
      updated Dec 4 (most others Nov 13 to 16); worth a look.
      Done Dec 28: Highlands (home page now heads its results link "OFFICIAL RESULTS"; nothing on Dec 14). Logged on
      /corrections. 16 left: baker, bay, franklin, gadsden, gulf, hardee, hendry, holmes, lafayette, liberty, osceola,
      sarasota, suwannee, union, walton, washington. Checked Dec 28 with nothing found: Hendry (home and archived
      results pages), Hardee (election reports page has only 2024 files), Sarasota (home page), Osceola (Clarity page
      unchanged since Nov 17; results and canvassing board pages say nothing). bayvotes.gov wouldn't load in the browser.
      Franklin's "Post Election Audit" notice gives the audit date as Oct 10, 2026, which can't be right for a Nov 3
      election, so it doesn't count. floridaelectionwatch.gov heads its 2026 General pages "Official Election Results",
      but that covers state and federal contests, not each county's local races.
      Leads: WGCU (Nov 17) reports Charlotte, Sarasota, DeSoto, Okeechobee, Glades, Highlands and Hendry also
      certified, but news isn't enough; find each SOE's own notice. sarasotavotes.gov's News Flash had nothing.
- [x] **Pinellas School Board D3 recount.** No recount: Dawn Peters told the elections office she would not contest
      (Tampa Bay Times, Nov 4). The race page now says so. Official margin: 751 votes (0.21%).
- [x] **Seats missing from county results (14).** All 14 were settled in the Aug 18 primary. Winners and sources
      (each county's primary results on enr.electionsfl.org) are in data/decided_2026.json, which pipeline/bootstrap.py
      applies on every nightly rebuild, so the automatic counties keep them. Logged on /corrections.
- [x] **Suwannee County Commission D2 recount.** Done Nov 30: the race page said a recount might come; it was held
      Nov 10 (DeLoach by 1 vote). New data/recounts_2026.json holds recount outcomes for automatic counties and
      pipeline/bootstrap.py applies it on every rebuild. Logged on /corrections.
- [x] **November races shown as "settled before November".** Found and fixed Dec 7. Once counties marked candidates
      Elected/Defeated, the nightly rebuild treated Nov 3 races in most automatic counties as decided earlier and added
      primary losers to race pages. A seat with votes in the county's Nov 3 results now counts as a November race
      (november_race() in pipeline/sources/results.py; data/nov_candidates_2026.json has who was on the ballot).
- [x] **Other races in recount range.** Done Dec 7: only Pinellas SB D3, Suwannee D2 and Escambia D4 are within 0.5%, and
      all three now say what happened. Was: check every race the site flags "Close enough for a recount" (margin 0.5% or
      less) for a recount or a written decline, and add it to data/recounts_2026.json (or the reviewed seed).
- [x] **Results readers for 5 counties.** Done Dec 7: Escambia (full page 3977 plus recount page 4133), Volusia (Enhanced
      Voting JSON, nightly), Broward (own page, 31 MB, saved once), Martin and Osceola (Clarity, blocks scripts, read in
      the browser). Counties with "saved" in data/enr_ids.json are skipped by the nightly job. Osceola is not marked
      official yet: re-read it in the browser. Was: broward, escambia, martin, osceola,
      volusia. Find each Supervisor of Elections' results system and add it to data/enr_ids.json and
      pipeline/sources/results.py.

- [ ] **Legistar blocks GitHub (new Dec 7).** Since the Dec 7 nightly run, webapi.legistar.com answers every county
      (pinellas, hernando, brevard, broward, charlotte, desoto, marion, martin, polk, seminole) with an Akamai "Access
      Denied" 403, so commission votes are frozen at Dec 6. The code didn't change; it's bot protection on their side,
      so don't work around it. Options for the owner: wait and see if it lifts; read the API in a browser and save it
      with a script (like tools/import_clarity.py); or run the nightly job on a computer at home instead of GitHub.
- [x] **Seats won without a November race.** Done Dec 14: seat_early_winner() in pipeline/sources/results.py seats the
      winner of a seat settled before November (race "decided", from the county's candidate list or
      data/decided_2026.json) on the term start date and moves the person they replace to former. It waits if the winner
      also appears in the county's still-unofficial Nov 3 results, and leaves a re-elected incumbent listed under another
      spelling alone. The November path now also retires a seat holder who wasn't on the ballot (Cepeda, Campbell), and the officials page lists only people in office, with a "Left office" section. 193 winners seated and 45 predecessors retired in 62 counties; Hernando's reviewed seed got
      `decided` for BCC D2, SB D1, SB D3. Logged on /corrections. Left over: Hardee (all five seats), Lafayette (all
      five) and Gadsden BCC D2 / SB D4 have no winner recorded at all; check their primary results and add them to
      data/decided_2026.json. Done Dec 28: Lafayette SB D3 and D5 and Gadsden BCC D2 and SB D4 added from the counties'
      Aug 18 primary results (logged on /corrections). Still open: Lafayette BCC D2 (Byrd), BCC D4 (Adams) and SB D1
      (Driver) each have one candidate on the county's list but no race on either ballot; confirm they qualified
      unopposed (a qualified-candidates list from the SOE) before seating them. Hardee has no primary in
      data/enr_ids.json and no local races in its Nov 3 results; its "2026 Local Qualified Candidates" PDF
      (hardeeflvotes.gov/wp-content/uploads/2026/06/2026-Local-Qualified-Candidates-06122026.pdf) wouldn't open in the
      browser or download on Dec 28. BCC D4 has two candidates (Bergens, Melendy), so look for a Hardee primary too. St. Johns school board names carry "(N/P)" from the county list.
- [x] **Calhoun counts blank ballots.** Done Dec 21: split_blank() in pipeline/sources/results.py takes over- and
      undervote rows (party "STATS") out of the candidate list and total when results are merged; race pages show them in
      a note under the race. The county's counts and percentages are unchanged. Only Calhoun does this today.
- [ ] **Write-in candidates on race pages.** Hernando County Commission D4 lists Donald Bigelow as a candidate, but
      the county reports his votes only as "Write-in" (11.8%), so his row shows no votes. Show write-in candidates'
      votes under their own name when the county lists them as write-ins, or label the row "Write-in (Donald Bigelow)"
      only if the county's own report says so. Check other counties for the same pattern.
- [x] **GitHub Actions on Node 20 is deprecated.** Done Nov 16: all five workflows moved from checkout@v4 and
      setup-python@v5 to checkout@v6 and setup-python@v6 (Node 24). Check the next runs no longer warn.
- [ ] **State district results file won't download.** Since at least Nov 9, flelectionfiles.floridados.gov fails TLS
      ("certificate has expired", now "self-signed certificate in certificate chain"), so data/results/districts.json
      is frozen at its last good pull. That's the state's problem; never turn off certificate checks. Find another
      official copy (the floridaelectionwatch.gov Downloads page, or the certified file after Nov 17) or wait it out.

### Next (December 2026 to spring 2027)

- [ ] **Promise tracker.** For each official, list campaign promises (already in seed data for the Tampa Bay four) and
      track each one against real votes: kept, broken, in progress, no action yet. Sourced, never our opinion.
- [ ] **Deep data beyond Tampa Bay.** Campaign money and plain-English vote summaries for counties that already have
      Legistar vote records: brevard, broward, charlotte, desoto, marion, martin, polk, seminole.
- [ ] **More offices.** State House, State Senate and mayors, as the owner asked.
- [ ] **Results share cards** for social posts (static images only, brand name a little lower in frame on TikTok).
- [ ] **README** still describes the Pinellas pilot. Rewrite it for the statewide site.

### Later

- [ ] 2027 municipal elections calendar for cities that vote in odd years.
- [ ] Expand to other states once Florida is complete.

## Check-in log

Each weekly check-in adds one short dated line here: what it checked, what it fixed, what needs the owner.

- 2026-11-04: Moved hosting from Netlify to Cloudflare Pages (free). Turned on the report form. Site switched to
  results mode. Pinellas general results added (browser import; site blocks GitHub). D6 seat-name bug fixed.
- 2026-11-09: All nightly and results runs green Nov 2 to 8 (only expected "pinellas pull failed"; GitHub blocked).
  Live site loads, Hillsborough/Pasco/Hernando updated Nov 8. Re-imported Pinellas (late ballots, no leader changes)
  and noted the D3 recount was declined. Marked 14 seats settled in the August primary. Oct builds: about 93.
  Sent one labeled test through the report form; it reached the inbox. Privacy page now says Web3Forms passes
  along the sender's IP address, and the report email shows a readable "opened" time.
- 2026-11-16: All nightly and results runs green Nov 9 to 16 (Nov 16 nightly not yet run at check time); one Nov 11 results run is stuck "queued" (harmless).
  Expected "pinellas pull failed" plus a new "districts pull failed": the state's flelectionfiles.floridados.gov has a
  bad TLS certificate on their side, so the last good districts file stays. Live site loads, Hillsborough results
  updated Nov 15. Pinellas imported as official (SB D3 margin 751). Bumped Actions to Node 24 versions. Nov builds so
  far: 112 (on pace for about 210).
- 2026-11-23: All nightly and results runs green Nov 16 to 23 (Nov 23 nightly not yet run at check time). Expected
  "districts pull failed" (state TLS) only. Found most counties' "Official Results" sat in a box the reader skipped;
  fixed it, so 33 counties now read official and 41 certified winners are seated (Hillsborough, Hernando and others).
  30 counties still need certification confirmed by hand. Oct builds: 93; Nov so far: 136.
- 2026-11-30: All nightly and results runs green Nov 23 to 30 (Nov 30 nightly not yet run at check time). Expected
  "pinellas pull failed" (GitHub blocked) and "districts pull failed" (state TLS) only. Live site loads, Pasco,
  Hillsborough, Hernando updated Nov 29, Pinellas Nov 27. Confirmed certification for Pasco, Lee and Seminole on
  their SOE sites (27 counties left). Suwannee D2 page now explains the Nov 10 recount. Nov builds: 158; repo public.
- 2026-12-07: Every nightly run since Nov 30 succeeded, but GitHub started none on Dec 1 UTC (the next began 06:55 UTC
  Dec 2). Expected "pinellas" and "districts pull failed" only. Live site loads; Hillsborough, Pasco, Hernando updated
  Dec 6, Pinellas Nov 27 (certified). Fixed Nov 3 races shown as "settled before November" in most automatic counties.
  Added results for Broward, Martin, Osceola, Volusia and full Escambia. 9 more counties official (19 left). Nov pushes:
  161; repo public. Last reader-facing correction before today was Nov 30.
  Also stopped saying "Hasn't served on this board" about officials who just left office.
- 2026-12-14: Nightly runs succeeded every day Dec 7 to 13 (GitHub starts them hours late). New: every Legistar pull
  has been 403 (Akamai bot block) since Dec 7, so commission votes are stuck at Dec 6; needs the owner. "districts
  pull failed" (state TLS) continues. Live site loads; Hernando results updated Dec 13. Fixed seats won before
  November (and officials who left without running): 193 winners now in office, 45 predecessors former; officials pages no longer list former commissioners as current. Osceola re-read: unchanged since Nov 17, still not
  official; Highlands has no 2026 notice. Nov pushes: 161; repo public.
- 2026-12-21: Nightly runs succeeded every day Dec 14 to 20 (Dec 21 not yet run at check time). Same expected failures:
  Legistar 403 for all 10 counties (votes still frozen at Dec 6; needs the owner) and "districts pull failed" (state
  TLS). Live site loads; Pinellas, Hillsborough, Pasco, Hernando updated Dec 20. Calhoun over/undervotes now shown apart
  from candidates. Charlotte and Gilchrist now official (17 left). Dec pushes so far: about 25; repo public.
- 2026-12-28: Nightly runs succeeded every day Dec 21 to 27 (Dec 28 not yet run at check time). Same expected failures:
  Legistar 403 for all 10 counties (votes frozen at Dec 6 for three weeks now; needs the owner) and "districts pull
  failed" (state TLS). Live site loads; Hillsborough, Pasco, Hernando updated Dec 27, Pinellas Nov 27 (certified).
  Highlands now official (16 left). Seated four August primary winners in Lafayette and Gadsden. Dec pushes: 33,
  Nov: 161; repo public. Last correction before today: Dec 21.
