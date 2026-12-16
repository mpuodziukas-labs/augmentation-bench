#!/bin/bash
# Planted-failure demo for the README first screen: runs on a scratch copy or a temp file,
# never edits the tree. Expected exit code: 1.
s=$(mktemp -d "${TMPDIR:-/tmp}/it.XXXXXX") && cp *.py thresholds.json "$s"/ && python3 scripts/plant_defect.py plant "$s" kag_path_dropped && python3 "$s/harness.py" --out "$s/out" --gate
