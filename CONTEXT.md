# TakeFinder software factory

**Context version 2.0.0 · Owner Maaz · c0mpiled-15, SanFransokyo #3**

TakeFinder helps an editor find the moment they remember in a local video library. A query can describe what is visible or what someone says. The search result an editor opens first should identify the correct clip and land within two seconds of the moment.

## Ownership and scope

Maaz owns the software factory on the `factory` branch and the single search improvement it produces for the 90-second demo. The product owner handles the player and indexing on `product`. The interface between the two is the existing `search(query, windows)` function. A window supplies a clip filename, start and end times in seconds, a visual description and speech. The sample index is hand-labeled. Search and replay must run offline with that index.

This brief replaces the Unsave AI product plan in context version 1.0.0. The team's “Own Your Own Intelligence” theme carries through in local search, editor-controlled corrections and reproducible evidence. The hackathon deliverables are the repository and a 90-second demo. The supplied event deadline is December 5, 2026 at 8:30 PM JST.

## Correction to verified change

1. Start at the upstream factory baseline. Run `python3 evaluate.py` and retain its actual output.
2. The editor supplies a query, the correct clip and the expected second. Run the current search, record its top result (including no match) and compare it to that answer.
3. Freeze the expected answers before generation. On a miss, send the coding agent the failed example, the observed result and the current `search.py`. Keep the held-out wording outside the agent handoff.
4. Apply the proposed search-only diff in an isolated working copy. A verifier runs the existing evaluator on the original cases, the correction and the held-out rewording. Each must return the expected top clip with an absolute timestamp error of at most two seconds, inclusive.
5. Retain the original miss, agent input and diff, baseline revision, and actual verification output. A failing candidate stays unmerged. The verified branch goes to review by PR against `factory`, with a single command that replays the evidence.

Keep private footage, editor logs and credentials local. Use the public sample index for the demo. Generalize the search behavior across descriptions and windows. Queries, clip names, timestamps, original cases, and the held-out answer are never tuning targets to hard-code or edit to pass a test.

## Demo handoff

Show the editor's correction and actual wrong hit, then the agent's diff and the same search after repair. Finish with the regression and held-out results. The measurable claim is one verified improvement on the sample index. The passing evidence and reproduction command belong in the repository alongside the change.

The verified example is “Show me the empty desk, not the red notebook.” The baseline returned `take1.mp4` at 2s. The patched search returned the expected `take2.mp4` at 4s. Both original cases and the held-out wording passed. Run `python3 factory.py replay` from this checkout to see the recorded diff applied and the evaluator run again. See [the run evidence](demo/verification.json).
