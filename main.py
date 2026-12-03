#!/usr/bin/env python3
"""Publish the late-for-work excuse for make.fun's
"One Line Only: The Late-for-Work Excuse Contest".

The excuse is a single line stored in ``entry.txt`` next to this
file. This program reads those exact bytes, checks them against
the bounty gate (UTF-8 text, 1 to 120 characters, not only white
space, a single line with no newline in it), and writes the
identical bytes to ``entry.txt`` in the output directory. Nothing
is stripped, trimmed, or re-encoded, so the judge reads precisely
the line that was written here.

Character counts use Unicode code points, the same way the gate
counts them. Standard library only, no network, no clock, no
randomness, so every run produces the same bytes.

The output directory is ``--output-dir`` when given, else
``$MAKEFUN_OUTPUT_DIR`` when set, else ``/output``.

``--check`` validates ``entry.txt`` against the gate and exits
without writing anything. ``--self-test`` publishes twice into
throwaway directories and compares the bytes, proving the output
is deterministic.
"""

import argparse
import os
import sys
import tempfile
from pathlib import Path

MAX_CHARS = 120
MIN_CHARS = 1


class GateError(Exception):
    """The entry fails the bounty gate."""


def entry_file() -> Path:
    """The entry.txt shipped beside this program."""
    return Path(__file__).resolve().parent / "entry.txt"


def read_entry() -> bytes:
    """Read the entry's raw bytes, or fail loudly if it is missing."""
    try:
        return entry_file().read_bytes()
    except FileNotFoundError as exc:
        raise GateError("entry.txt not found next to main.py") from exc
    except OSError as exc:
        raise GateError(f"cannot read entry.txt: {exc}") from exc


def validate(data: bytes) -> str:
    """Decode ``data`` and check it against the bounty gate.

    Every problem is collected and reported together, so one run
    shows the whole repair list instead of one failure at a time.
    """
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise GateError(f"entry.txt is not valid UTF-8: {exc}") from exc
    problems = []
    if not text or text.isspace():
        problems.append("entry is empty or only white space")
    if "\n" in text or "\r" in text:
        problems.append("entry must be a single line")
    if len(text) < MIN_CHARS:
        problems.append(
            f"entry is {len(text)} characters, "
            f"below the {MIN_CHARS} minimum"
        )
    if len(text) > MAX_CHARS:
        problems.append(
            f"entry is {len(text)} characters, "
            f"over the {MAX_CHARS} limit"
        )
    if problems:
        raise GateError("; ".join(problems))
    return text


def output_dir(cli_dir: str | None) -> Path:
    """Pick the output directory: flag, then environment, then /output."""
    if cli_dir:
        return Path(cli_dir)
    env_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if env_dir:
        return Path(env_dir)
    return Path("/output")


def publish(data: bytes, out: Path) -> Path:
    """Write ``data`` verbatim to ``entry.txt`` inside ``out``.

    The write is atomic: the bytes go to a temporary file in the
    same directory and are renamed into place, so a crash halfway
    can never leave a half-written entry behind for the judge. The
    published bytes are read back and compared before returning.
    """
    try:
        out.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise GateError(f"cannot create output directory: {exc}") from exc
    target = out / "entry.txt"
    staging = out / ".entry.txt.tmp"
    try:
        staging.write_bytes(data)
        os.replace(staging, target)
        published = target.read_bytes()
    except OSError as exc:
        try:
            staging.unlink(missing_ok=True)
        except OSError:
            pass
        raise GateError(f"cannot write entry.txt: {exc}") from exc
    if published != data:
        raise GateError("published entry.txt differs from entry.txt")
    return target


def self_test() -> int:
    """Prove two runs produce identical bytes.

    Publishes twice into throwaway directories through the same
    load, validate, and atomic-publish path the real run uses, so
    a regression in any of them fails here. Both directories are
    removed afterwards; nothing is left behind.
    """
    try:
        data = read_entry()
        text = validate(data)
    except GateError as exc:
        print(f"self-test failed: {exc}", file=sys.stderr)
        return 1
    runs = []
    try:
        for _ in range(2):
            with tempfile.TemporaryDirectory() as tmp:
                runs.append(publish(data, Path(tmp)).read_bytes())
    except GateError as exc:
        print(f"self-test failed: {exc}", file=sys.stderr)
        return 1
    if runs[0] != runs[1]:
        print("self-test failed: two runs produced different bytes",
              file=sys.stderr)
        return 1
    if runs[0] != data:
        print("self-test failed: published bytes differ from entry.txt",
              file=sys.stderr)
        return 1
    print(
        f"self-test passed: two runs agree, {len(text)} characters, "
        f"{len(data)} bytes, 0 newlines"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        default=None,
        help="directory to write entry.txt into",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="validate entry.txt against the gate and exit, "
        "without publishing anything",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="publish twice into temporary directories and check "
        "the outputs are byte-identical",
    )
    return parser


def main(argv=None) -> int:
    """Exit codes: 0 success, 1 gate or write failure, 2 bad flags."""
    args = build_parser().parse_args(argv)
    if args.check and args.self_test:
        print("error: --check and --self-test cannot be combined",
              file=sys.stderr)
        return 2
    if args.self_test:
        return self_test()
    try:
        data = read_entry()
        text = validate(data)
        if args.check:
            print(
                f"entry.txt is valid: {len(text)} characters, "
                f"{len(data)} bytes, {len(text.split())} words, "
                "1 line, no trailing newline"
            )
            return 0
        target = publish(data, output_dir(args.output_dir))
    except GateError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(
        f"published {len(text)} characters, {len(data)} bytes, "
        f"{len(text.split())} words to {target}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
