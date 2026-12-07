# Corrections record — objective errors only (2026-12-05)

Scope: the three objective defects named from
`fix-round-3-2026-12-05/COLD-READ-3.md` (stops S3, S5, S8). The
cold-read loop is stopped by its stop rule; no cold read was re-run
for these corrections, and nothing else was edited.

Base build: working-copy PDF sha256 0dd5e399…, tex sha256
486edc7d… (pre-edit snapshot kept as
`working-copy/main-popets-draft.tex.pre-corrections`).

## Correction 1 — S3: decisions count cross-reference (Section 3)

Section 3 twice located the decisions count in Section 6; the count
stands in Section 5 ("Four of the 27 rows are decided, all with a
yes: the V rows"). Three references corrected, all in Section 3:

- "by the decisions count of Section 6" → "of Section 5"
  (second rule paragraph);
- "It is not a decision in the sense of Section 6's count" →
  "Section 5's count" (same paragraph);
- "it is not a decision in the sense of Section 6's decisions
  count" → "Section 5's decisions count" (acceptance line,
  "Decided (V)").

Rendered verification (plain pdftotext extraction,
`working-copy/rendered-corrections.txt`): "decisions count of
Section 5" ×1, "Section 5's count" ×1, "Section 5's decisions
count" ×1; zero remaining occurrences of "decisions count of
Section 6", "Section 6's count", or "Section 6's decisions count".
Other "Section 6" references in the paper (Daly et al.'s Section
6.3; recommendation (3) in Section 6) do not name the decisions
count and were not touched.

## Correction 2 — S5: leaked register label (Section 4.4)

"The blocker this leaves open, the retention claim's missing age
stratification (carried in the revision record as B-R9), carries
whole for the remainder" → "(carried forward as an open item from
this revision)". The internal label "B-R9" and the phrase "the
revision record" are gone; the sentence still states the carry and
that the item is not settled (the following clause, unchanged,
reads "it is named here as a carry, not a closure").

Rendered verification: zero occurrences of "B-R9" and zero of
"revision record" in the whole rendered text (the label occurred
only at this one site); the replacement sentence verified present
in Section 4.4.

## Correction 3 — S8: heading for the deferred tables

Tables 3 to 13 are floats that print after Appendix P with nothing
identifying them as the Appendix B material the text cites. Added
as the last text element before `\end{document}`, so it prints in
printed order immediately before the run:

- Heading: "Tables of Appendix B" (unnumbered section heading; no
  appendix letter or number is created or changed).
- Lead-in: "The tables of Appendix B are printed here, in
  numerical order, Tables 3 to 13: the full audit matrix and its
  continuations, the claim wordings as scored, the agreement
  tables, and the supporting tables the appendices cite as
  Appendix B material."

Rendered verification: the heading prints on page 23, at the end
of Appendix P (whose heading is on page 22), and Table 3 opens the
run on page 24.

## Invariants

- Tex diff against the pre-edit snapshot is exactly the four
  changes above (Section 3 line, acceptance-line line, Section 4.4
  line, added heading block). No printed number, table value, or
  claim changed; the only numeral altered is the corrected
  cross-reference itself (Section 6 → Section 5, three times).
- Pages: 33 total, References open on page 13, body 12 — identical
  to the build of record (33 total, body 12 per the fix-round-3
  record).
- Census (`~/workspace/tools/census_recount.py` on
  `rendered-corrections.txt`, filed as
  `working-copy/census-recount-corrections.txt`; direct character
  counts on the same extraction): em-dash 0; section sign 0;
  AI-tell 0; prose symbols 18 (unchanged); en-dash 33 (unchanged).
  Recount hyphen total 389 against the base build's 391, delta −2
  reconciled: −1 is the text itself (the removed token "B-R9",
  identifiers class; the tex-level hyphenated-token diff against
  the snapshot is exactly that one token, 457 → 456 hyphen
  characters in hyphenated tokens, and the added lead-in contains
  no hyphenated token); −1 is recount zoning/reflow, the same
  effect class the fix-round-3 record documented for its round.
- AI Use statement byte-identical: untouched in the tex (outside
  every diff hunk), and its rendered extraction matches the base
  build's exactly.
- C3c letter untouched. Test-61 untouched. Nothing uploaded.

## Test 57 standing

Test 57 stands FAIL on the last landed cold read
(`fix-round-3-2026-12-05/COLD-READ-3.md`, 8 reader stops). These
corrections repair three objective defects that record named;
they are not a cold-read cure and do not close test 57. No cold
read was re-run.

## Corrected build

- PDF sha256 b38ce20da6c54191c9b78cc3f24a5a5a72e4a94a4c7fc6ea216ff45f3dcb9874
- Tex sha256 3fb337be30223b5456e02d8c3df55da3e5a3c6647b3a48edd1ce8510f9196d67
- 33 pages total; body 12 (References open on page 13).
- Build route: `working-copy/build-env.sh`, three pdflatex passes,
  all exit 0 (logs `build-corr-pass1..3.log`).
