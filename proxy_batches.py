"""Batch generation and independent reference copied verbatim from ../compare_4way.py.
Seed and generation order intentionally match that comparison.
"""
import random
from collections import deque
RNG = random.Random(20261210)

# ---------- independent reference BFS ----------
def ref_answers(mazes):
    out = []
    for (R, C, grid) in mazes:
        sr = sc = er = ec = -1
        for r in range(R):
            for c in range(C):
                ch = grid[r][c]
                if ch == "S":
                    sr, sc = r, c
                elif ch == "E":
                    er, ec = r, c
        dq = deque([(sr, sc, 0)])
        seen = {(sr, sc)}
        ans = -1
        while dq:
            r, c, d = dq.popleft()
            if r == er and c == ec:
                ans = d
                break
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nr, nc = r + dr, c + dc
                if 0 <= nr < R and 0 <= nc < C and (nr, nc) not in seen and grid[nr][nc] != "#":
                    seen.add((nr, nc))
                    dq.append((nr, nc, d + 1))
        out.append(ans)
    return out


def to_input(mazes):
    lines = [str(len(mazes))]
    for (R, C, grid) in mazes:
        lines.append(f"{R} {C}")
        lines.extend("".join(row) for row in grid)
    return ("\n".join(lines) + "\n").encode()


# ---------- generators ----------
def blank(R, C):
    return [["#" for _ in range(C)] for _ in range(R)]


def snake_maze(R, C, target=None):
    """A true 1-wide serpentine corridor: horizontal runs separated by a
    wall row, joined only at alternating ends. The ONLY route from S to E
    is the whole corridor, so the answer is the corridor length (~target,
    170..4039). The rest of the R x C grid is wall, so the open ratio is
    low and v10's bipartite dispatch (open ratio < 0.7) triggers, exactly
    like the hidden serpentines."""
    if target is None:
        target = 1000
    # runs of width w, k runs; path ~= k*w + 2*(k-1)
    w = max(20, min(C - 2, 60))
    k = max(2, (target + 2) // (w + 2))
    need_rows = 2 * k
    if need_rows > R - 2:
        k = max(2, (R - 2) // 2)
        need_rows = 2 * k
    r0 = (R - need_rows) // 2
    c0 = (C - w) // 2
    g = blank(R, C)
    path = []
    for i in range(k):
        r = r0 + 2 * i
        if i % 2 == 0:
            cols = range(c0, c0 + w)
        else:
            cols = range(c0 + w - 1, c0 - 1, -1)
        for c in cols:
            path.append((r, c))
        if i < k - 1:
            ec = c0 + w - 1 if i % 2 == 0 else c0
            path.append((r + 1, ec))  # connector cell between runs
    for (r, c) in path:
        g[r][c] = "."
    sr, sc = path[0]
    er, ec = path[-1]
    g[sr][sc] = "S"
    g[er][ec] = "E"
    return (R, C, g)


def spiral_maze(R, C):
    g = [["." for _ in range(C)] for _ in range(R)]
    # concentric walls with one gap each, alternating sides
    top, bot, lef, rig = 0, R - 1, 0, C - 1
    ring = 0
    while top + 1 < bot and lef + 1 < rig:
        for c in range(lef, rig + 1):
            g[top][c] = "#"
            g[bot][c] = "#"
        for r in range(top, bot + 1):
            g[r][lef] = "#"
            g[r][rig] = "#"
        # gap
        if ring % 2 == 0:
            g[top][rig] = "."
        else:
            g[bot][lef] = "."
        top += 2
        bot -= 2
        lef += 2
        rig -= 2
        ring += 1
    g[0][0] = "S"
    g[R - 1][C - 1] = "E"
    # ensure connectivity of S/E cells
    if g[0][1] == "#":
        g[0][1] = "."
    if g[R - 1][C - 2] == "#":
        g[R - 1][C - 2] = "."
    return (R, C, g)


def perfect_maze(R, C, braid=0.0):
    """Recursive backtracker on a cell grid; odd dims; braid adds loops."""
    cr, cc = (R - 1) // 2, (C - 1) // 2
    g = blank(R, C)
    stack = [(0, 0)]
    seen = {(0, 0)}
    while stack:
        r, c = stack[-1]
        nbs = []
        for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < cr and 0 <= nc < cc and (nr, nc) not in seen:
                nbs.append((nr, nc, dr, dc))
        if not nbs:
            stack.pop()
            continue
        nr, nc, dr, dc = RNG.choice(nbs)
        seen.add((nr, nc))
        g[2 * r + 1][2 * c + 1] = "."
        g[2 * r + 1 + dr][2 * c + 1 + dc] = "."
        stack.append((nr, nc))
    if braid:
        for _ in range(int(cr * cc * braid)):
            r = RNG.randrange(1, R - 1)
            c = RNG.randrange(1, C - 1)
            if g[r][c] == "#" and RNG.random() < 0.5:
                g[r][c] = "."
    # S/E at two far open cells
    opens = [(r, c) for r in range(R) for c in range(C) if g[r][c] == "."]
    sr, sc = opens[0]
    er, ec = opens[-1]
    g[sr][sc] = "S"
    g[er][ec] = "E"
    return (R, C, g)


def random_walls(R, C, density):
    g = [["." for _ in range(C)] for _ in range(R)]
    for r in range(R):
        for c in range(C):
            if RNG.random() < density:
                g[r][c] = "#"
    sr, sc = RNG.randrange(R), RNG.randrange(C)
    er, ec = RNG.randrange(R), RNG.randrange(C)
    g[sr][sc] = "S"
    g[er][ec] = "E"
    return (R, C, g)


def rooms_maze(R, C):
    g = [["." for _ in range(C)] for _ in range(R)]
    # wall lines every ~10 cells; ONE door per room per wall segment
    # (a single door per whole wall line would seal most rooms)
    step = 10
    for r in range(0, R, step):
        c = 0
        while c < C:
            seg_end = min(C, c + step)
            for cc in range(c, seg_end):
                g[r][cc] = "#"
            # door inside this segment, not on a vertical wall line
            dc = RNG.randrange(c + 1, seg_end) if seg_end - c > 1 else c
            if dc % step != 0:
                g[r][dc] = "."
            c = seg_end
    for c in range(0, C, step):
        r = 0
        while r < R:
            seg_end = min(R, r + step)
            for rr in range(r, seg_end):
                g[rr][c] = "#"
            dr = RNG.randrange(r + 1, seg_end) if seg_end - r > 1 else r
            if dr % step != 0:
                g[dr][c] = "."
            r = seg_end
    g[1][1] = "S"
    g[R - 2][C - 2] = "E"
    return (R, C, g)


def pocket_maze(R, C, reachable=False):
    g = [["." for _ in range(C)] for _ in range(R)]
    # small walled pocket around E
    pr, pc = R // 2, C // 2
    for r in range(pr - 2, pr + 3):
        for c in range(pc - 2, pc + 3):
            if 0 <= r < R and 0 <= c < C:
                if r in (pr - 2, pr + 2) or c in (pc - 2, pc + 2):
                    g[r][c] = "#"
    g[pr][pc] = "E"
    if reachable:
        g[pr - 2][pc] = "."
    g[1][1] = "S"
    return (R, C, g)


def edge_maze(kind):
    if kind == 0:
        return (2, 2, [["S", "."], [".", "E"]])
    if kind == 1:
        row = ["."] * 120
        row[0] = "S"
        row[-1] = "E"
        return (2, 120, [row[:], row[:]])
    if kind == 2:
        g = [[".", "."] for _ in range(120)]
        g[0][0] = "S"
        g[119][0] = "E"
        return (120, 2, g)
    if kind == 3:  # E reachable only across a diagonal gap
        g = [[".", "#", "."], ["#", ".", "#"], [".", "#", "."]]
        g[0][0] = "S"
        g[2][2] = "E"
        return (3, 3, g)
    if kind == 4:  # S boxed in
        g = [["#", "#", "#"], ["#", "S", "#"], ["#", "#", "."]]
        g[2][2] = "E"
        return (3, 3, g)
    return random_walls(RNG.randint(2, 40), RNG.randint(2, 40), 0.3)


# ---------- batches mirroring RULES.txt hidden tests ----------
def build_batches():
    b = {}
    b["f-edge 64 mazes (2-40)"] = [edge_maze(i % 6) for i in range(64)]
    b["f-random 64 (30-60)"] = [random_walls(RNG.randint(30, 60), RNG.randint(30, 60), 0.35) for _ in range(64)]
    b["f-mixed 64 (2-70)"] = [random_walls(RNG.randint(2, 70), RNG.randint(2, 70), RNG.choice([0.2, 0.35, 0.5])) for _ in range(64)]
    b["f-dense 37 (40-120)"] = [random_walls(RNG.randint(40, 120), RNG.randint(40, 120), 0.40) for _ in range(37)]
    b["f-mixed2 31 (4-118)"] = [random_walls(RNG.randint(4, 118), RNG.randint(4, 118), RNG.choice([0.15, 0.3, 0.45])) for _ in range(31)]
    b["f-rooms 29 (41-119)"] = [rooms_maze(RNG.randint(41, 119), RNG.randint(41, 119)) for _ in range(29)]
    b["f-open 19 (81-120)"] = [random_walls(RNG.randint(81, 120), RNG.randint(81, 120), 0.05) for _ in range(19)]
    b["f-pocket 26 (23 unreachable)"] = [pocket_maze(RNG.randint(40, 120), RNG.randint(40, 120), reachable=(i >= 23)) for i in range(26)]
    b["f-cave 19 (60-120)"] = [random_walls(RNG.randint(60, 120), RNG.randint(60, 120), 0.12) for _ in range(19)]
    serp = []
    for _ in range(39):
        # hidden serpentines: grid 30..117 rows/cols, answer 170..4039,
        # corridor sparse inside a big grid (low open ratio)
        target = RNG.randint(170, 4039)
        R = RNG.randint(30, 117)
        C = RNG.randint(30, 117)
        if RNG.random() < 0.6:
            serp.append(snake_maze(R, C, target))
        else:
            # spiral sized so its path is ~target: rings cover ~half the cells
            side = max(30, min(117, int((2 * target) ** 0.5) + 2))
            serp.append(spiral_maze(side, side))
    b["f-serpentine 39 (30-117)"] = serp
    b["f-braided 31 (60-120)"] = [perfect_maze(RNG.randrange(61, 121, 2), RNG.randrange(61, 121, 2), braid=0.15) for _ in range(31)]
    b["f-single 120x120"] = [perfect_maze(119, 119, braid=0.2)]
    return b


