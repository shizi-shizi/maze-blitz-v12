"""64-Maze Blitz: v11 solver (written from scratch).

Design, measured against v10 and Antigravity's 2-Tier on the 12-batch
final proxy (see compare_3way.py):

1. Layout: each maze is kept as raw bytes, one row per line including its
   trailing newline, so a row occupies w = C+1 bytes.  The newline byte is
   a wall (its bit is 0 in the open mask), which doubles as the padding
   column that stops bit shifts from wrapping between rows.  A cell's bit
   is 1 << (n-1-i) where i is its index in the byte string.

2. Exact fast paths first (all return the Manhattan distance only when a
   Manhattan-length route is proven clear): adjacent, straight row/column,
   L-shape (both orders), and a greedy walk toward E that only counts when
   it actually reaches E.

3. Forced-corridor collapse: from S and from E, follow the unique path
   while each cell has exactly one way forward.  Whole straight runs are
   jumped in C speed (bytes.find / bytes.count via translate) after
   proving both neighbouring rows/columns are walls along the run, so a
   3000-step serpentine costs a handful of jumps instead of 3000 Python
   steps.  Dead end -> -1; reaching the target -> done; a branch stops
   the walk and the remaining core goes to BFS.

4. Bidirectional bitset BFS, 8 steps unrolled per Python iteration,
   always expanding the smaller frontier (bit_count).  Layers are exact;
   the meeting test uses the parity of the remaining Manhattan distance.

Everything is exact: no heuristic may return a wrong distance.
Stdlib only.  Same I/O contract as v10 (argv paths, else /input + /output,
else stdin/stdout).
"""

import os
import sys

# byte -> '1' for open cells ('.', 'S', 'E'), '0' for everything else
_T01 = bytes([49 if i in (46, 69, 83) else 48 for i in range(256)])
# byte -> '0' for '#', '1' for everything else (find first non-wall)
_T10 = bytes([48 if i == 35 else 49 for i in range(256)])


def _fast(b, w, si, ei):
    """Exact Manhattan fast paths.  Returns the answer or None."""
    sr, sc = divmod(si, w)
    er, ec = divmod(ei, w)
    dr = sr - er if sr >= er else er - sr
    dc = sc - ec if sc >= ec else ec - sc
    manh = dr + dc
    if manh == 1:
        return 1
    r0, r1 = (sr, er) if sr <= er else (er, sr)
    c0, c1 = (sc, ec) if sc <= ec else (ec, sc)
    if dr == 0:
        if b.find(35, sr * w + c0, sr * w + c1 + 1) < 0:
            return manh
    elif dc == 0:
        if 35 not in b[r0 * w + ec:r1 * w + ec + 1:w]:
            return manh
    else:
        # L-shape: along S's row, then down/up E's column
        if b.find(35, sr * w + c0, sr * w + c1 + 1) < 0 and \
                35 not in b[r0 * w + ec:r1 * w + ec + 1:w]:
            return manh
        # L-shape: along E's row, then down/up S's column
        if b.find(35, er * w + c0, er * w + c1 + 1) < 0 and \
                35 not in b[r0 * w + sc:r1 * w + sc + 1:w]:
            return manh
    if manh >= 10:
        # greedy walk: only Manhattan-reducing steps; counts only if it
        # actually arrives at E (then manh steps is optimal)
        rs = w if er > sr else -w
        cs = 1 if ec > sc else -1
        u = si
        rr, cc = dr, dc
        while rr or cc:
            if rr >= cc:
                if rr and b[u + rs] > 35:
                    u += rs
                    rr -= 1
                    continue
                if cc and b[u + cs] > 35:
                    u += cs
                    cc -= 1
                    continue
                break
            else:
                if cc and b[u + cs] > 35:
                    u += cs
                    cc -= 1
                    continue
                if rr and b[u + rs] > 35:
                    u += rs
                    rr -= 1
                    continue
                break
        else:
            return manh
    return None


def _walk(b, w, n, R, C, u, p, tgt):
    """Follow the forced corridor from cell u (arrived from p).

    Returns (pos, dist, code): code 1 = reached tgt, 2 = dead end
    (target unreachable), 0 = stopped at a branch cell.
    Straight runs are jumped whole in C speed once both neighbouring
    lines are proven to be walls along the run.
    """
    find35 = b.find
    rfind35 = b.rfind
    k = 0
    while True:
        if u == tgt:
            return u, k, 1
        nb = -1
        cnt = 0
        for v in (u - 1, u + 1, u - w, u + w):
            if 0 <= v < n and v != p and b[v] > 35:
                nb = v
                cnt += 1
                if cnt > 1:
                    break
        if cnt == 0:
            return u, k, 2
        if cnt > 1:
            return u, k, 0
        d = nb - u
        r = u // w
        c = u - r * w
        if d == 1 or d == -1:
            # ---- horizontal run on row r ----
            if d == 1:
                e = find35(35, u, (r + 1) * w - 1)
                if e < 0:
                    e = (r + 1) * w - 1
                lo, hi = u, e
            else:
                a = rfind35(35, r * w, u + 1)
                if a < 0:
                    a = r * w - 1
                lo, hi = a + 1, u + 1
            m = hi - lo
            if lo <= tgt < hi:
                return tgt, k + (tgt - u if d == 1 else u - tgt), 1
            c0 = lo - r * w
            c1 = hi - r * w
            j = -1
            if d == 1:
                # travelling right: nearest branch to u is the FIRST open
                # cell in the neighbouring rows.  Offset 0 is u itself:
                # the cell there can only be p (u has exactly one open
                # neighbour), never a branch, so search from 1.
                if r > 0:
                    ju = b[(r - 1) * w + c0:(r - 1) * w + c1].translate(_T10).find(49, 1)
                    if ju >= 0:
                        j = ju
                if r < R - 1:
                    jd = b[(r + 1) * w + c0:(r + 1) * w + c1].translate(_T10).find(49, 1)
                    if jd >= 0 and (j < 0 or jd < j):
                        j = jd
            else:
                # travelling left: nearest branch to u is the LAST open
                # cell; offset m-1 is u itself (its neighbour there can
                # only be p, never a branch), so search below it
                if r > 0:
                    ju = b[(r - 1) * w + c0:(r - 1) * w + c1].translate(_T10).rfind(49, 0, m - 1)
                    if ju >= 0:
                        j = ju
                if r < R - 1:
                    jd = b[(r + 1) * w + c0:(r + 1) * w + c1].translate(_T10).rfind(49, 0, m - 1)
                    if jd >= 0 and (j < 0 or jd > j):
                        j = jd
            if j < 0:
                # whole run forced: jump to its far end
                if d == 1:
                    p, u = hi - 2, hi - 1
                else:
                    p, u = lo + 1, lo
                k += m - 1
            else:
                # jump to the first branch cell of the run
                if d == 1:
                    p, u = lo + j - 1, lo + j
                    k += j
                else:
                    p, u = lo + j + 1, lo + j
                    k += m - 1 - j
        else:
            # ---- vertical run in column c ----
            if d == w:
                col = b[u::w]
                x = col.find(35)
                m = x if x >= 0 else R - r
                jj = (tgt - u) // w if (tgt - u) % w == 0 else -1
                if 0 <= jj < m:
                    return tgt, k + jj, 1
                j = -1
                # travelling down: nearest branch to u is the FIRST open
                # cell in the neighbouring columns.  Offset 0 is u
                # itself: the cell there can only be p, never a branch,
                # so search from 1.
                if c > 0:
                    jl = b[u - 1:u - 1 + m * w:w].translate(_T10).find(49, 1)
                    if jl >= 0:
                        j = jl
                if c < C - 1:
                    jr = b[u + 1:u + 1 + m * w:w].translate(_T10).find(49, 1)
                    if jr >= 0 and (j < 0 or jr < j):
                        j = jr
                if j < 0:
                    p, u = u + (m - 2) * w, u + (m - 1) * w
                    k += m - 1
                else:
                    p, u = u + (j - 1) * w, u + j * w
                    k += j
            else:  # d == -w
                col = b[c:u + 1:w]
                x = col.rfind(35)
                arow = x if x >= 0 else -1
                m = r - arow
                jj = (u - tgt) // w if (u - tgt) % w == 0 else -1
                if 0 <= jj < m:
                    return tgt, k + jj, 1
                j = -1
                # travelling up: nearest branch to u is the LAST open
                # cell in the neighbouring columns; offset m-1 is u
                # itself (its neighbour there can only be p), so search
                # below it
                if c > 0:
                    top = (arow + 1) * w + c - 1
                    jl = b[top:top + m * w:w].translate(_T10).rfind(49, 0, m - 1)
                    if jl >= 0:
                        j = jl
                if c < C - 1:
                    top = (arow + 1) * w + c + 1
                    jr = b[top:top + m * w:w].translate(_T10).rfind(49, 0, m - 1)
                    if jr >= 0 and (j < 0 or jr > j):
                        j = jr
                if j < 0:
                    p, u = (arow + 2) * w + c, (arow + 1) * w + c
                    k += m - 1
                else:
                    br = arow + 1 + j
                    p, u = (br + 1) * w + c, br * w + c
                    k += r - br


def _bfs_win(b, w, n, s_pos, e_pos, a, bb):
    """Bidirectional 8-step bitset BFS with a 1-D sliding window.

    The full-grid mask is kept, but each side's frontier lives in a
    small window: a contiguous bit-range [lo, hi) (a slab of ~18 rows)
    centred on that frontier, with ~9 rows of padding.  The frontier
    ints are stored relative to lo, so big-int ops run on ~18*w bits
    instead of n bits.  Before expanding a side, its window is
    re-centred if the frontier has drifted within 8 rows of an edge
    or the window has grown too wide.  The window always contains the
    frontier plus padding, so the search is exact: a shortest path can
    only leave the window through a frontier cell, and the window is
    re-centred before any frontier cell gets near the edge.  On
    small grids the window is the whole grid and this degenerates to
    a plain full-grid bidirectional BFS.
    """
    mf = int(b.translate(_T01), 2)
    n1 = n - 1
    manh = abs(s_pos // w - e_pos // w) + abs(s_pos % w - e_pos % w)
    pd = (a + manh + bb) & 1
    pad = 9 * w
    mar = 8 * w
    shr = 18 * w

    def init(cell, d0):
        b0 = n1 - cell
        lo = 0 if b0 <= pad else b0 - pad
        hi = n if b0 + pad + 1 >= n else b0 + pad + 1
        m = (mf >> lo) & ((1 << (hi - lo)) - 1)
        return [1 << (b0 - lo), 0, d0, lo, hi, m]

    S = init(s_pos, a)
    E = init(e_pos, bb)
    it = 0
    while True:
        it += 1
        if it == 2 or (it > 2 and S[0].bit_length() > E[0].bit_length()):
            S, E = E, S
        f, p, d, lo, hi, m = S
        # ---- re-centre S's window if the frontier nears an edge ----
        # (skipped when the window is already the whole grid)
        if lo > 0 or hi < n:
            fh = f.bit_length()
            fl = (f & -f).bit_length() - 1
            if (fl < mar and lo > 0) or (lo + fh + mar > hi and hi < n) or fl > shr or hi - lo - fh > shr:
                alo = lo + fl
                nlo = 0 if alo <= pad else alo - pad
                nhi = n if lo + fh + pad >= n else lo + fh + pad
                if nlo != lo or nhi != hi:
                    m = (mf >> nlo) & ((1 << (nhi - nlo)) - 1)
                    if nlo >= lo:
                        sh = nlo - lo
                        f >>= sh
                        p >>= sh
                    else:
                        sh = lo - nlo
                        f <<= sh
                        p <<= sh
                    p &= m
                    lo, hi = nlo, nhi
        # ---- 8-step unrolled expansion of S ----
        f1 = ((f << 1) | (f >> 1) | (f << w) | (f >> w)) & (m ^ p)
        f2 = ((f1 << 1) | (f1 >> 1) | (f1 << w) | (f1 >> w)) & (m ^ f)
        f3 = ((f2 << 1) | (f2 >> 1) | (f2 << w) | (f2 >> w)) & (m ^ f1)
        f4 = ((f3 << 1) | (f3 >> 1) | (f3 << w) | (f3 >> w)) & (m ^ f2)
        f5 = ((f4 << 1) | (f4 >> 1) | (f4 << w) | (f4 >> w)) & (m ^ f3)
        f6 = ((f5 << 1) | (f5 >> 1) | (f5 << w) | (f5 >> w)) & (m ^ f4)
        f7 = ((f6 << 1) | (f6 >> 1) | (f6 << w) | (f6 >> w)) & (m ^ f5)
        f8 = ((f7 << 1) | (f7 >> 1) | (f7 << w) | (f7 >> w)) & (m ^ f6)
        # ---- meeting check: shift E's frontier into S's window ----
        ef, ep, ed, elo, ehi, em = E
        if lo < elo + ef.bit_length() and elo < hi:
            fr = ef << (elo - lo) if elo >= lo else ef >> (lo - elo)
            if (d + 1 + ed) & 1 == pd:
                if (f1 | f3 | f5 | f7) & fr:
                    return d + ed + (1 if f1 & fr else 3 if f3 & fr else 5 if f5 & fr else 7)
            elif (f2 | f4 | f6 | f8) & fr:
                return d + ed + (2 if f2 & fr else 4 if f4 & fr else 6 if f6 & fr else 8)
        if not f8:
            return -1
        S = [f8, f7, d + 8, lo, hi, m]


def solve_maze(b, R, C):
    """b: raw maze bytes (R rows of C chars + newline each)."""
    w = C + 1
    n = R * w
    si = b.find(83)  # 'S'
    ei = b.find(69)  # 'E'
    if si < 0 or ei < 0:
        return -1
    ans = _fast(b, w, si, ei)
    if ans is not None:
        return ans
    pos, dist, code = _walk(b, w, n, R, C, si, si, ei)
    if code == 1:
        return dist
    if code == 2:
        return -1
    s_pos, a = pos, dist
    pos, dist, code = _walk(b, w, n, R, C, ei, ei, s_pos)
    if code == 1:
        return a + dist
    if code == 2:
        return -1
    e_pos, bb = pos, dist
    if s_pos == e_pos:
        return a + bb
    return _bfs_win(b, w, n, s_pos, e_pos, a, bb)


def main():
    in_path = None
    out_path = None
    if len(sys.argv) > 1:
        in_path = sys.argv[1]
        if len(sys.argv) > 2:
            out_path = sys.argv[2]
    else:
        try:
            names = os.listdir("/input")
        except OSError:
            names = []
        for name in names:
            if name.endswith(".in"):
                in_path = os.path.join("/input", name)
                out_path = os.path.join("/output", name[:-3] + ".out")
                break
    if in_path is None:
        data = sys.stdin.buffer.read()
        out = sys.stdout
    else:
        with open(in_path, "rb") as f:
            data = f.read()
        out = None
    if not data.endswith(b"\n"):
        data += b"\n"
    find = data.find
    p = find(10)
    t = int(data[:p])
    p += 1
    answers = []
    for _ in range(t):
        nl = find(10, p)
        sp = find(32, p, nl)
        R = int(data[p:sp])
        C = int(data[sp + 1:nl])
        p = nl + 1
        step = R * (C + 1)
        answers.append(str(solve_maze(data[p:p + step], R, C)))
        p += step
    text = "\n".join(answers) + "\n"
    if out is not None:
        out.write(text)
    else:
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "w") as f:
            f.write(text)


if __name__ == "__main__":
    main()
    # Output is already flushed and closed by main(); skip the
    # interpreter shutdown (module teardown / GC) which costs several
    # ms of CPU time on every run.
    os._exit(0)
