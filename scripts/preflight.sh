#!/usr/bin/env bash
# SAFE CAP+ / MedGuard AI — one-command booth pre-flight.
# Checks code, models, ledger, live API, QR label and build artifacts.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
FAIL=0
ok()   { printf '  [OK]   %s\n' "$1"; }
warn() { printf '  [WARN] %s\n' "$1"; }
bad()  { printf '  [FAIL] %s\n' "$1"; FAIL=1; }

echo "======================================================================"
echo " SAFE CAP+ PRE-FLIGHT  |  root: $ROOT"
echo "======================================================================"

echo "1) Source tree"
[ -f backend/app.py ] && ok "backend/app.py" || bad "backend/app.py missing"
[ -f frontend/src/App.jsx ] && ok "frontend/src/App.jsx" || bad "frontend/src/App.jsx missing"
[ ! -d ciia_6_submission/code ] && ok "no stale submission snapshot" || warn "stale ciia_6_submission/code still present"
[ -f .env ] && warn ".env present — ensure it is git-ignored and has no committed secrets" || ok "no local .env"

echo "2) ML artifacts"
for f in herg_rf_model.pkl dual_stream_tox21_s42.pt dual_stream_clintox_s42.pt dual_stream_bbbp_s42.pt calibration_quantiles.json; do
  [ -f "backend/models/$f" ] && ok "$f" || bad "$f missing"
done

echo "3) Python environment"
python3 - <<'PY' || FAIL=1
import importlib.util, sys
mods = ['flask','flask_cors','jwt','sqlalchemy','rdkit','sklearn','torch','torch_geometric','joblib','redis','flask_limiter']
missing = [m for m in mods if importlib.util.find_spec(m) is None]
if missing:
    print('  [FAIL] missing python modules:', ', '.join(missing)); sys.exit(1)
print('  [OK]   python runtime dependencies present')
PY

echo "4) Unit tests"
if python3 -m unittest discover -s backend/tests >/tmp/medguard_unittest.log 2>&1; then
  ok "backend tests ($(grep -oE 'Ran [0-9]+ tests' /tmp/medguard_unittest.log | tail -1))"
else
  bad "backend tests failed — see /tmp/medguard_unittest.log"; tail -20 /tmp/medguard_unittest.log
fi

echo "5) Frontend build"
if (cd frontend && npm run build >/tmp/medguard_build.log 2>&1); then
  ok "npm run build"
else
  bad "frontend build failed — see /tmp/medguard_build.log"; tail -20 /tmp/medguard_build.log
fi

echo "6) Live API (backend on :5000)"
if curl -fsS --max-time 4 http://127.0.0.1:5000/api/health >/tmp/medguard_health.json 2>/dev/null; then
  ok "/api/health"
  python3 - <<'PY'
import json
d=json.load(open('/tmp/medguard_health.json'))
print('  models:', d.get('models'))
PY
  if curl -fsS --max-time 10 http://127.0.0.1:5000/api/audit/verify >/tmp/medguard_audit.json 2>/dev/null; then
    python3 - <<'PY'
import json,sys
d=json.load(open('/tmp/medguard_audit.json'))
print('  audit:', d.get('status'), d.get('verified_records'), '/', d.get('total_records'))
sys.exit(0 if d.get('valid') else 1)
PY
    [ $? -eq 0 ] && ok "audit hash chain" || bad "audit hash chain invalid"
  else
    bad "/api/audit/verify unreachable"
  fi
else
  warn "backend not running — start 'cd backend && python3 app.py' for the live checks"
fi

echo "7) Bottle label QRs"
python3 - <<'PY'
import base64,re
from pathlib import Path
s=Path('ciia_6_submission/PRINTABLE_BOTTLE_LABEL_AND_QR.html').read_text()
uris=re.findall(r'src="data:image/png;base64,([^"]+)"',s)
valid=sum(1 for u in uris if base64.b64decode(u)[:8]==b'\x89PNG\r\n\x1a\n')
print(f'  found {len(uris)} QR images, {valid} valid PNG')
raise SystemExit(0 if valid==2 else 1)
PY
[ $? -eq 0 ] && ok "two scannable label QRs" || bad "label QR problem"

echo "8) Git state"
DIRTY=$(git status --porcelain | wc -l)
[ "$DIRTY" -eq 0 ] && ok "working tree clean" || warn "$DIRTY uncommitted changes"
echo "  branch: $(git branch --show-current)  head: $(git rev-parse --short HEAD)"

echo "======================================================================"
if [ "$FAIL" -eq 0 ]; then echo " PRE-FLIGHT PASSED — ready for the booth"; else echo " PRE-FLIGHT FAILED — resolve the [FAIL] items"; fi
echo "======================================================================"
exit "$FAIL"
