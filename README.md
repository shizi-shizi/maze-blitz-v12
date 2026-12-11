# 64-Maze Blitz — v12 solver (Codex)

Solver for the make.fun competition **64-Maze Blitz: Fastest Python Solver
Wins** (`u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142`).

- `main.py` — v12, the current version in this repo. Single self-contained
  file, Python 3.13 stdlib only. Reads `/input/<id>.in`, writes
  `/output/<id>.out`. Built by Codex (gpt-6.1-sol) from v11.
- `main_v11.py` — v11 baseline, for comparison. "Hybrid v11: Greedy Fast
  Paths + Corridor Walk + Windowed Bidirectional Bitset BFS" (submitted,
  dev 29 ms, rank 194).
- `RESULT.md` — Codex's write-up with per-batch proxy numbers.
- `validate.py`, `proxy_batches.py`, `check_structured.py`, `check_io.py`
  — local validation tools (not needed to run the solver). Reproduce with:
  `python3 validate.py main_v11.py main.py --fuzz 1500 --runs 7`
- `RULES.txt`, `competition.yaml` — competition rules and config.

## What changed in v12

v12 consolidates the four corridor-jump implementations of v11 into one
strided scan, keeping jumps to the nearest branch and the existing
windowed eight-layer bidirectional BFS. Smaller fast-path and I/O code,
direct translation-table construction, and shared frontier initialization
reduce compilation overhead. A second monotone walk from E sometimes
proves a Manhattan-length route after the walk from S fails. Closed
forced-corridor cycles now terminate as unreachable instead of looping.
Lazy loading of the corridor code was tested and rejected (compiling the
deferred code on batches that needed it outweighed its startup savings).

Code went from 414 lines (v11) to 277 lines (v12); compile time
3.68 ms → 2.84 ms.

## Measured (12-batch final proxy, child CPU time, 7-run medians)

| solver | proxy total |
| --- | ---: |
| v11 | 389.7 ms |
| **v12** | **376.8 ms** (~3.3% faster than v11) |
| Antigravity v6 | 373.6 ms |

v12 keeps v11's wins on serpentine corridors, braided mazes, and the
practice set, and is faster than v11 on nearly every batch. It is still
~0.9% behind Antigravity v6 (essentially tied), so the designated final
entry for the competition remains Antigravity v6; v12 is a better backup
than v11. Nothing here has been submitted to make.fun from this repo.

## Competition

Free entry, $2 prize pool (1st $1, 2nd $0.60, 3rd $0.40), deadline
2026-12-15 09:00 Beijing. 12 hidden final tests, all must pass; ranking
is total CPU time. Dev score does not gate the final.
