"""Locks: fingerprints of the files that must not change after a point in the build.

    python3 lock.py add <stage> <file> [<file> ...]   record the files' SHA-256 under a stage (once per stage)
    python3 lock.py check [<stage>]                   exit 1 if any locked file changed

Stages: "questions" (the frozen lists), "standard" (the review standard, before any practice draft is judged),
"split-<week>", "rules-<week>" (the rules from change requests, before any redraft), and "before-scored" (everything
plan section 7.7 step 3 names, before the scored week).
"""
import datetime as dt
import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
LOCK = HERE / "lock.json"


def sha(path):
    return hashlib.sha256((HERE / path).read_bytes()).hexdigest()


def load():
    return json.loads(LOCK.read_text()) if LOCK.exists() else {"note": "Fingerprints of locked files; tests fail if one changes.", "stages": {}}


def add(stage, files):
    lock = load()
    if stage in lock["stages"]:
        raise SystemExit(f"stage {stage!r} is already locked; a lock is never rewritten")
    lock["stages"][stage] = {"locked_at": dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                             "files": {f: sha(f) for f in files}}
    LOCK.write_text(json.dumps(lock, indent=1) + "\n")
    print(f"locked {len(files)} files under {stage!r}")


def amend(stage, files, reason):
    """A new version of already-locked files: a later stage that supersedes them, with its reason. The earlier
    fingerprints stay in the file, so the history reads straight; check() holds each file to its latest stage."""
    lock = load()
    if stage in lock["stages"]:
        raise SystemExit(f"stage {stage!r} is already locked; a lock is never rewritten")
    lock["stages"][stage] = {"locked_at": dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                             "files": {f: sha(f) for f in files}, "supersedes": list(files), "reason": reason}
    LOCK.write_text(json.dumps(lock, indent=1) + "\n")
    print(f"amended {len(files)} files under {stage!r}")


def latest():
    """Each file's fingerprint from the last stage that names it."""
    out = {}
    for name, s in load()["stages"].items():
        for f, h in s["files"].items():
            out[f] = (name, h)
    return out


def add_if_missing(stage, files):
    if stage not in load()["stages"]:
        add(stage, files)


def check(stage=None):
    lock = load()
    bad = []
    newest = latest()
    for name, s in lock["stages"].items():
        if stage and name != stage:
            continue
        for f, h in s["files"].items():
            if newest[f][0] != name:
                continue
            if not (HERE / f).exists():
                bad.append(f"{f} (missing)")
            elif sha(f) != h:
                bad.append(f)
    if bad:
        print("lock broken:", ", ".join(bad))
        return 1
    print("lock holds:", ", ".join(f"{n} ({len(s['files'])} files)" for n, s in lock["stages"].items() if not stage or n == stage) or "nothing locked yet")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["add"] and len(a) >= 3:
        add(a[1], a[2:])
    elif a[:1] == ["amend"] and len(a) >= 4:
        amend(a[1], a[3:], a[2])
    elif a[:1] == ["check"]:
        sys.exit(check(a[1] if len(a) > 1 else None))
    else:
        print(__doc__)
        sys.exit(2)
