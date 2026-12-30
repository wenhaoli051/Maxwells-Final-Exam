"""Rebuild the published matrix from the trial table using only the standard library."""

import csv
import sys
from html import escape
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / 'results'
LAYOUT = Path(__file__).with_name('matrix-layout.svg.in')


def records(name):
    with (RESULTS / (name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def draw():
    models = {r['model_key']: r['model_label'].replace('混元 Hy4', 'Hunyuan Hy4')
              for r in records('models')}
    tasks = records('tasks')
    questions = [r['question'] for r in tasks]
    trials = records('trials')
    scores = {(r['model_key'], r['question']): int(r['effective_score']) for r in trials}
    if (len(models) != 10 or len(set(questions)) != 40 or len(trials) != 400
            or [t['number'] for t in tasks] != [f'{j:02}' for j in range(1, 41)]
            or set(scores) != {(m, q) for m in models for q in questions}
            or not set(scores.values()) <= {0, 1}):
        raise ValueError('Expected exactly one binary result per model and task')

    totals = {m: sum(scores[m, q] for q in questions) for m in models}
    order = sorted(models, key=lambda m: (-totals[m], m))
    columns = [sum(scores[m, q] for m in models) for q in questions]

    # The Illustrator layout contains outlined lettering and no score marks.
    # Guard its printed labels and margins before filling in the 400 circles.
    frame = LAYOUT.read_text(encoding='utf-8')
    labels = ' '.join(f'{models[m]} passed {totals[m]} of 40.' for m in order)
    total = sum(columns)
    summary = f'Overall, {total} of 400 evaluations passed ({total / 4:.2f}%). {labels}'
    slot = '<!-- Passes by task: ' + ' '.join(map(str, columns)) + ' -->'
    ids = [f'id="Task_{j:02}__x2F__{q}"' for j, q in enumerate(questions, 1)]
    if frame.count(slot) != 1 or summary not in frame or not all(key in frame for key in ids):
        raise ValueError('The printed labels or totals differ from the data. Refresh the layout.')

    lines = ['<g id="Individual_scores">']
    for i, model in enumerate(order):
        name = escape(models[model])
        lines.append(f'\t<g id="{name.replace(" ", "_")}">')
        y = 155 + 41.8 * i
        for j, q in enumerate(questions):
            x = 293 + 21.8 * j + 8 * (j // 5)
            score = scores[model, q]
            ident = f'M{i+1:02}_x5F_T{j+1:02}_x5F_S{score}'
            verdict = 'Passed' if score else 'Did not pass'
            title = f'{name} / Task {j+1:02} ({escape(q)}) / {verdict}'
            if score:
                style = 'fill="#883629"'
                radius = '7.76'
            else:
                style = 'fill="#FAFAF8" stroke="#A09F99" stroke-width="1.66" stroke-miterlimit="10"'
                radius = '4.95'
            # Match the line wrapping of the vector export.
            indent = '\t\t' if score else '\t\t\n\t\t\t'
            lines.append(f'{indent}<circle id="{ident}" {style} cx="{x:g}" cy="{y:g}" '
                         f'r="{radius}"><title>{title}</title></circle>')
        lines.append('\t</g>')
    lines.append('</g>')
    return frame.replace(slot, '\n'.join(lines)).replace('\n', '\r\n').encode('utf-8')


if __name__ == '__main__':
    content = draw()
    path = RESULTS / 'matrix.svg'
    if '--check' in sys.argv:
        if path.read_bytes() != content:
            raise SystemExit('Figure differs')
        print('Verified 400 cells and the printed totals')
    else:
        path.write_bytes(content)
