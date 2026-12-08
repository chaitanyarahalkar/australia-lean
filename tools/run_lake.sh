#!/bin/bash
# Build the Lean package, retried (lake resumes) until it succeeds or three passes fail.
# Usage: run_lake.sh <log> [lake targets...]
# LAKE_WRAP, if set, is put in front of `lake` (for example a command that bounds the build's memory).
cd "$(dirname "$0")/.."; export PATH=$HOME/.elan/bin:$PATH
LOG=$1; shift
for pass in 1 2 3; do
  echo "PASS $pass $(date +%T)" >> "$LOG"
  $LAKE_WRAP lake build "$@" >> "$LOG" 2>&1
  rc=$?
  echo "EXIT $rc" >> "$LOG"
  [ $rc = 0 ] && break
done
exit $rc
