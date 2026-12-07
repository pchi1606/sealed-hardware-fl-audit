# S3 revision round: page-fit cure on the Steps 9 to 12 build

Filed 2026-12-05. Base for this cure: the Steps 9 to 12 revised
build (PDF ba5d788f, tex 2ad6e477; BUILD-RECORD-STEPS9-12.md),
which stood at 32 pages total with the References opening on
page 14, body 13 against the 12 page body limit. The overflow's
cause, the prescribed Section 4.4 disposition text, is protected
and was not touched, nor were the coverage statement or the
scoped infeasibility statement.

## Outcome

Revised PDF sha256:
af3ae26cf061b51a58229d5cf426d372f06158f4e1d130763b2b4960ebbb4030
Revised tex sha256:
930cf27d9e8fced6e72aee8987d92ddce4cef18d00dcb0d86f2d528d5db102a4
Total pages: 32.
References open on page 13, so body pages are 12 on the track's
own measure. The body limit is met.

Build route unchanged (working-copy/build-env.sh, three
pdflatex passes, all exit 0; logs build-pagefit1-pass1..3.log).
Pre-cure snapshot kept at working-copy/main-popets-draft.tex.pre-pagefit
(sha256 2ad6e477, the Steps 9 to 12 tex). Edit script:
working-copy/apply_pagefit_edits.py; every edit asserted to
match exactly once before substitution. No unresolved
cross-references in the rendered text.

## Recovery items applied (plan-carried only)

A1 (Step 6(a), CL-16): the variant arithmetic leaves the
abstract: the envelope arithmetic, the envelope definition, the
strict line derivation, and the pre-amendment snapshot
arithmetic are deleted from the abstract. Every number in the
deleted text remains printed in the paper: the envelope counts
2--5 and 3--5 in Appendix C (and 3--5 in the Discussion
opening), the strict line 4/8/15 and the snapshot 3/10/12 in
Appendix C. The abstract keeps the distribution itself and the
plain-terms sentence.

A2 (Step 7(d), B-R20): the amendment-history sentences leave
the abstract ("One of the four is amendment raised..." and the
blinded-repetition confirmation sentence). Their substance
prints in Appendix C (the two amendment raised scores, the
frozen procedures, the 2026-11-16 blinded repetition) and the
history appendix.

A3 (Step 6(f)): the abstract's rescoring mention now carries
no agreement statistic and no per-scorer agreement counts: it
states the blind rescoring, that no scorer graded any row
lower than published, and that adjudication sustained all 29
published scores. Every assertion in the replacement is in
the sentence it replaces; the counts (29/29, 28/29, 25/29,
20/29) and Fleiss' kappa = 0.710 remain printed in Section 3
(and the appendix rescoring grid, untouched).

F1 (Step 6(b)): the variant envelope clause leaves the
Section 5 opening paragraph; the counts remain printed in
Appendix C.

F2 (Step 6(b), CL-16): the Section 5 opening accounting block
moves to Appendix C verbatim: the two-table reconciliation
(29 rows at 4/10/15; the two merges; 4/10/13 over 27), the
extracted-conjunct counterfactual totals (4 V / 10 P / 14 T
over 28 condensed; 4/10/16 over 30 full), and the merge rule
statement, inserted as one paragraph after Appendix C's
opening bounds paragraph. Only the block's closing pointer
sentence is deleted outright; its content (the branch by
branch accounting's location and the 432 stacks) prints in
Appendix C itself.

Number audit: each deleted or moved number was re-verified
present in the final rendered text at its surviving site
(envelope 2--5 and 3--5, strict line, snapshot 3/10/12,
rescoring counts and kappa, both counterfactual totals, the
432 stacks, the 2026-11-16 confirmation). No printed number,
table value, or claim was altered; deletions removed only
text whose full content prints elsewhere in the same build,
and the move relocated text verbatim.

## Recovery items skipped, with reasons

Tier 2 items not needed once the fit was achieved (left
un-enacted, still available): the Discussion opening
accounting paragraph (the Step 5 / Step 7(c) site); the
Conclusion's amendment-history clauses; the Section 3
"at this revision" present-tense rewrites (Step 7(d)).

Step 2's band-table recovery: not applicable. No band table
prints in the body of the revised build; Section 4.5 carries
none.

Step 6 contingency's second tier (Step 7(f)'s coverage
passage moves to an appendix): not applicable. The Steps 9
to 12 build added no such passage to the body, and the fit
was achieved without it.

Step 7(d) at Section 4.1 ("the October string scan's non
detection is superseded, and we flag the correction"):
skipped as a space item; its present-tense rewrite is the
same length, so its space yield is zero, and it sits inside
a findings passage.

Step 7(e) limitations consolidation: skipped. It is a
paired-review package requiring a sentence-by-sentence
checklist diff, and several scattered limitation sentences
are load-bearing inside the Findings residual enumeration's
bases; moving them risks altering claim support. Not needed
once the page was recovered by the items above.

Step 6(a)'s full abstract rewrite in the referee F2 order,
and Step 5(d)'s CL-16 two-number headline form: content
restructures beyond a space cure (the two-number form would
rewrite headline sentences at every site). Skipped and
named, per the cure's constraints.

## Text census on the cured build

Tool: ~/workspace/tools/census_recount.py on the final PDF
(output at working-copy/census-recount-pagefit.txt), plus
direct character counts on the pdftotext output.

Em-dashes (U+2014): 0.
Section signs (U+00A7): 0.
AI-tell count (tool): 0.
Prose symbol count (tool): 18, unchanged.
Hyphens: the tool's raw total is 411 against the pre-cure
474; the two figures are not like for like (the zoning moved
with the pagination, as in the Steps 9 to 12 record). The
like for like figure is the tex level delta between the
pre-cure snapshot and the cured tex, fully reconciled:
615 to 603 hyphen characters (delta minus 12) and 41 to 37
en-dash pairs (delta minus 4 pairs, which are 8 of the 12
characters). The whole delta sits in the numeric ranges
class: the en-dash pairs are the ranges 2--5 and 3--5, each
deleted at two sites (abstract A1, Findings F1), and the
remaining 4 single hyphens are the date token 2026-11-04
printed twice in the deleted abstract history sentences
(A2). The Appendix C relocation is hyphen neutral (the moved
text contains no hyphens and was carried character exact).
No prose compound, identifier, or code hyphen was touched;
no hyphen was added anywhere.

Nothing was uploaded anywhere. The base build and the
submitted build were not edited; all work is on the working
copy.
