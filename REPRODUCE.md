# Reproduce

## Check the proofs

```
lake build            # every theorem, checked by Lean's kernel
tools/audit.sh        # no sorry, no native_decide, no axiom declarations; prints the axioms behind sample theorems
```

The full build compiles a few thousand modules; with four parallel workers it wants about 12 GB of memory.
`tools/run_lake.sh <log>` retries the build (lake resumes) if a worker is killed.

## Rebuild the generated layers

Sources (none are kept in this repository; all are from the Federal Register of Legislation, whose API and text pages
need no key):

```
# the titles in force (Constitution, Acts, legislative instruments), and every Act ever made (to read names)
python3 - <<'EOF'
import json, urllib.request, urllib.parse
A = 'https://api.prod.legislation.gov.au/v1/titles'
def page(flt, skip):
    q = {'$filter': flt, '$select': 'id,name,isPrincipal,isInForce,collection,subCollection,status,year,number,makingDate,seriesType',
         '$top': '500', '$skip': str(skip), '$orderby': 'id'}
    return json.load(urllib.request.urlopen(A + '?' + urllib.parse.urlencode(q, quote_via=urllib.parse.quote)))['value']
for out, flts in (('src/frl/titles_inforce.jsonl', [f"collection eq '{c}' and isInForce eq true" for c in ('Constitution', 'Act', 'LegislativeInstrument')]),
                  ('src/frl/titles_all.jsonl', ["collection eq 'Act'"])):
    with open(out, 'w') as f:
        for flt in flts:
            skip = 0
            while v := page(flt, skip):
                for t in v: f.write(json.dumps(t) + '\n')
                skip += len(v)
EOF
# the latest compilation of each principal title in force (one HTML document a volume)
python3 tools/frl_fetch.py src/frl/titles_inforce.jsonl src/frl Constitution
python3 tools/frl_fetch.py src/frl/titles_inforce.jsonl src/frl Act 6
python3 tools/frl_fetch.py src/frl/titles_inforce.jsonl src/frl LegislativeInstrument 6
```

Then:

| Step | Command | Output |
|---|---|---|
| Structure | `python3 tools/frl_parse.py src/frl build` | `build/{Constitution,Act,LegislativeInstrument}.jsonl` |
| References | `python3 tools/frl_refs.py build src/frl/titles_all.jsonl` | `build/refs.jsonl` |
| Candidate faults | `python3 tools/frl_faults.py build candidates` | `build/candidates.jsonl` |
| Rules of the Constitution | `python3 tools/gen_rules.py build . data/readings/const.jsonl` | `AuLaw/Rules/Const.lean`, `build/const_reading_faults.jsonl` |
| Faults kept | `python3 tools/frl_faults.py build keep data/verify/triage.jsonl` | `build/faults.jsonl` |
| Lean | `python3 tools/gen_lean.py build .` | `AuLaw/Const`, `AuLaw/Act`, `AuLaw/Instr`, `AuLaw/Faults`, roots |
| Results | `python3 tools/export_results.py build .` | `results/`, `data/faults.jsonl`, the README's results section |
| Report | `python3 tools/report.py build .` | `REPORT.md`, `visualisations/` |

The structure, the references and every candidate follow from the official text by these programs alone. Two inputs
are judgments, kept in `data/`: the review of each candidate fault (`data/verify/triage.jsonl`: kept or not, and why),
and the reading of the Constitution (`data/readings/const.jsonl`: the rules of each subdivision and the faults found in
reading, each fault confirmed by a second reading recorded in `data/verify/triage.jsonl`). A judgment carries over to a
later parse when the candidate's identifier (a hash of its kind, the citing provision, the target and the words) is the
same.

The compilations change as Parliament amends the law. A later fetch gives later compilations; the candidate
identifiers of unchanged provisions stay the same, and new candidates need review before they are kept.
