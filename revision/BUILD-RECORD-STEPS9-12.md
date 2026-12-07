# S3 revision round: build record for the Steps 9 to 12 text revision

Filed by the Steps 9 to 12 build, 2026-12-05. Governing records:
ADJUDICATION-v17 (Acceptance One, the Step 1A licence),
ADJUDICATION-v18 (the Phase A disposition: branch (i), B-R9 carries
whole), PLAN-REVISION-v4 as amended by Amendments 1-Complete through
13, and execution/census-run/CENSUS-RESULT.md.

## Working copy

Path: cycle-revision-2026-11-30/working-copy/
(main-popets-draft.tex, acmart.cls, popets.sty, cc-by-4.pdf).
No working copy existed in the revision cycle; one was made from the
base build 8cd5e553 (cycle-2026-11-30/enactment/popets-conversion/)
and recorded at working-copy/WORKING-COPY-RECORD.md. The base build
was never edited. A pre edit snapshot of the tex is kept at
working-copy/main-popets-draft.tex.pre-steps9-11. The edit script is
working-copy/apply_revision_edits.py, with later passes replayed and
verified by working-copy/replay_to_rev3.py and two census word cures
on top.

## Build route

The system TeX tree of the base build no longer exists on this host.
The build uses pdflatex from the TeX Live 2023 (Debian) tree at
~/texlocal, with kpathsea variables set by working-copy/build-env.sh,
plus the pgf subtree of ~/.TinyTeX on TEXINPUTS (the 2023 tree
carries no pgf; the document loads tikz). Three passes,
-interaction=nonstopmode -halt-on-error, all exit 0. Control: a
rebuild of the unedited copy on this route reproduces the recorded
base build's landmarks exactly (total 31 pages, Section 6 on page 11,
References open on page 13), so the route is pagination faithful to
the base build.

## Final build

Revised PDF sha256:
ba5d788f64601b332258cf582377acb7e5d181e5edc2cd717099d39c87206238
Revised tex sha256:
2ad6e47713bc0104b6d693dc49314b01c96f300e1d437ef7ce8d6ff35e60c259
Total pages: 32.
References open on page 14, so body pages are 13 on the track's own
measure (the page on which the References open, minus one; the base
build measures 12 on the same rule, References opening on page 13).

PAGE FIT, stated plainly: the revised build is one page over the 12
page body limit on the track's measure. The overflow is not absorbed
and not hidden. Its cause is the prescribed disposition text itself:
the Section 4.4 basis passage grows from 148 words (the old scale
basis, counted in the tex) to 524 words in the fuller form this
build ships (the transition, the scoped measured infeasibility, the
coverage statement, the floor and no branch statement, and the B-R9
carry), plus the appendix paragraphs that carry the full rate case
and the contingency sentence in row C5's basis. Compression passes
that shortened the passage and moved the rate case and the census
detail into the appendices still left the References on page 14, so
the fuller in place text was restored: the page outcome is the same
either way, and the fuller text is the safer conformance with
AD11-5. The plan's own space recovery for this failure mode
lives in Steps 6 and 7 (variant accounting out of the abstract and
the Section 5 opening; amendment history passages to Appendix C).
Those steps are outside this build's scope and were not enacted.
The overflow is therefore an open item for the parent's decision,
named in the Step 12 synthesis.

## Text census on the final build

Tool: ~/workspace/tools/census_recount.py on the final PDF
(output at working-copy/census-recount-final.txt), plus direct
character counts on the pdftotext output.

Em-dashes (U+2014): 0.
Section signs (U+00A7): 0.
AI-tell count (tool): 0.
Prose symbol count (tool): 18, unchanged from the base build.
Hyphens: the tool's raw total is 474 against the base build's 404,
but the two figures are not like for like. On the revised build the
References and Appendix A share page 14, and pdftotext interleaves
them, so the tool's zoning counts bibliography lines (DOIs, journal
names, author lists) as body text; suspect line inspection confirms
bibliography lines inside the revised body zone. The like for like
figure comes from the tex level delta between the pre edit snapshot
and the final tex, which is fully reconciled: date tokens rise by 5
(2026-10-04 once, 2026-11-04 once, 2026-12-03 twice, 2026-12-05
once), contributing 10 dashes, all in the numeric ranges class;
B-R9 appears once, 1 dash, in the identifiers class; one token is
removed with the old basis passage (rekor-monitor inside a code
span, and its prose compound tail), removing 2. Net delta +9, for a
like for like body hyphen total of 413. Classes of the delta:
numeric ranges +10, identifiers +1, code -1, prose compound -1.
Cure classes in the new text: required compounds 0, other prose 0.
All new prose was written without hyphenated compounds; the two
compounds that slipped into an intermediate draft (re-measured,
re-enumerated) were cured before the final build. The tool's
heading heuristic count moved 27 to 26; the section and subsection
command lists in the tex are identical between the base and the
revised build (34 commands each, lists diff clean), so the move is
a rendered line wrap artifact of the heuristic, not a lost section.

## Edited sites

Abstract (C3c parenthetical restated as the not decided
disposition). Section 4.4: the C3c introduction gains its ground;
the basis passage is replaced (old scale basis; the express
transition; the landed pilot and the scoped infeasibility; the
sampled grade on the fresh census base; the coverage statement in
the contingency's form; the 50 percent floor and no branch; the
not decided disposition and the rubric ground; the B-R9 carry named
as a carry); the closing paragraph's tail restated so the T rests on
the disposition, not on a route by route costing. Section 4.5: the
C5 precision pointer gains the non discharge sentence. Findings: the
totals paragraph gains the not decided sentence; the enumeration
paragraph restates C3c's scoring. Evidence status table: C3c's
status cell restated. Condensed matrix: caption restated; C3c's
basis cell leads with the not decided disposition and the coverage
statement. Full matrix: C3c's basis cell likewise, with the old
conditional tail removed. Claim wordings table: C3c's bracket gains
the disposition sentence; the score cell stays T. Conclusion: C3c's
clause restated. Appendix on log size: a full rate case paragraph
(the 1,265 derivation, the 1,392 regrade translation, bursts
labelled as bursts, the sustained rates, latency variance,
throttling load and time dependent, the untested 5 to 7 worker band,
no bulk route for the v1 log). Appendix on the retention precision:
a closing paragraph stating the non discharge and the carry in C5's
basis. Historical sites deliberately untouched: the 2026-11-14
rescoring grid, the reliability exercises text, the pre amendment
snapshot, and the variant accounting table and appendix (all still
true, because no grade changed).

## Number audit

Every number in the new text traces to its record. Census figures
(513,599; 220,408; 315 as 231 plus 84; 220,093; 293,191; 42.9
percent; 4,030; the 2026-12-05 census date) trace to
execution/census-run/CENSUS-RESULT.md. Rate figures (47.19; 88.13;
89,820 in 1,019.1 seconds; 326.71; 191.72; 26.8; about 14; about 3.9
and 6.6; 1,265; 1,141; 124; 1,392; 2,958,662,216; about 0.5 s; about
0.85 s; the batch cap of 10; 4 workers) trace to AD12-1 and AD12-3
and the pilot records they rest on. No number appears in the new
text that is not in those records.

## Scope note

This build enacts only the disposition sites the amendments and
ADJUDICATION-v18 name. It does not enact the Steps 2 to 7 repair
packages, the Step 8 agreement pass or freeze, the test 39
restatement, the voice pass, the battery, or the panels. Those run
after this record lands and the parent verifies it, per the tasking.
Nothing was uploaded anywhere. The submitted build and the artifact
mirror were not touched.
