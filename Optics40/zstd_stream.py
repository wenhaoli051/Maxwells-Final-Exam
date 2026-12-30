"""Small offline zstd -dc fallback for the Optics40 runtime installer.

Uses libzstd's public streaming ABI, never loads the full archive into memory.
Binary data goes to stdout. Failures are reported only on stderr. As with a
zstd subprocess, callers must check the exit status before accepting an import.
"""
import argparse
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

BUFFER = 128 * 1024


class Buffer(C.Structure):
    _fields_ = [('data', C.c_void_p), ('size', C.c_size_t), ('pos', C.c_size_t)]


def library():
    lib = C.CDLL('libzstd.so.1')
    d, n, buf = C.c_void_p, C.c_size_t, C.POINTER(Buffer)
    for name, args, result in (
        ('ZSTD_createDStream', (), d),
        ('ZSTD_freeDStream', (d,), n),
        ('ZSTD_initDStream', (d,), n),
        ('ZSTD_decompressStream', (d, buf, buf), n),
        ('ZSTD_isError', (n,), C.c_uint),
        ('ZSTD_getErrorName', (n,), C.c_char_p),
    ):
        func = getattr(lib, name)
        func.argtypes = args
        func.restype = result
    return lib


def checked(lib, value):
    if lib.ZSTD_isError(value):
        raise ValueError(lib.ZSTD_getErrorName(value).decode('utf-8', 'replace'))
    return value


def write_stdout(chunk):
    while chunk:
        n = os.write(1, chunk)
        if n <= 0:
            raise OSError('short output write')
        chunk = chunk[n:]


def decode(lib, source, *, expected=None, send=write_stdout):
    ctx = lib.ZSTD_createDStream()
    if not ctx:
        raise MemoryError('cannot allocate zstd stream')
    try:
        checked(lib, lib.ZSTD_initDStream(ctx))
        # Standard libzstd streaming window limit applies. All R2 frames use
        # a 2 MiB window. The two fixed-size Python buffers are reused.
        compressed = C.create_string_buffer(BUFFER)
        expanded = C.create_string_buffer(BUFFER)
        data = memoryview(compressed).cast('B')
        output = memoryview(expanded).cast('B')
        digest = hashlib.sha256()
        next_size = None
        while True:
            got = source.readinto(data)
            if not got:
                if next_size is None:
                    raise ValueError('empty input')
                if next_size != 0:
                    raise ValueError('truncated zstd frame')
                break
            digest.update(data[:got])
            src = Buffer(C.addressof(compressed), got, 0)
            while True:
                before = src.pos
                dst = Buffer(C.addressof(expanded), BUFFER, 0)
                next_size = checked(lib, lib.ZSTD_decompressStream(ctx, C.byref(dst), C.byref(src)))
                if dst.pos:
                    send(output[:dst.pos])
                # A full output buffer can leave decoded bytes inside libzstd.
                # Drain those before reading more, but do not start a new
                # frame with empty input immediately after a frame boundary.
                if src.pos == got and (dst.pos < BUFFER or next_size == 0):
                    break
                if src.pos == before and not dst.pos:
                    raise ValueError('zstd stream made no progress')
        if expected and digest.hexdigest() != expected:
            raise ValueError('compressed SHA-256 changed during decoding')
    finally:
        checked(lib, lib.ZSTD_freeDStream(ctx))


def unpack(lib, path, expected):
    manifest = Path(__file__).with_name('runtime.json')
    size = None
    if manifest.exists():
        entry = json.loads(manifest.read_bytes())['files'][path.name]
        size = int(entry['size'])
        if expected is not None and expected != entry['sha256']:
            raise ValueError('requested hash differs from pinned runtime hash')
        expected = entry['sha256']
    if expected is not None and not re.fullmatch('[0-9a-f]{64}', expected):
        raise ValueError('invalid SHA-256')
    with path.open('rb') as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or size is not None and info.st_size != size:
            raise ValueError('invalid runtime file type or size')
        if expected:
            if hashlib.file_digest(source, 'sha256').hexdigest() != expected:
                raise ValueError('compressed SHA-256 mismatch')
            source.seek(0)
        decode(lib, source, expected=expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--check', action='store_true')
    group.add_argument('-dc', metavar='PATH', type=Path)
    parser.add_argument('--sha256', type=str.lower)
    args = parser.parse_args()
    try:
        lib = library()
        if args.check:
            import io
            # A tiny valid zstd frame containing one literal raw block.
            result = bytearray()
            decode(lib, io.BytesIO(bytes.fromhex('28b52ffd2003190000616263')), send=result.extend)
            if result != b'abc':
                raise ValueError('libzstd self-test failed')
            print('libzstd.so.1 ready')
        else:
            unpack(lib, args.dc, args.sha256)
    except (OSError, AttributeError, ValueError, KeyError, TypeError, MemoryError) as exc:
        print('zstd stream:', exc, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

