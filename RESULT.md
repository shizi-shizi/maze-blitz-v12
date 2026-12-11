v12 in `main.py` beats v11 on the supplied 12-batch final proxy: **396.60 ms → 382.28 ms (3.61% faster)**. Serpentine, braided, and the 40-maze practice case remain faster. Nothing was submitted to make.fun; all created or modified files are in this directory.

The main change consolidates the four corridor-jump implementations into one strided scan, retaining jumps to the nearest branch and the existing windowed, eight-layer bidirectional BFS. Smaller fast-path and I/O code, direct translation-table construction, and shared frontier initialization reduce compilation overhead. A second monotone walk from E sometimes proves a Manhattan-length route after the walk from S fails. Closed forced-corridor cycles now terminate as unreachable instead of looping indefinitely. Local stdout output is explicitly flushed before `os._exit`.

Compilation alone, median of 101 alternating measurements: **3.68 ms → 2.84 ms**. Lazy loading was tested but rejected: compiling the deferred code on batches that needed it outweighed its startup savings.

Timing uses Python **3.12.3**, seven fresh subprocesses per solver per batch, alternating solver order, including Python startup and file I/O. Batch generators, seed (20261210), generation order, and independent reference BFS were copied verbatim from `../compare_4way.py` into `proxy_batches.py`. Only the local v11 and v12 files were executed. These are proxy measurements; Python 3.13 and the hidden tests were unavailable.

| Final proxy batch | v11 median, ms | v12 median, ms |
| --- | ---: | ---: |
| Edge, 64 | 27.51 | 27.17 |
| Random, 64 | 33.12 | 31.66 |
| Mixed, 64 | 29.12 | 28.50 |
| Dense, 37 | 34.05 | 31.64 |
| Mixed 2, 31 | 29.28 | 28.16 |
| Rooms, 29 | 37.43 | 36.73 |
| Open, 19 | 28.69 | 27.47 |
| Pocket, 26 | 28.78 | 27.35 |
| Cave, 19 | 30.95 | 28.97 |
| Serpentine, 39 | 32.06 | 30.65 |
| Braided, 31 | 57.16 | 56.20 |
| Single | 28.44 | 27.78 |
| **Total, unrounded median sum** | **396.60** | **382.28** |

Child-process CPU median sums also improve: **392.21 ms → 378.37 ms (3.53%)**. Raw wall and CPU measurements, minima/maxima, interpreter version, and solver hashes are in `validation/final.json`.

| Public example | v11 median, ms | v12 median, ms |
| --- | ---: | ---: |
| ex1-brief | 28.01 | 31.17 |
| ex2-edges | 27.02 | 25.87 |
| p1-practice, 40 mazes | 33.20 | 32.67 |

The brief example was slower in this run. All 12 final-proxy batches and the 40-maze practice case were faster.

Correctness checks passed against an independent deque BFS:

- All 3 public examples and all 424 proxy mazes, including every timed subprocess output.
- 1,500 seeded random mazes, including 500 with both dimensions in 50–120, and wall densities from 0% to 90%.
- 10,224 exhaustive 2×2, 2×3, 3×2, and 3×3 mazes, covering every distinct endpoint placement and remaining wall pattern.
- 1,136 structured cases: disconnected closed rings, long serpentine corridors with added branches, perfect/braided mazes, large detours, transposition, reflection, and reversed endpoints.
- All public examples through stdin and input-file arguments; grading-path discovery with stdin inaccessible and paths redirected inside this directory; identical bytes on repeated grading-mode runs.

Reproduce from this directory:

```sh
python3 validate.py main_v11.py main.py --fuzz 1500 --runs 7 --output validation/final.json
python3 check_structured.py
python3 check_io.py
```

`main.py` is a single self-contained source file using only `os` and `sys`; the validation files are local tools and are not needed to run it. The v11 backup files are unchanged.
