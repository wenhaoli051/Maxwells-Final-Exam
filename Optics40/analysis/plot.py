"""Rebuild the published matrix from the trial table using only the standard library."""

import csv
import re
import sys
from html import escape
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / 'results'
LAYOUT = Path(__file__).with_name('matrix-layout.svg.in')


def records(name):
    with (RESULTS / (name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def draw():
    configs = records('models')
    models = {r['model_key']: r['model_label'] for r in configs}
    harness = {r['model_key']: r['harness'] for r in configs}
    display = {'codex': 'Codex', 'claude-code': 'Claude Code'}
    tasks = records('tasks')
    questions = [r['question'] for r in tasks]
    trials = records('trials')
    scores = {(r['model_key'], r['question']): int(r['effective_score']) for r in trials}
    if (len(models) != 10 or len(trials) != 400
            or questions != [str(j) for j in range(1, 41)]
            or any(r['number'] != r['question'] for r in tasks + trials)
            or set(scores) != {(m, q) for m in models for q in questions}
            or not set(scores.values()) <= {0, 1}):
        raise ValueError('Expected exactly one binary result per model and task')

    if len(configs) != 10 or any(r['harness'] != harness[r['model_key']] for r in trials):
        raise ValueError('Harnesses in the model and trial tables must agree')

    totals = {m: sum(scores[m, q] for q in questions) for m in models}
    order = sorted(models, key=lambda m: (-totals[m], m))
    columns = [sum(scores[m, q] for m in models) for q in questions]

    # The Illustrator layout contains outlined lettering and no score marks.
    # Guard its printed labels and margins before filling in the 400 circles.
    frame = LAYOUT.read_text(encoding='utf-8')
    labels = ' '.join(f'{models[m]} ({display[harness[m]]}) passed {totals[m]} of 40.'
                      for m in order)
    total = sum(columns)
    rate = f'{total / len(scores):.2%}'
    summary = f'The overall pass rate was {rate}. {labels}'
    slot = '<!-- Passes by task: ' + ' '.join(map(str, columns)) + ' -->'
    ids = re.findall(r'id="Task_([0-9]+)"', frame)
    printed = re.findall(r'id="Count_([0-9]+)_([0-9]+)"', frame)
    if printed != list(zip(questions, map(str, columns))):
        raise ValueError('The count glyphs differ from the task totals.')
    if (frame.count(slot) != 1 or summary not in frame or ids != questions
            or f'aria-label="Overall pass rate {rate}"' not in frame):
        raise ValueError('The printed labels or totals differ from the data. Refresh the layout.')

    lines = ['<g id="Individual_scores">']
    for i, model in enumerate(order):
        name = escape(models[model])
        lines.append(f'\t<g id="{name.replace(" ", "_")}">')
        y = 155 + 41.8 * i
        for j, q in enumerate(questions):
            x = 453 + 21.8 * j + 8 * (j // 5)
            score = scores[model, q]
            ident = f'M{i+1:02}_x5F_T{q}_x5F_S{score}'
            verdict = 'Passed' if score else 'Did not pass'
            title = f'{name} / {display[harness[model]]} / Task {q} / {verdict}'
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
