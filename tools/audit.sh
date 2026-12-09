#!/bin/bash
# What the proofs rest on. Fails if any Lean file uses sorry or native_decide, or declares an axiom; then prints, for one
# theorem of each layer, the axioms it depends on (expected: none, or only propext / Classical.choice / Quot.sound).
set -e
cd "$(dirname "$0")/.."
if grep -rnE '\bsorry\b|native_decide|^\s*axiom\s|implemented_by|@\[extern' --include=*.lean AuLaw AuLaw.lean; then
  echo "FAIL: forbidden construct found"; exit 1
fi
echo "no sorry, native_decide, axiom, implemented_by or extern in $(find AuLaw -name '*.lean' | wc -l) files"
imports=""; prints=""
pick() {  # the first file under $1 with a theorem, and that theorem
  local f; f=$(grep -l '^theorem ' $(find "$1" -name '*.lean' 2>/dev/null | sort) 2>/dev/null | head -1) || true
  [ -z "$f" ] && return
  local ns th; ns=$(grep -m1 '^namespace ' "$f" | cut -d' ' -f2)
  th=$(grep -m1 -oE '^theorem [A-Za-z0-9_]+' "$f" | cut -d' ' -f2)
  imports="$imports $(echo "${f%.lean}" | tr / .)"; prints="$prints
#print axioms $ns.$th"
}
for d in AuLaw/Act/C2004A00818 AuLaw/Instr AuLaw/Rules AuLaw/Faults/DanglingRef AuLaw/Faults/RefToInactive AuLaw/Faults/Punctuation AuLaw/Loopholes.lean; do pick "$d"; done
for ix in AuLaw/Const/Index.lean AuLaw/Act/C2004A00818/Index.lean; do
  [ -f "$ix" ] && imports="$imports $(echo "${ix%.lean}" | tr / .)" && prints="$prints
#print axioms $(grep -m1 '^namespace ' "$ix" | cut -d' ' -f2).index"
done
out=$(mktemp --suffix=.lean)
{ for m in $imports; do echo "import $m"; done; echo "$prints"; } > "$out"
sed 's/^/  /' "$out"
lake env lean "$out"
