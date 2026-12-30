"""Check submission shape without evaluating its physical performance."""

from pathlib import Path
import sys

from contract import parse

try:
    parse(Path(sys.argv[1]).read_bytes())
except (OSError, TypeError, ValueError, IndexError) as error:
    raise SystemExit(str(error)) from error
print('Geometry and JSON schema accepted.')
