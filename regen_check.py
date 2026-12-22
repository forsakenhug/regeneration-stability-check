"""Report drift between successive output snapshots, without running a generator."""
import argparse
import json
import os
from pathlib import Path
import stat
import sys


def checked_mode(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise ValueError(f"links and reparse points are unsupported: {path}")
    return info.st_mode


def index(root):
    if not stat.S_ISDIR(checked_mode(root)):
        raise ValueError(f"expected a directory: {root}")
    def fail(error):
        raise error

    files = {}
    for directory, children, names in os.walk(root, onerror=fail):
        parent = Path(directory)
        for name in children:
            checked_mode(parent / name)
        for name in names:
            path = parent / name
            if not stat.S_ISREG(checked_mode(path)):
                raise ValueError(f"expected a regular file: {path}")
            files[path.relative_to(root).as_posix()] = path
    if not files:
        raise ValueError(f"snapshot has no files: {root}")
    return files


def same_bytes(one, two):
    if one.stat().st_size != two.stat().st_size:
        return False
    with one.open("rb") as left, two.open("rb") as right:
        while chunk := left.read(65536):
            if chunk != right.read(65536):
                return False
        return not right.read(1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshots", type=Path, nargs="+")
    args = parser.parse_args(argv)
    if len(args.snapshots) < 2:
        parser.error("provide directories for at least two consecutive completed runs")
    try:
        rows = []
        paths = set()
        before = None
        for pass_number, folder in enumerate(args.snapshots, 1):
            after = index(folder)
            actual = folder.resolve()
            if actual in paths:
                raise ValueError("the same snapshot directory was supplied twice")
            paths.add(actual)
            if before is not None:
                added = sorted(after.keys() - before)
                removed = sorted(before.keys() - after)
                changed = [name for name in sorted(before.keys() & after)
                           if not same_bytes(before[name], after[name])]
                if added or removed or changed:
                    rows.append(dict(previous=pass_number - 1, current=pass_number,
                                     added=added, removed=removed, changed=changed))
            before = after
    except (ValueError, OSError) as exc:
        print(f"Invalid snapshot: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"stable": not rows, "drift": rows}))
    return 1 if rows else 0


if __name__ == "__main__":
    raise SystemExit(main())
