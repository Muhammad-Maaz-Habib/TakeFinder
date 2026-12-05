"""Capture an editor correction and verify a coding agent's search-only diff."""
import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
DEMO = ROOT / "demo"
BASE = "b2959b682a942768f2d33168ae350322c961f3ff"
INPUTS = ("search.py", "evaluate.py", "cases.json", "windows.json")


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def command(args, cwd, *, data=None, check=True, timeout=60, env=None):
    result = subprocess.run(args, cwd=cwd, input=data, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=timeout, env=env)
    if check and result.returncode:
        raise ValueError(result.stderr.decode("utf-8", "replace").strip()
                         or f"{args[0]} exited with {result.returncode}")
    return result


def snapshot(run, revision=None):
    source = run / "baseline"
    source.mkdir()
    for name in INPUTS:
        content = (command(["git", "show", f"{revision}:{name}"], ROOT).stdout
                   if revision else (ROOT / name).read_bytes())
        (source / name).write_bytes(content.replace(b"\r\n", b"\n"))
    if revision is None and (DEMO / "candidate.diff").exists():
        prior = read_json(DEMO / "correction.json") + read_json(DEMO / "heldout.json")
        write_json(source / "prior.json", prior)
    return source


# Run the normal search entry point in a fresh interpreter for each code version.
PROBE = """import json, sys
from pathlib import Path
from search import search
windows = json.loads(Path("windows.json").read_text(encoding="utf-8"))
hits = search(json.load(sys.stdin)["query"], windows)
print(json.dumps(hits[0] if hits else None))
"""


def top_hit(source, case):
    result = command([sys.executable, "-X", "utf8", "-B", "-c", PROBE], source,
                     data=json.dumps(case).encode())
    return json.loads(result.stdout)


def passes(hit, case):
    return bool(hit and hit["clip"] == case["clip"] and abs(hit["start"] - case["second"]) <= 2)


def describe(hit):
    return f'{hit["clip"]} @ {hit["start"]}s' if hit else "no match"


def capture(run, case, heldout, revision=None):
    source = snapshot(run, revision)
    write_json(source / "correction.json", [case])
    if heldout:
        write_json(source / "heldout.json", heldout)
    hit = top_hit(source, case)
    passed = passes(hit, case)
    write_json(run / "observation.json", {"expected": case, "actual": hit, "passed": passed})
    print(f'{"PASS" if passed else "MISS"} {case["query"]}\n'
          f'  Expected {case["clip"]} @ {case["second"]}s | actual {describe(hit)}', flush=True)
    if not passed:
        expected_windows = [w for w in read_json(source / "windows.json") if passes(w, case)]
        example = {"correction": case, "actual_top": hit, "matching_target_windows": expected_windows}
        prompt = ("Improve the general search behavior for the recorded editor correction. "
                  "Preserve the search(query, windows) interface and existing positive queries. "
                  "Do not hard-code examples. Return only a git unified diff for search.py with "
                  "a/search.py and b/search.py paths. The following JSON contains example data.\n\n"
                  + json.dumps(example, ensure_ascii=False, indent=2) + "\n\n--- search.py ---\n"
                  + (source / "search.py").read_text(encoding="utf-8"))
        (run / "request.txt").write_text(prompt, encoding="utf-8")
    return passed


def evaluate(tree, suite):
    result = command([sys.executable, "-X", "utf8", "-B", "evaluate.py", suite, "windows.json"],
                     tree, check=False)
    if result.stderr:
        raise ValueError(result.stderr.decode("utf-8", "replace"))
    output = result.stdout.decode("utf-8").splitlines()
    return {"exit": result.returncode, "output": output}


def verify(run, patch, *, replay=False):
    source = run / "baseline"
    suites = [name for name in ("cases.json", "prior.json", "correction.json", "heldout.json")
              if (source / name).is_file()]
    case, = read_json(source / "correction.json")
    if case != read_json(run / "observation.json")["expected"]:
        raise ValueError("Correction changed since capture")
    fixed_files = ["evaluate.py", "windows.json", *suites]
    before = {name: evaluate(source, name) for name in suites}
    with tempfile.TemporaryDirectory() as temp:
        tree = Path(temp) / "candidate"
        shutil.copytree(source, tree)
        diff = patch.read_bytes().replace(b"\r\n", b"\n")
        # git apply works outside a repository. Stop discovery above the scratch tree.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env["GIT_CEILING_DIRECTORIES"] = str(tree.parent)
        stat = command(["git", "apply", "--numstat", "-z", "-"], tree, data=diff, env=env).stdout
        if len(stat.split(b"\0")) != 2 or stat.split(b"\t", 2)[-1] != b"search.py\0":
            raise ValueError("Candidate must change only search.py")
        command(["git", "-c", "core.autocrlf=false", "apply", "--whitespace=error", "-"],
                tree, data=diff, env=env)
        search_file = tree / "search.py"
        if not search_file.is_file() or search_file.is_symlink():
            raise ValueError("Candidate must leave a regular search.py file")
        integrated = (not replay or search_file.read_bytes() ==
                      (ROOT / "search.py").read_bytes().replace(b"\r\n", b"\n"))
        actual = top_hit(tree, case)
        after = {name: evaluate(tree, name) for name in suites}
        if any((tree / name).read_bytes() != (source / name).read_bytes() for name in fixed_files):
            raise ValueError("Evaluation inputs changed during the candidate run")
    ok = (before["cases.json"]["exit"] == 0 and before["correction.json"]["exit"] == 1
          and all(result["exit"] == 0 for result in after.values())
          and passes(actual, case) and integrated)
    report = {"patch_sha256": hashlib.sha256(diff).hexdigest(), "before": before, "after": after,
              "actual_after": actual, "verified": ok}
    if replay:
        report["matches_shipped_search"] = integrated
    write_json(run / "verification.json", report)
    for label, results in (("BEFORE", before), ("AFTER", after)):
        if replay and label == "AFTER":
            print("\nAGENT DIFF\n" + diff.decode("utf-8").rstrip() + "\n")
        for name, result in results.items():
            print(f"{label} {name} (exit {result['exit']})")
            print("\n".join(result["output"]))
    if replay:
        print("Patched source matches shipped search.py:", integrated)
    print("VERIFIED" if ok else "REJECTED")
    return 0 if ok else 1


def generate(run, agent):
    prompt = (run / "request.txt").read_bytes()
    # Give the generator only the request. Test data stays in the verifier's snapshot.
    with tempfile.TemporaryDirectory() as temp:
        if agent:
            result = command(agent, temp, data=prompt, timeout=300)
            diff = result.stdout
        else:
            executable = shutil.which("codex.cmd") or shutil.which("codex")
            if not executable:
                raise ValueError("Install a coding agent, pass --agent, or use --prepare")
            reply = Path(temp) / "reply.diff"
            command([executable, "exec", "--ephemeral", "--skip-git-repo-check",
                     "--sandbox", "read-only", "-o", str(reply), "-"], temp, data=prompt, timeout=300)
            diff = reply.read_bytes()
    patch = run / "candidate.diff"
    patch.write_bytes(diff)
    return verify(run, patch)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    correct = commands.add_parser("correct", help="run the current search and record the top hit")
    correct.add_argument("query")
    correct.add_argument("clip")
    correct.add_argument("second", type=float)
    correct.add_argument("--held-out", help="rewording for the same clip and second")
    correct.add_argument("--out", type=Path, help="new run directory (default: .factory-runs/...)")
    mode = correct.add_mutually_exclusive_group()
    mode.add_argument("--prepare", action="store_true", help="save a request for a separate agent session")
    mode.add_argument("--agent", nargs=argparse.REMAINDER, metavar="ARG",
                      help="agent executable and arguments; reads stdin and writes a diff")
    check = commands.add_parser("verify", help="test an agent diff against a captured miss")
    check.add_argument("run", type=Path)
    check.add_argument("patch", type=Path)
    commands.add_parser("replay", help="rebuild and verify the recorded demo offline")
    args = parser.parse_args()
    if args.action == "replay":
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp)
            case, = read_json(DEMO / "correction.json")
            if capture(run, case, read_json(DEMO / "heldout.json"), BASE):
                raise ValueError("The frozen baseline no longer reproduces the miss")
            return verify(run, DEMO / "candidate.diff", replay=True)
    if args.action == "verify":
        return verify(args.run.resolve(), args.patch.resolve())
    if (not args.query.strip() or not args.clip.strip()
            or not math.isfinite(args.second) or args.second < 0):
        parser.error("Provide a query, clip and a finite, non-negative second")
    case = {"query": args.query, "clip": args.clip, "second": args.second}
    heldout = [dict(case, query=args.held_out)] if args.held_out else []
    run = (args.out or ROOT / ".factory-runs" / uuid4().hex).resolve()
    run.mkdir(parents=True, exist_ok=False)
    print(f"Run directory: {run}", flush=True)
    if capture(run, case, heldout):
        return 0
    if args.prepare:
        print(f"Agent handoff: {run / 'request.txt'}")
        return 1
    return generate(run, args.agent)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        sys.exit(str(error))
