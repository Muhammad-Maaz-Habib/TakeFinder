# TakeFinder

Find a moment in a local video library using visual and spoken clues.

Run the baseline with `python3 evaluate.py`. The sample index is hand-labeled. Each window has a clip filename, start and end in seconds, visual description, and speech. The evaluator checks the top clip and a two-second timestamp tolerance.

Product development uses `product`. Factory development uses `factory`. Keep private footage and credentials outside the repository.
