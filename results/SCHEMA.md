# Columns

Every file in `results/` with faults has these columns, one fault a row.

- `id`: stable identifier (hash of kind, citing provision, target and words)
- `corpus`: `constitution`, `act` (an Act of the Commonwealth Parliament) or `instrument` (a legislative instrument)
- `family`: reference, numbering, wording, logic or outdated (see the README)
- `kind`: the kind of fault within its family (`AuLaw.FaultKind`)
- `basis`: `proved` (a Lean theorem checks the structural fact from the official structure; the fault was also confirmed by a reading of its words), `mechanical` (found by a fixed check and confirmed by a reading, not proved) or `reading` (found in a close reading of the Constitution and confirmed by a second reading; the provision and the words quoted are checked against the official text, the judgment is not)
- `citation`: where the faulty words are, as a reader would cite it
- `provision_id`: the identifier of that subdivision in the model (`/au/act/<register id>/<unit>/<path>`)
- `official_url`: the compilation on the Federal Register of Legislation
- `words`: the words, quoted from the compilation
- `target_citation`: what the words cite, for a reference fault
- `target_id`: its identifier in the model
- `explanation`: one line for a reader
- `review`: the reason the second reading gave for keeping it
- `in_force`: whether the provision with the fault is in force (always true: only law in force is read)
- `title_id`: the register identifier of the Act or instrument (C... for an Act, F... for an instrument)
- `title`: its name
- `lean_decl`: the Lean declaration of the fault
- `lean_file`: the Lean file that declares and checks it

The review of every candidate, kept or not, with its reason: `data/verify/triage.jsonl` (`id`, `verdict`: `fault` or `not`, `reason`).
