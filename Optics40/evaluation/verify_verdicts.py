"""Check published final scores and review summaries. No solver, network or model calls."""
from pathlib import Path
from decimal import Decimal
import csv
import re
import argparse
import hashlib


def require(test, message):
    if not test:
        raise ValueError(message)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--results', type=Path, default=Path(__file__).resolve().parents[1]/'results')
    base = cli.parse_args().results

    def table(name):
        with (base / (name+'.csv')).open(encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))

    def index(name, n):
        rows = table(name)
        d = {(r['question'],r['model_key']):r for r in rows}
        require(len(d) == len(rows) == n, name)
        return d

    x = index('trials', 400)
    rev = index('review_30', 30)
    models = {r['model_key'] for r in table('models')}
    tasks = [str(i) for i in range(1, 41)]
    require([(r['number'], r['question']) for r in table('tasks')] == [(q, q) for q in tasks], 'Task numbering')
    require(len(models)==10 and x.keys()=={(q,m) for q in tasks for m in models}, 'Coverage')
    require(rev.keys()=={(q,m) for q in ('37','39','40') for m in models}, 'Review coverage')

    # Bind the reported decisions without embedding preliminary grades.
    fields = (
        'number question model_key model_label model_id '
        'harness harness_version configured_effort effective_score review_note_en '
        'artifact_files verifier_files audit_category audit_reason_en audit_check_en '
        'config_timeout_seconds solve_seconds verify_seconds wall_seconds input_tokens '
        'cached_input_tokens output_tokens reasoning_output_tokens known_total_tokens settled_requests '
        'unknown_or_violation '
    ).split()
    require(list(next(iter(x.values()))) == fields, 'Unexpected trial fields')
    require(list(next(iter(rev.values()))) ==
            ['question', 'model_key', 'effective_score', 'grid_min', 'grid_max', 'reason_en'],
            'Unexpected review fields')
    require(all(None not in r and None not in r.values() for r in [*x.values(), *rev.values()]),
            'Incomplete or extra fields')
    expected_files = {'trials.csv', 'review_30.csv', 'by_task.csv', 'by_model.csv',
                      'by_dimension.csv', 'tasks.csv', 'dimensions.csv', 'models.csv', 'matrix.svg'}
    require({f.name for f in base.iterdir()} == expected_files, 'Unexpected release contents')
    require(all(f.is_file() and not f.is_symlink() for f in base.iterdir()), 'Unexpected file type')
    digest = hashlib.sha256()
    for key in sorted(x):
        r = x[key]
        score = r['effective_score']
        require(r['number'] == key[0] and score in ('0', '1'), key)
        digest.update(('\t'.join((*key, score)) + '\n').encode('utf-8'))
        if key in rev:
            require(r['review_note_en'].strip(), key)
        if r['audit_category'] != 'other':
            require(score == '0' and r['audit_check_en'].strip(), key)
    require(digest.hexdigest() == '085d83cf01bd961bbeb83a7d574c3a2866e05c700efa1d025590a78c15bd1dba',
            'The final score matrix differs from the published results')
    require(sum(bool(r['review_note_en']) for r in x.values()) == 41, 'Review coverage')

    for key, r in rev.items():
        original=x[key]
        require((r['effective_score'],r['reason_en'])==
                (original['effective_score'],original['review_note_en']),key)
        if r['grid_max']:
            require(key[0]=='37' and all(re.fullmatch(r'\d+\.\d+%',r[k]) for k in ('grid_min','grid_max')),key)
            low, high = [Decimal(r[k][:-1]) for k in ('grid_min','grid_max')]
            require(low<=high and (high<=Decimal('0.60'))==(r['effective_score']=='1'),key)
    require(sum(bool(r['grid_max']) for r in rev.values())==5,'Grid reviews')
    expected = {'37': 2, '39': 0, '40': 2}
    for q in expected:
        require(sum(int(rev[q,m]['effective_score']) for m in models)==expected[q],q)
    totals=table('by_task')
    require([(r['number'], r['question']) for r in totals] == [(q, q) for q in tasks], 'Task summary')
    for t in totals:
        q=t['question']
        require(sum(int(x[q,m]['effective_score']) for m in models)==int(t['passed']),q)
    print('Verified 400 final scores, 40 task totals, 41 review notes and the 30-row review table.')


if __name__=='__main__':
    main()

