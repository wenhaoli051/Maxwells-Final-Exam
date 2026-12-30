"""Check recorded adjudications. No solver, network or model calls."""
from pathlib import Path
from decimal import Decimal
import csv
import re
import argparse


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

    # These overrides identify the exact frozen decisions where the original
    # verdict was unavailable or a different value was adopted.
    regrades = {
        ('28','minimax'): ('','0'), ('6','deepseek'): ('','0'),
        ('6','hy4'): ('','0'), ('9','hy4'): ('','0'),
        ('18','claude-opus'): ('','0'), ('28','gpt-astra'): ('','1'),
        ('37','gpt-astra'): ('0','1'),
        ('37','gpt-sol'): ('1','0'), ('32','gpt-astra'): ('1','0')}
    for key, r in x.items():
        require(r['number'] == key[0], key)
        native, main = regrades.get(key, (r['native_reward'],r['native_reward']))
        require(main in ('0','1') and (r['native_reward'],r['effective_score'])==(native,main), key)
        if key in regrades or key in rev:
            require(r['review_note_zh'].strip(),key)
        if r['audit_category']!='other':
            require(main=='0' and r['audit_check_zh'].strip(), key)

    for key, r in rev.items():
        original=x[key]
        require((r['effective_score'],r['reason_zh'])==
                (original['effective_score'],original['review_note_zh']),key)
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
    print('Verified 40 task totals, 400 results, 9 adjudications affecting missing or different native scores and 30 reviews.')


if __name__=='__main__':
    main()

