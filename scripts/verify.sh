#!/usr/bin/env bash
# verify.sh          : two runs must be byte-identical, match the committed receipt, and pass the gate.
# verify.sh --selftest: 4 planted defects must each turn the gate RED; a clean control must stay GREEN.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/ab-verify.XXXXXX")"
cleanup() { python3 "$HERE/scripts/plant_defect.py" cleanup "$TMP" || true; }
trap cleanup EXIT

verify() {
  local rc=0
  python3 "$HERE/harness.py" --out "$TMP/run1" --gate >"$TMP/gate.log" 2>&1 || rc=$?
  cat "$TMP/gate.log"
  if [ "$rc" -ne 0 ]; then
    echo "verify: RED (gate rc=$rc)"
    return 1
  fi
  python3 "$HERE/harness.py" --out "$TMP/run2" >/dev/null
  if ! cmp -s "$TMP/run1/results.json" "$TMP/run2/results.json"; then
    echo "verify: RED (results.json differs between runs)"
    return 1
  fi
  if ! cmp -s "$TMP/run1/results.sha256" "$TMP/run2/results.sha256"; then
    echo "verify: RED (receipt differs between runs)"
    return 1
  fi
  if ! cmp -s "$TMP/run1/results.sha256" "$HERE/results.sha256"; then
    echo "verify: RED (receipt differs from committed results.sha256)"
    return 1
  fi
  echo "verify: GREEN (gate green, two runs byte-identical, receipt $(cut -c1-16 "$TMP/run1/results.sha256"))"
}

# case <label> <defect-or-empty> <expected breach text-or-empty>
case_run() {
  local label="$1" defect="$2" expect="$3" work rc=0
  work="$TMP/case-$label"
  mkdir -p "$work"
  cp "$HERE"/*.py "$HERE/thresholds.json" "$work"/
  if [ -n "$defect" ]; then
    python3 "$HERE/scripts/plant_defect.py" plant "$work" "$defect" || { echo "selftest: $label plant failed"; return 1; }
  fi
  python3 "$work/harness.py" --out "$work/out" --gate >"$work/log" 2>&1 || rc=$?
  if [ -z "$defect" ]; then
    if [ "$rc" -eq 0 ] && grep -q "GATE: GREEN" "$work/log"; then
      echo "selftest: control GREEN as expected"
      return 0
    fi
    echo "selftest: control should be GREEN, rc=$rc"
    return 1
  fi
  if [ "$rc" -eq 1 ] && grep -q "GATE: RED" "$work/log" && grep -q "$expect" "$work/log"; then
    echo "selftest: $label RED as expected ($expect)"
    return 0
  fi
  echo "selftest: $label should be RED on $expect, rc=$rc"
  return 1
}

selftest() {
  local pass=0 total=5
  case_run control "" "" && pass=$((pass + 1))
  case_run kag-path-dropped kag_path_dropped "strategies.kag.provenance" && pass=$((pass + 1))
  case_run cag-stale-key cag_stale_key "strategies.cag.freshness" && pass=$((pass + 1))
  case_run rag-topk-off-by-one rag_topk_off_by_one "strategies.rag.topk_ok" && pass=$((pass + 1))
  case_run groundedness-disabled groundedness_disabled "scorer_probe" && pass=$((pass + 1))
  echo "selftest: $pass/$total"
  [ "$pass" -eq "$total" ]
}

case "${1:-}" in
  --selftest) selftest ;;
  "") verify ;;
  *) echo "usage: verify.sh [--selftest]" >&2; exit 2 ;;
esac
