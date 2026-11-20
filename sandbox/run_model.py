#!/usr/bin/env python3
"""Run the agent's /app/work/model.py on a file of policies; always writes an output file.

Usage: python3 /opt/simbench/run_model.py POLICIES.json OUTPUT.json
Output: {"q0": {"employment": [...], ...}, ..., "_errors": {"q3": "message", ...}}
"""
import importlib.util
import json
import math
import sys
import traceback

OUTCOMES = ['employment', 'low_skill_employment', 'jobs', 'wage', 'firms']
policies = json.load(open(sys.argv[1]))
if isinstance(policies, list):
    policies = {f'q{i}': p for i, p in enumerate(policies)}
out, errors = {}, {}
try:
    sys.path.insert(0, '/app/work')
    spec = importlib.util.spec_from_file_location('model', '/app/work/model.py')
    model = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(model)
except Exception:
    errors['_import'] = traceback.format_exc(limit=3)
    model = None
for key, policy in policies.items():
    if model is None:
        break
    try:
        result = model.predict(json.loads(json.dumps(policy)))
        clean = {}
        for name in OUTCOMES:
            values = [float(v) for v in result[name]]
            if len(values) != policy['years'] or not all(math.isfinite(v) for v in values):
                raise ValueError(f'{name}: expected {policy["years"]} finite values')
            clean[name] = values
        out[key] = clean
    except Exception:
        errors[key] = traceback.format_exc(limit=3)
out['_errors'] = errors
json.dump(out, open(sys.argv[2], 'w'), indent=1)
print(f'{len(policies) - len([k for k in errors if k != "_import"]) - (len(policies) if "_import" in errors else 0)} of {len(policies)} policies answered')
for key, message in errors.items():
    print(f'{key}: {message.strip().splitlines()[-1]}')
