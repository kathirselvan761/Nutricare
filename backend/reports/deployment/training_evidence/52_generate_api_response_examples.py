import argparse
import getpass
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError

BASE = 'https://nutricare-new-ml-model.onrender.com'
ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'reports/deployment/combined_test_request.json'
COUNTS = {'food': 28, 'compliance': 8, 'health': 14}
NAMES = {'food': 'food_recommendation', 'compliance': 'dietary_compliance', 'health': 'health_trend'}
INTERPRETATIONS = {'food': 'Synthetic food ordering prediction. Not nutritional suitability.', 'compliance': 'Experimental dietary compliance estimate.', 'health': 'Experimental health trend class. Not a medical diagnosis.'}
ROUTES = (*COUNTS, 'all')

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

OPENER = build_opener(ProxyHandler({}), NoRedirect())


def request(path, payload=None, key=None):
    headers = {'Accept': 'application/json'}
    data = None
    if payload is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(payload, allow_nan=False).encode('utf-8')
    if key is not None:
        headers['Authorization'] = 'Bearer ' + key
    req = Request(BASE + path, data=data, headers=headers)
    try:
        response = OPENER.open(req, timeout=120)
    except HTTPError as exc:
        response = exc
    with response:
        raw = response.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise RuntimeError('Response exceeds capture limit')
        try:
            body = json.loads(raw)
        except ValueError:
            body = None
        return {'captured_at': datetime.now(timezone.utc).isoformat(),
                'endpoint': path, 'method': req.get_method(),
                'http_status': response.code, 'response': body,
                'headers': {h: response.headers.get(h) for h in
                    ('Content-Type', 'Cache-Control', 'X-Content-Type-Options',
                     'X-Frame-Options', 'Referrer-Policy', 'WWW-Authenticate')}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['disabled', 'enabled'], default='disabled')
    args = parser.parse_args()
    enabled = args.mode == 'enabled'
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out = ROOT / 'reports/deployment/api_examples' / (args.mode + '_' + run_id)
    out.mkdir(parents=True, exist_ok=False)
    checks, errors = [], []
    successful = 0
    key = None
    fixture_hash = None
    def save(name, obj):
        (out / name).write_text(json.dumps(obj, indent=2, allow_nan=False), encoding='utf-8')
    def check(name, condition):
        passed = bool(condition)
        checks.append({'check': name, 'passed': passed})
        print(name + ': ' + ('PASS' if passed else 'FAIL'))
        if not passed:
            raise RuntimeError('Verification failed: ' + name)
    def safety(body):
        return (body.get('mode') == 'RESEARCH_ONLY' and
                body.get('clinical_use_allowed') is False and
                body.get('patient_consumption_allowed') is False)
    def verify_safety(body, expected):
        check('Safety configuration', safety(body) and
              body.get('clinical_deployment') == 'NOT APPROVED' and
              body.get('patient_predictions_enabled') is False and
              body.get('research_authentication_required') is True and
              body.get('research_predictions_enabled') is expected)
    def number(x):
        return type(x) in (int, float) and math.isfinite(x)
    def validate(model, body):
        check(model + ' response contract', isinstance(body, dict) and
              body.get('status') == 'SUCCESS' and body.get('model') == NAMES[model] and
              body.get('input_feature_count') == COUNTS[model] and
              body.get('interpretation') == INTERPRETATIONS[model] and safety(body))
        pred = body.get('prediction')
        if model == 'compliance':
            check('Compliance range', number(pred) and 0 <= pred <= 1 and 'probabilities' not in body)
        else:
            labels = [0, 1] if model == 'food' else [0, 1, 2]
            probs = body.get('probabilities')
            check(model + ' class', type(pred) is int and pred in labels)
            check(model + ' probabilities', isinstance(probs, dict) and set(probs) == set(map(str, labels)) and
                  all(number(v) and 0 <= v <= 1 for v in probs.values()) and
                  math.isclose(sum(probs.values()), 1, abs_tol=1e-5))
            check(model + ' class probability consistency', probs[str(pred)] >= max(probs.values()) - 1e-8)
    def reject(model, payload, token, status, detail=None, label=''):
        result = request('/predict/' + model, payload, token)
        body = result['response']
        # Save only expected rejection responses; unexpected responses may contain sensitive data.
        check(model + ' ' + label + ' HTTP ' + str(status), result['http_status'] == status)
        if detail is not None:
            check(model + ' rejection detail', isinstance(body, dict) and body.get('detail') == detail)
        if status == 401:
            check(model + ' Bearer challenge', (result['headers']['WWW-Authenticate'] or '').lower() == 'bearer')
        errors.append({'test': label, **result})
    print('NUTRICARE AI - STEP 52 - CLOUD RESPONSE VERIFICATION')
    print('Mode:', args.mode, '\nReports:', out)
    completed = False
    try:
        public = {}
        for name, path in [('status', '/'), ('health', '/health'), ('safety', '/safety'), ('models', '/models')]:
            r = request(path)
            check(path + ' HTTP 200', r['http_status'] == 200 and isinstance(r['response'], dict))
            public[name] = r['response']
            save('api_' + name + '.json', r)
            if name == 'health':
                for h, v in [('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff'), ('X-Frame-Options', 'DENY'), ('Referrer-Policy', 'no-referrer')]:
                    check(h, r['headers'][h] == v)
        root, health, models = public['status'], public['health'], public['models']
        check('API version and mode', root.get('version') == '1.2.0' and root.get('status') == 'RUNNING' and root.get('mode') == 'RESEARCH_ONLY' and root.get('clinical_use_allowed') is False and root.get('research_predictions_enabled') is enabled)
        check('Health', health.get('status') == 'healthy' and health.get('loaded_models') == 3 and health.get('total_models') == 3 and health.get('failed_models') == 0 and health.get('clinical_use_allowed') is False)
        check('Model inventory', models.get('total_models') == 3 and models.get('loaded_models') == 3 and models.get('total_input_features') == 50 and models.get('clinical_use_allowed') is False and all(models.get('models', {}).get(NAMES[m], {}).get('feature_count') == c and models['models'][NAMES[m]].get('status') == 'LOADED' and models['models'][NAMES[m]].get('clinical_use_allowed') is False for m,c in COUNTS.items()))
        verify_safety(public['safety'], enabled)
        raw = FIXTURE.read_bytes()
        fixture_hash = hashlib.sha256(raw).hexdigest()
        fixture = json.loads(raw)
        check('Fixture structure', isinstance(fixture, dict) and fixture.get('synthetic_data') is True and set(fixture) == {'synthetic_data', *COUNTS} and all(isinstance(fixture[m], dict) and len(fixture[m]) == c for m,c in COUNTS.items()))
        if input('Confirm inspected fixture contains synthetic data only [yes/no]: ').strip().lower() != 'yes':
            raise RuntimeError('Synthetic provenance not confirmed')
        payloads = {m: {'synthetic_data': True, 'features': fixture[m]} for m in COUNTS}
        payloads['all'] = fixture
        if not enabled:
            for m in ROUTES:
                reject(m, payloads[m], None, 403, 'Research predictions are disabled', 'disabled')
        else:
            if input('Owner authorization, rotated secret and isolated research test window confirmed [yes/no]: ').strip().lower() != 'yes':
                raise RuntimeError('Authorization not confirmed')
            key = getpass.getpass('Render research API key: ')
            if len(key) < 32 or not key.isascii() or any(c.isspace() for c in key):
                raise RuntimeError('Invalid key format')
            for m in ROUTES:
                reject(m, payloads[m], None, 401, 'Research API key required', 'missing key')
                reject(m, payloads[m], 'invalid-research-test-key', 401, 'Invalid research API key', 'invalid key')
            for m in ROUTES:
                reject(m, {**payloads[m], 'synthetic_data': False}, key, 403, label='synthetic flag false')
                reject(m, {**payloads[m], 'synthetic_data': 'true'}, key, 422, label='strict Boolean')
            for m in ROUTES:
                r = request('/predict/' + m, payloads[m], key)
                check(m + ' successful prediction', r['http_status'] == 200 and isinstance(r['response'], dict))
                body = r['response']
                if m == 'all':
                    check('Combined response', body.get('project') == 'NutriCare AI' and body.get('status') == 'SUCCESS' and safety(body))
                    for sub in COUNTS:
                        validate(sub, body.get(NAMES[sub]))
                else:
                    validate(m, body)
                save(('combined' if m == 'all' else m) + '_response.json', r)
                successful += 1
            verify_safety(request('/safety')['response'], True)
        completed = True
    except Exception as exc:
        print('STOPPED:', type(exc).__name__)
        if isinstance(exc, RuntimeError):
            print(str(exc))
    finally:
        key = None
        save('error_responses.json', errors)
        save('api_response_verification_summary.json', {
            'mode': args.mode, 'api': BASE, 'run_id': run_id,
            'fixture_sha256': fixture_hash, 'completed': completed,
            'checks': checks, 'total_checks': len(checks),
            'passed': sum(c['passed'] for c in checks),
            'failed': sum(not c['passed'] for c in checks),
            'successful_post_endpoints': successful,
            'clinical_approval_established': False,
            'restore_disabled_required': enabled})
        print('Successful POST endpoints:', successful)
        print('Status:', 'PASS' if completed else 'INCOMPLETE_OR_FAILED')
        print('Reports:', out)
        if enabled:
            print('ACTION REQUIRED: Restore ENABLE_RESEARCH_PREDICTIONS=false in Render and verify /safety after deployment.')
    return 0 if completed else 1

if __name__ == '__main__':
    raise SystemExit(main())
