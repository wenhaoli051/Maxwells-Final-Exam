"""Validate exact candidate and analysis format without grading any physics."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract import parse
from model_io import model_contract, read_theory, regular


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', choices=('design.json',))
    parser.add_argument('--design-only', action='store_true')
    args = parser.parse_args()
    try:
        parse(regular(Path(args.candidate), 65536))
        if not args.design_only:
            read_theory(regular(Path('theory.json'), 65536), len(model_contract()['sample_offsets_in_pump_hwhm']))
            if not regular(Path('report.md'), 262144).decode().strip():
                raise ValueError('Empty report')
    except (TypeError, ValueError, OSError, KeyError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print('Submission format accepted.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
