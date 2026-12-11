"""Exhaustive small grids and corridor/window regressions for v12."""
from pathlib import Path
import random

import proxy_batches as proxy
import validate


def transform(maze, transpose=False, flip_r=False, flip_c=False):
    r, c, grid = maze
    grid = [row[:] for row in grid]
    if transpose:
        grid = [list(row) for row in zip(*grid)]
        r, c = c, r
    if flip_r:
        grid.reverse()
    if flip_c:
        grid = [row[::-1] for row in grid]
    return r, c, grid


def variations(maze):
    for transpose in (False, True):
        for flip_r in (False, True):
            for flip_c in (False, True):
                item = transform(maze, transpose, flip_r, flip_c)
                yield item
                # Endpoint reversal exercises every direction of corridor jumps.
                r, c, grid = item
                yield r, c, [["E" if ch == "S" else "S" if ch == "E" else ch for ch in row] for row in grid]


def small_mazes():
    for r, c in ((2, 2), (2, 3), (3, 2), (3, 3)):
        n = r * c
        for s in range(n):
            for e in range(n):
                if s == e:
                    continue
                others = [i for i in range(n) if i not in (s, e)]
                for mask in range(1 << len(others)):
                    cells = ["#"] * n
                    cells[s], cells[e] = "S", "E"
                    for bit, i in enumerate(others):
                        if mask & (1 << bit):
                            cells[i] = "."
                    yield r, c, [cells[i:i + c] for i in range(0, n, c)]


def regressions():
    rng = random.Random(246812)
    for r, c in ((7, 9), (50, 120), (120, 50), (120, 120)):
        # Isolated closed ring, with S at a corner or within a straight run.
        for start_c in (1, c // 2):
            grid = [["#"] * c for _ in range(r)]
            for col in range(1, c - 1):
                grid[1][col] = grid[r - 2][col] = "."
            for row in range(1, r - 1):
                grid[row][1] = grid[row][c - 2] = "."
            grid[1][start_c], grid[r // 2][c // 2] = "S", "E"
            yield from variations((r, c, grid))
        # Long sparse corridors, with target before/after turns and branches.
        snake = proxy.snake_maze(r if r > 20 else 30, c if c > 20 else 30, 4039)
        yield from variations(snake)
        sr, sc, original = snake
        for _ in range(8):
            grid = [row[:] for row in original]
            for _ in range(20):
                row, col = rng.randrange(sr), rng.randrange(sc)
                if grid[row][col] == "#":
                    grid[row][col] = "."
            yield from variations((sr, sc, grid))
    proxy.RNG.seed(512344)
    for _ in range(24):
        r, c = rng.randrange(51, 121, 2), rng.randrange(51, 121, 2)
        yield from variations(proxy.perfect_maze(r, c, braid=rng.choice((0, 0.05, 0.15, 0.5))))
    # Open grids with a wall requiring detours beyond several window margins.
    for r, c in ((50, 120), (120, 50), (120, 120)):
        grid = [["."] * c for _ in range(r)]
        for row in range(r - 1):
            grid[row][c // 2] = "#"
        grid[0][c // 2 - 1], grid[0][c // 2 + 1] = "S", "E"
        yield from variations((r, c, grid))


def main():
    solve = validate.load_solver(Path(__file__).resolve().parent / "main.py")
    totals = []
    for label, generate in (("exhaustive small grids", small_mazes), ("structured regressions", regressions)):
        count = 0
        for r, c, grid in generate():
            expected = proxy.ref_answers([(r, c, grid)])[0]
            data = ("\n".join("".join(row) for row in grid) + "\n").encode()
            got = solve(data, r, c)
            assert got == expected, (label, count, r, c, got, expected, data)
            count += 1
        totals.append((label, count))
        print(f"{label}: {count} passed", flush=True)
    return totals


if __name__ == "__main__":
    main()
