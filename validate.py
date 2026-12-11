"""Local correctness and timing harness; never contacts any service.

The proxy generators in proxy_batches.py are copied from compare_4way.py.
All subprocess input, output, and artifacts stay under this directory.
"""
import argparse
import json
import os
from pathlib import Path
import random
import resource
import statistics
import subprocess
import sys
import time

import proxy_batches as proxy

ROOT = Path(__file__).resolve().parent
ARTIFACTS = ROOT / "validation"


def parse_input(data):
    rows = iter(data.decode().splitlines())
    mazes = []
    for _ in range(int(next(rows))):
        r, c = map(int, next(rows).split())
        mazes.append((r, c, [list(next(rows)) for _ in range(r)]))
    return mazes


def build_cases():
    cases = {}
    for name in ("ex1-brief", "ex2-edges", "p1-practice"):
        data = (ARTIFACTS / "examples" / (name + ".in")).read_bytes()
        expected = (ARTIFACTS / "examples" / (name + ".out")).read_text().split()
        assert list(map(str, proxy.ref_answers(parse_input(data)))) == expected
        cases["practice/" + name] = (data, expected)
    proxy.RNG.seed(20261210)
    for name, mazes in proxy.build_batches().items():
        cases["final-proxy/" + name] = (
            proxy.to_input(mazes), list(map(str, proxy.ref_answers(mazes)))
        )
    return cases


def load_solver(path):
    # Execute source directly, so validation never creates an imported pyc.
    namespace = {"__name__": "validation_solver", "__file__": str(path)}
    exec(compile(path.read_bytes(), str(path), "exec"), namespace)
    return namespace["solve_maze"]


def fuzz_mazes(count):
    rng = random.Random(20261211)
    mazes = []
    for i in range(count):
        if i % 3 == 0:
            r, c = rng.randint(50, 120), rng.randint(50, 120)
        else:
            r, c = rng.randint(2, 49), rng.randint(2, 49)
        density = rng.choice((0.0, 0.05, 0.12, 0.25, 0.35, 0.4, 0.5, 0.7, 0.9))
        grid = [["#" if rng.random() < density else "." for _ in range(c)] for _ in range(r)]
        s, e = rng.sample(range(r * c), 2)
        grid[s // c][s % c] = "S"
        grid[e // c][e % c] = "E"
        mazes.append((r, c, grid))
    return mazes


def check_inprocess(solvers, cases, fuzz_count):
    funcs = {name: load_solver(ROOT / name) for name in solvers}
    total = 0
    for name, (data, expected) in cases.items():
        mazes = parse_input(data)
        for filename, func in funcs.items():
            actual = [str(func(("\n".join("".join(row) for row in grid) + "\n").encode(), r, c))
                      for r, c, grid in mazes]
            assert actual == expected, (filename, name, actual, expected)
        total += len(mazes)
    if fuzz_count:
        mazes = fuzz_mazes(fuzz_count)
        expected = proxy.ref_answers(mazes)
        for filename, func in funcs.items():
            for i, ((r, c, grid), answer) in enumerate(zip(mazes, expected)):
                data = ("\n".join("".join(row) for row in grid) + "\n").encode()
                got = func(data, r, c)
                assert got == answer, (filename, "random", i, r, c, got, answer)
        total += len(mazes)
    print(f"Independent BFS: {total} mazes passed for {', '.join(solvers)}", flush=True)


def run_file(path, data, expected, work):
    in_path = work / "case.in"
    out_path = work / "case.out"
    in_path.write_bytes(data)
    out_path.unlink(missing_ok=True)
    cpu0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    t0 = time.perf_counter_ns()
    proc = subprocess.run([sys.executable, str(path), str(in_path), str(out_path)],
                          stdin=subprocess.DEVNULL, capture_output=True, timeout=0.75, cwd=ROOT)
    elapsed = (time.perf_counter_ns() - t0) / 1e6
    cpu1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu_ms = ((cpu1.ru_utime + cpu1.ru_stime) - (cpu0.ru_utime + cpu0.ru_stime)) * 1000
    assert proc.returncode == 0, (path.name, proc.returncode, proc.stderr.decode())
    actual = out_path.read_text().split()
    assert actual == expected, (path.name, actual, expected)
    return elapsed, cpu_ms


def benchmark(solvers, cases, runs):
    work = ARTIFACTS / "run"
    work.mkdir(parents=True, exist_ok=True)
    result = {}
    for bname, (data, expected) in cases.items():
        times = {name: [] for name in solvers}
        cpu_times = {name: [] for name in solvers}
        for run in range(runs):
            # Rotate the order to reduce drift favoring one solver.
            order = solvers[run % len(solvers):] + solvers[:run % len(solvers)]
            for name in order:
                elapsed, cpu_ms = run_file(ROOT / name, data, expected, work)
                times[name].append(elapsed)
                cpu_times[name].append(cpu_ms)
        row = {name: {"median_ms": statistics.median(values), "min_ms": min(values),
                      "max_ms": max(values), "runs_ms": values} for name, values in times.items()}
        for name in solvers:
            row[name]["cpu_median_ms"] = statistics.median(cpu_times[name])
            row[name]["cpu_runs_ms"] = cpu_times[name]
        result[bname] = row
        print(bname + ": " + " | ".join(f"{name} {row[name]['median_ms']:.2f} ms (CPU {row[name]['cpu_median_ms']:.2f})" for name in solvers), flush=True)
    for prefix in ("practice/", "final-proxy/"):
        print(prefix + " total: " + " | ".join(
            f"{name} {sum(row[name]['median_ms'] for key, row in result.items() if key.startswith(prefix)):.2f} ms"
            for name in solvers), flush=True)
        print(prefix + " CPU total: " + " | ".join(
            f"{name} {sum(row[name]['cpu_median_ms'] for key, row in result.items() if key.startswith(prefix)):.2f} ms"
            for name in solvers), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("solvers", nargs="*", default=["main_v11.py", "main.py"])
    parser.add_argument("--runs", type=int, default=7)
    parser.add_argument("--fuzz", type=int, default=900)
    parser.add_argument("--output", default="validation/results.json")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    cases = build_cases()
    check_inprocess(args.solvers, cases, args.fuzz)
    if not args.check_only:
        results = benchmark(args.solvers, cases, args.runs)
        (ROOT / args.output).write_text(json.dumps({"python": sys.version, "runs": args.runs, "results": results}, indent=2) + "\n")


if __name__ == "__main__":
    main()
