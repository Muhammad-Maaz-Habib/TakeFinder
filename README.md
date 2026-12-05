# TakeFinder

Find a moment in a local video library using visual and spoken clues.

Run the baseline with `python3 evaluate.py`. The sample index is hand-labeled. Each window has a clip filename, start and end in seconds, visual description, and speech. The evaluator checks the top clip and a two-second timestamp tolerance.

Product development uses `product`. Factory development uses `factory`. Keep private footage and credentials outside the repository.

## Replay the factory demo

From a Git checkout of this change, with Git and Python 3 on PATH, run:

```sh
python3 factory.py replay
```

On Windows, use `python factory.py replay` if Python 3 is installed as `python`. Replay runs offline without a coding-agent account. It reads the original search, evaluator, index and two earlier cases from Git commit `b2959b682a942768f2d33168ae350322c961f3ff`. The checkout must include that commit. It recreates the miss, applies the saved diff to a temporary copy, reruns the evaluator and checks that the result matches the shipped search source. A verified replay exits 0.

### What to show in 90 seconds

1. **0–25s · The miss.** “Show me the empty desk, not the red notebook.” The editor expected `take2.mp4` at 4s. The original search counted “red notebook” as a positive match and returned `take1.mp4` at 2s. [Recorded top hit](demo/observation.json)
2. **25–55s · The repair.** The factory gave a separate Codex coding agent the recorded miss, matching target window and baseline source. The agent returned a search-only diff that removes explicit exclusions from the positive terms and filters windows matching an excluded group. The parser handles simple English clauses. [Agent request](demo/request.txt) · [Exact candidate diff](demo/candidate.diff)
3. **55–90s · The check.** The correction and the withheld wording, “Find the desk without the red notebook in view,” both changed from `take1.mp4` at 2s to `take2.mp4` at 4s. Both original queries kept their correct top results. All four passed against their fixed answers. [Before-and-after evaluator output](demo/verification.json)

## Capture an editor correction

```sh
python3 factory.py correct "Show me the empty desk, not the red notebook." take2.mp4 4
```

The CLI snapshots the current working search and sample index, records the expected and actual result under `.factory-runs/`, and stops if the search already passes. Include `--held-out "another wording"` to check a rewording against the same expected clip and second. The generator receives only the correction, its actual top hit, any matching target windows, and `search.py`.

On a miss the default generator invokes the locally configured Codex CLI. For an offline coding model, use `--agent` followed by your local agent command as the last option. The command must read the request on stdin and return a plain unified diff on stdout. Search, capture and verification use the Python standard library and Git. Any external model calls depend on the chosen agent. Use the public sample data with a hosted model.

For a separate agent session, append `--prepare --out my-run` to the correction command. A recorded miss exits 1 and writes `my-run/request.txt`. Give that file to the coding agent, save its reply as `my-run/candidate.diff`, then run:

```sh
python3 factory.py verify my-run my-run/candidate.diff
```

Verification runs trusted project code and the proposed Python search locally in a temporary working copy. Review externally supplied code before running it. The verifier accepts a diff to `search.py` only, checks the original cases, previously shipped demo queries and any new held-out wording, and writes `verification.json`. Review and integrate a passing diff through a PR. The factory leaves the editor's working search untouched.
