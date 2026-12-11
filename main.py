"""64-Maze Blitz v12: exact corridor and windowed bitset shortest paths.

Each raw row includes a newline wall so bit shifts cannot wrap around.
Manhattan fast paths prove optimality before returning; forced corridors
are collapsed by strided byte scans; the remaining graph uses v11's
bidirectional, eight-layer BFS with sliding frontier windows.

Single source file, standard library only. Reads /input/<id>.in and writes
/output/<id>.out, with explicit file arguments or stdin/stdout for local use.
"""
import os
import sys
_T01 = bytes.maketrans(b'.SE#\n', b'11100')
_T10 = bytes.maketrans(b'#.SE', b'0111')


def _fast(b, w, si, ei):
    sr, sc = divmod(si, w)
    er, ec = divmod(ei, w)
    dr, dc = abs(sr - er), abs(sc - ec)
    manh = dr + dc
    if manh == 1:
        return 1
    r0, r1 = (sr, er) if sr <= er else (er, sr)
    c0, c1 = (sc, ec) if sc <= ec else (ec, sc)
    if (b.find(35, sr * w + c0, sr * w + c1 + 1) < 0 and
            35 not in b[r0 * w + ec:r1 * w + ec + 1:w]):
        return manh
    if (b.find(35, er * w + c0, er * w + c1 + 1) < 0 and
            35 not in b[r0 * w + sc:r1 * w + sc + 1:w]):
        return manh
    # Either successful monotone walk proves a Manhattan-length route.
    if manh >= 10:
        rs, cs = (w if er > sr else -w), (1 if ec > sc else -1)
        u, rr, cc = si, dr, dc
        while rr or cc:
            vr = rr and b[u + rs] > 35
            vc = cc and b[u + cs] > 35
            if vr and (rr >= cc or not vc):
                u += rs
                rr -= 1
            elif vc:
                u += cs
                cc -= 1
            else:
                break
        else:
            return manh
        u, rr, cc, rs, cs = ei, dr, dc, -rs, -cs
        while rr or cc:
            vr = rr and b[u + rs] > 35
            vc = cc and b[u + cs] > 35
            if vr and (rr >= cc or not vc):
                u += rs
                rr -= 1
            elif vc:
                u += cs
                cc -= 1
            else:
                return None
        return manh


def _walk(b, w, n, R, C, u, p, tgt):
    # Horizontal and vertical runs share one strided scan. Newline bytes
    # separate rows; the side scans stop a jump at its nearest branch.
    k = 0
    while True:
        if u == tgt:
            return u, k, 1
        # A forced walk of n steps has repeated a cell: its component is
        # a closed cycle, and the target was not on that cycle.
        if k >= n:
            return u, k, 2
        nb = -1
        for v in (u - 1, u + 1, u - w, u + w):
            if 0 <= v < n and v != p and b[v] > 35:
                if nb >= 0:
                    return u, k, 0
                nb = v
        if nb < 0:
            return u, k, 2
        d = nb - u
        r, c = divmod(u, w)
        if d == 1 or d == -1:
            lo, hi, step = r * w, (r + 1) * w - 1, 1
            left, right = (w if r else 0), (-w if r < R - 1 else 0)
        else:
            lo, hi, step = c, n, w
            left, right = (1 if c else 0), (-1 if c < C - 1 else 0)
        if d > 0:
            run = b[u:hi:step]
            m = run.find(35)
            if m < 0:
                m = len(run)
            delta = tgt - u
            end = u + m * step
            j = m - 1
            for side in (left, right):
                if side:
                    x = b[u - side:end - side:step].translate(_T10).find(49, 1)
                    if 0 <= x < j:
                        j = x
        else:
            run = b[lo:u + 1:step]
            start = run.rfind(35) + 1
            m = len(run) - start
            delta = u - tgt
            begin = u - (m - 1) * step
            j = 0
            for side in (left, right):
                if side:
                    x = b[begin - side:u + 1 - side:step].translate(_T10).rfind(49, 0, m - 1)
                    if x > j:
                        j = x
            j = m - 1 - j
        if delta >= 0 and delta % step == 0 and delta // step < m:
            return tgt, k + delta // step, 1
        p, u = u + (j - 1) * d, u + j * d
        k += j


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
    # Grid graphs are bipartite: when expanding an exact BFS layer, only
    # the preceding layer needs excluding. Eight exact layers are checked
    # for a meeting in distance order, using the endpoints' parity.
    mf = int(b.translate(_T01), 2)
    n1 = n - 1
    manh = abs(s_pos // w - e_pos // w) + abs(s_pos % w - e_pos % w)
    pd = (a + manh + bb) & 1
    pad = 9 * w
    mar = 8 * w
    shr = 18 * w

    sides = []
    for cell, distance in ((s_pos, a), (e_pos, bb)):
        bit = n1 - cell
        lo = 0 if bit <= pad else bit - pad
        hi = n if bit + pad + 1 >= n else bit + pad + 1
        mask = (mf >> lo) & ((1 << (hi - lo)) - 1)
        sides.append((1 << (bit - lo), 0, distance, lo, hi, mask))
    S, E = sides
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
    in_path = out_path = None
    if len(sys.argv) > 1:
        in_path = sys.argv[1]
        out_path = sys.argv[2] if len(sys.argv) > 2 else None
    else:
        try:
            name = next(name for name in os.listdir("/input") if name.endswith(".in"))
        except (OSError, StopIteration):
            pass
        else:
            in_path = "/input/" + name
            out_path = "/output/" + name[:-3] + ".out"
    if in_path:
        with open(in_path, "rb") as f:
            data = f.read()
    else:
        data = sys.stdin.buffer.read()
    if not data.endswith(b"\n"):
        data += b"\n"
    find = data.find
    end = find(10)
    count = int(data[:end])
    pos = end + 1
    answers = []
    for _ in range(count):
        end = find(10, pos)
        R, C = map(int, data[pos:end].split())
        pos = end + 1
        end = pos + R * (C + 1)
        answers.append(str(solve_maze(data[pos:end], R, C)))
        pos = end
    text = "\n".join(answers) + "\n"
    if out_path:
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        with open(out_path, "w") as f:
            f.write(text)
    else:
        sys.stdout.write(text)

if __name__ == "__main__":
    main()
    sys.stdout.flush()
    os._exit(0)
