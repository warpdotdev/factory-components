#!/usr/bin/env python3
"""Preview or apply a repository-owned ruleset for Warp-hosted shared objects."""
import argparse
import json
import subprocess

REPO = 'warpdotdev/shared-factory-components'


def ruleset(branch, validator_app):
    if branch not in ('main', 'release') or validator_app <= 0:
        raise ValueError('select main/release and verified positive GitHub App IDs')
    checks = [
        {'context': 'warp/shared-factory-object-validation', 'integration_id': validator_app},
    ]
    if branch == 'release':
        checks.append({'context': 'Release excludes test shared objects', 'integration_id': 15368})
    policy = {
        'name': 'Warp-hosted shared objects ' + branch,
        'target': 'branch',
        'enforcement': 'active',
        'bypass_actors': [],
        'conditions': {'ref_name': {'include': ['refs/heads/' + branch], 'exclude': []}},
        'rules': [
            {'type': 'deletion'}, {'type': 'non_fast_forward'},
            {'type': 'pull_request', 'parameters': {
                'required_approving_review_count': 1,
                'dismiss_stale_reviews_on_push': False,
                'require_code_owner_review': False,
                'require_last_push_approval': False,
                'required_review_thread_resolution': False,
                'require_extra_approval_for_unattributed_changes': True,
                'allowed_merge_methods': ['squash'],
            }},
            {'type': 'required_status_checks', 'parameters': {
                'strict_required_status_checks_policy': True,
                'do_not_enforce_on_create': branch == 'main',
                'required_status_checks': checks,
            }},
        ],
    }

    if branch == 'main':
        policy['rules'].append({'type': 'required_linear_history'})
    return policy


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--branch', choices=['main', 'release'], required=True)
    parser.add_argument('--validator-app-id', type=int, required=True)
    parser.add_argument('--apply', action='store_true', help='Write rules; otherwise only print the policy')
    args = parser.parse_args()
    policy = ruleset(args.branch, args.validator_app_id)
    if not args.apply:
        print(json.dumps(policy, indent=2))
    else:
        existing = json.loads(subprocess.check_output(['gh', 'api', '--paginate', '--slurp', f'repos/{REPO}/rulesets']))
        matches = [rule for page in existing for rule in page if rule['name'] == policy['name'] and rule['source_type'] == 'Repository']
        if len(matches) > 1:
            raise SystemExit('multiple matching rulesets; resolve before applying')
        path = f'repos/{REPO}/rulesets'
        method = 'POST'
        if matches:
            path += '/' + str(matches[0]['id'])
            method = 'PUT'
        subprocess.run(['gh', 'api', path, '--method', method, '--input', '-'], input=json.dumps(policy).encode(), check=True)
