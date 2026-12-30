"""Recompute the 40-task tables from CSV. No model or simulator calls."""
import argparse
import csv
import io
from collections import Counter
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / 'results'
AXES = ('domain', 'ability', 'level', 'skill')
NON_SUBMITTED = ('cap', 'ref', 'time', 'partial')


def read(name):
    with (RESULTS / (name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def check(ok, message):
    if not ok:
        raise ValueError(message)


def unique(rows, key):
    index = {r[key]: r for r in rows}
    check(len(index) == len(rows), 'Duplicate ' + key)
    return index


def summarize(rows):
    n = len(rows)
    check(n > 0, 'Empty slice')
    main = sum(int(r['effective_score']) for r in rows)
    counts = Counter(r['audit_category'] for r in rows)
    return dict(
        n=n, passed=main, failed=n-main, rate_pct=f'{100*main/n:.2f}',
        no_files=sum(counts[c] for c in NON_SUBMITTED[:3]),
        no_files_reply_limit=counts['cap'], no_files_refusal=counts['ref'],
        no_files_timeout=counts['time'], partial=counts['partial'],
        unsubmitted=sum(counts[c] for c in NON_SUBMITTED),
        no_native_verifier=counts['review'],
        missing_native_reward=sum(not r['native_reward'] for r in rows),
        usage_flagged=sum(int(r['unknown_or_violation']) > 0 for r in rows),
        known_tokens=sum(int(r['known_total_tokens']) for r in rows),
    )


def calculate():
    tasks = unique(read('tasks'), 'question')
    models = unique(read('models'), 'model_key')
    dims = unique(read('dimensions'), 'code')
    trials = read('trials')
    reviews = read('review_30')
    check((len(tasks), len(models), len(trials), len(dims)) == (40, 10, 400, 22), 'Shape')
    check(list(tasks) == [str(i) for i in range(1, 41)], 'Task order')
    check(all(t['number'] == q for q, t in tasks.items()), 'Task numbering')
    pairs = {(r['question'], r['model_key']): r for r in trials}
    check(pairs.keys() == {(q, m) for q in tasks for m in models}, 'Trial matrix')
    for (q, m), r in pairs.items():
        t = tasks[q]
        check(r['number'] == t['number'], 'Task number')
        check(all(r[k] == v for k, v in models[m].items()), 'Model metadata')
        check(all(dims[t[k]]['axis'] == k for k in AXES), 'Axis')
        check(t['group'] == ('retained' if int(t['number']) <= 30 else 'added'), 'Group')
        check(r['effective_score'] in ('0', '1'), 'Binary score')
        check(r['native_reward'] in ('', '0', '1'), 'Native score')
        check(int(r['known_total_tokens']) == int(r['input_tokens']) + int(r['output_tokens']), 'Token count')
        check(r['audit_category'] in NON_SUBMITTED + ('review', 'other'), 'Audit code')
        check((r['audit_category'] in NON_SUBMITTED[:3]) == (int(r['artifact_files']) == 0), 'Attachment count')
        check((r['audit_category'] == 'review') == (int(r['verifier_files']) == 0), 'Verifier count')
        if r['native_reward'] != r['effective_score']:
            check(r['review_note_zh'], 'Missing adjudication')
    review_pairs = {(r['question'], r['model_key']) for r in reviews}
    check(len(reviews) == 30 and review_pairs == {(q, m) for q in ('37', '39', '40') for m in models}, 'Review sample')
    for row in reviews:
        src = pairs[row['question'], row['model_key']]
        check(row['effective_score'] == src['effective_score'] and row['reason_zh'] == src['review_note_zh'], 'Review match')
    model_table, task_table, dimension_table = [], [], []
    for model in ['ALL'] + list(models):
        subset = [r for r in trials if model == 'ALL' or r['model_key'] == model]
        for group in ('all', 'retained', 'added'):
            view = [r for r in subset if group == 'all' or tasks[r['question']]['group'] == group]
            model_table.append(dict(model_key=model, group=group, **summarize(view)))
        for code, d in dims.items():
            view = [r for r in subset if tasks[r['question']][d['axis']] == code]
            dimension_table.append(dict(model_key=model, **d, **summarize(view)))
    for q, t in tasks.items():
        task_table.append(dict(number=t['number'], question=q, **summarize([r for r in trials if r['question'] == q])))
    s = model_table[0]
    check([s[k] for k in ('passed','no_files','unsubmitted','missing_native_reward','usage_flagged')] == [87,21,24,6,8], 'Release totals')
    check([r['passed'] for r in model_table[1:3]] == [74,13], 'Group totals')
    check(s['known_tokens'] == 6429006626, 'Known token total')
    print('{passed}/{n} passed ({rate_pct}%).'.format(**s))
    return {'by_model': model_table, 'by_task': task_table, 'by_dimension': dimension_table}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='Write tables to this directory instead of comparing with the release tables')
    args = parser.parse_args()
    for name, rows in calculate().items():
        buf = io.StringIO(newline='')
        writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
        if args.output is not None:
            args.output.mkdir(exist_ok=True, parents=True)
            (args.output / (name + '.csv')).write_bytes(buf.getvalue().encode('utf-8-sig'))
        else:
            check([{k: str(v) for k, v in r.items()} for r in rows] == read(name), 'Published values differ: ' + name)
        print(name, len(rows), 'rows', 'written' if args.output else 'verified')


if __name__ == '__main__':
    main()

