# Report

Figures for the build in this commit. Source: the Federal Register of Legislation (Office of Parliamentary Counsel), the latest compilation of each principal title in force, fetched in December 2026.

## Coverage

| | Constitution | Acts | Legislative instruments |
|---|---:|---:|---:|
| Principal titles in force | 1 | 1,266 | 23,584 |
| Titles read | 1 | 1,266 | 23,584 |
| with numbered provisions | 1 | 1,230 | 4,071 |
| Units (sections, regulations, clauses, items) | 138 | 116,124 | 83,892 |
| of which in force | 137 | 96,275 | 74,573 |
| Subdivisions in force | 105 | 801,200 | 423,463 |
| References read | 0 | 142,793 | 65,386 |
| proved (to a provision that exists and is in force) | 0 | 140,404 | 64,003 |
| of which to another title | 0 | 11,343 | 19,159 |

A unit is a section of an Act (or a clause or item of one of its Schedules), a regulation, rule or section of an instrument, or a section of the Constitution. Units shown repealed are those the endnotes of a compilation list as repealed, renumbered or moved; they are kept so that references to them can be shown to fail. A title with no numbered provisions (most instruments: notices, determinations, single-page orders) is kept as a title and has no units.

**References.** 204,407 cross-references are proved, each by the kernel, to name a provision that exists and is in force (or, where the words show they speak of the law as it stood, to name one that exists). A reference is read only where its target is certain: a reference to "section 12" of the same title, to a named Act, to the Constitution or the Criminal Code; one whose clause names another law, or whose target the words leave open, is left out. A citation repeated in one subdivision is counted, and proved, once. The Constitution cites its own sections in words ("section twenty-four", "the last preceding section"), which the reader of numbered references does not read; the references found in reading it are checked in the rules layer (every provision a rule relies on exists and is in force).

**Rules.** The Constitution only: 424 rules from 137 units, each attached to the subdivision that states it, with an exact quote of its words where one was given (0 quotes not found word for word were dropped). Acts and instruments have no rules layer yet.

| Kind | Rules |
|---|---:|
| power | 139 |
| duty | 58 |
| effect | 54 |
| other | 47 |
| prohibition | 42 |
| procedure | 20 |
| permission | 15 |
| right | 15 |
| definition | 13 |
| establishment | 12 |
| exemption | 6 |
| appropriation | 2 |
| penalty | 1 |

## Faults

530 faults, 501 of them proved from the official structure. Every fault is a `Fault` value in `AuLaw/Faults` (with a theorem that it sits on an existing provision and that its evidence checks) and a line in `data/faults.jsonl`. Every fault was kept only after a reading of its words confirmed it.

| Family | Kind | What | Faults | Proved |
|---|---|---|---:|---:|
| reference | refToInactive | cites law that is repealed, renumbered or moved | 229 | 229 |
| reference | danglingRef | cites something that does not exist | 158 | 158 |
| reference | wrongReference | cites something that exists but cannot be the one meant | 17 | 0 |
| numbering | duplicateDesignation | two subdivisions with one designation | 72 | 72 |
| wording | punctuation | punctuation or parentheses | 42 | 42 |
| wording | wrongWord | wrong word or word form | 2 | 0 |
| outdated | expired | deadline long passed but worded as live | 10 | 0 |

| Corpus | Faults |
|---|---:|
| Constitution | 12 |
| Acts | 258 |
| Legislative instruments | 260 |

Titles with the most faults:

| Title | Faults |
|---|---:|
| [Corporations Regulations 2001](https://www.legislation.gov.au/F2001B00274/latest/text) | 37 |
| [Income Tax Assessment Act 1997](https://www.legislation.gov.au/C2004A05138/latest/text) | 19 |
| [Veterans' Entitlements Regulations 1986](https://www.legislation.gov.au/F1996B00223/latest/text) | 15 |
| [Corporations Act 2001](https://www.legislation.gov.au/C2004A00818/latest/text) | 14 |
| [Social Security Act 1991](https://www.legislation.gov.au/C2004A04121/latest/text) | 14 |
| [Migration Regulations 1994](https://www.legislation.gov.au/F1996B03551/latest/text) | 12 |
| [Commonwealth of Australia Constitution Act](https://www.legislation.gov.au/C2004Q00685/latest/text) | 12 |
| [Fair Work Act 2009](https://www.legislation.gov.au/C2009A00028/latest/text) | 11 |
| [Aged Care Rules 2025](https://www.legislation.gov.au/F2025L01173/latest/text) | 9 |
| [Veterans' Entitlements Act 1986](https://www.legislation.gov.au/C2004A03268/latest/text) | 8 |
| [Australian Education Regulations 2023](https://www.legislation.gov.au/F2023L01020/latest/text) | 7 |
| [Competition and Consumer Act 2010](https://www.legislation.gov.au/C2004A00109/latest/text) | 6 |
| [Higher Education Support Act 2003](https://www.legislation.gov.au/C2004A01234/latest/text) | 6 |
| [Fisheries Levy Act 1984](https://www.legislation.gov.au/C2004A03015/latest/text) | 6 |
| [Wine Australia Regulations 2018](https://www.legislation.gov.au/F2018L00286/latest/text) | 6 |

## Review

The checks found 1,886 candidate faults. Each was read, with the words of the provision, its context, the target and the target's subdivisions and amendment history, and kept only if the reading confirmed it; when in doubt, it was not kept. Most rejections are of three sorts: a reference to a repealed provision made on purpose (a transitional or saving provision, or one speaking of the law as it stood), a reference to another law the clause names in words the checks do not read, and a structure the parser misread. The verdicts and their reasons are in `data/verify/triage.jsonl`.
