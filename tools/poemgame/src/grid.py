"""Deterministic crossing search. Only perpendicular words may share a cell."""

from collections import defaultdict
from random import Random

DIR = {"H": (1, 0), "V": (0, 1)}


def slots(e):
    dx, dy = DIR[e["dir"]]
    return [(e["x"] + i * dx, e["y"] + i * dy) for i in range(len(e["answer"]))]


def valid(cells, start, direction, word):
    x, y = start
    dx, dy = DIR[direction]
    if (x - dx, y - dy) in cells or (x + len(word) * dx, y + len(word) * dy) in cells:
        return False
    crossed = False
    for c in word:
        if (x, y) in cells:
            char, axis = cells[x, y]
            if c != char or axis in (direction, "X"):
                return False
            crossed = True
        elif (x + dy, y + dx) in cells or (x - dy, y - dx) in cells:
            return False
        x, y = x + dx, y + dy
    return crossed or not cells


def add(cells, e):
    out = cells.copy()
    for p, c in zip(slots(e), e["answer"]):
        out[p] = c, ("X" if p in cells else e["dir"])
    return out


def bounds(cells):
    xs, ys = zip(*cells)
    return min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1


def solve(pool, count, seed=23, width=110):
    """Beam search over connected partial grids, with transposed equivalents merged."""
    if not 1 <= count <= len(pool):
        raise ValueError("候选数量不足")
    rng = Random(seed)
    index = defaultdict(list)
    works = [(e.get("author"), e.get("title", n)) for n, e in enumerate(pool)]
    # Alternative lines from the same work are mutually exclusive.
    siblings = {i: {j for j, w in enumerate(works) if w == work} for i, work in enumerate(works)}
    for i, item in enumerate(pool):
        for j, c in enumerate(item["answer"]):
            index[c].append((i, j))
    beam = [({}, {}, set())]
    for depth in range(count):
        choices = []
        seen = set()
        for cells, path, used in beam:
            if not path:
                opts = [(i, 0, 0, "H") for i in range(len(pool))]
            else:
                opts = []
                for (x, y), (c, d) in cells.items():
                    if d == "X":
                        continue
                    axis = "H" if d == "V" else "V"
                    dx, dy = DIR[axis]
                    opts.extend(
                        (i, x - dx * j, y - dy * j, axis) for i, j in index[c] if i not in used
                    )
            for i, x, y, d in opts:
                e = {**pool[i], "x": x, "y": y, "dir": d}
                if not valid(cells, (x, y), d, e["answer"]):
                    continue
                nxt = add(cells, e)
                ox, oy, w, h = bounds(nxt)
                path2 = {**path, i: e}
                key = tuple(
                    sorted((k, a["x"] - ox, a["y"] - oy, a["dir"]) for k, a in path2.items())
                )
                if key in seen:
                    continue
                seen.add(key)
                crosses = [c for c, axis in nxt.values() if axis == "X"]
                features = [a.get("difficulty", 2) for a in path2.values()]
                spread = len(set(features)) + len({a.get("motif") for a in path2.values()})
                balance = abs(sum(1 if a["dir"] == "V" else -1 for a in path2.values()))
                score = (
                    len(crosses) * 30
                    + len(set(crosses)) * 8
                    + spread * 4
                    - balance * 2
                    - w * h * 0.48
                    - abs(w - h) * 2
                    - max(w, h) * 3
                    + rng.uniform(0, 17)
                )
                choices.append((score, (nxt, path2, used | siblings[i])))
        if not choices:
            raise ValueError(f"只排出 {depth} 句，增加共享字的候选句或调整 seed")
        choices.sort(key=lambda a: -a[0])
        beam = [b for _, b in choices[:width]]
    cells, path, _ = beam[0]
    ox, oy, w, h = bounds(cells)
    entries = []
    for i, k in enumerate(sorted(path), 1):
        e = path[k]
        x, y, d = e["x"] - ox, e["y"] - oy, e["dir"]
        if w > h:
            x, y, d = y, x, "H" if d == "V" else "V"
        entries.append({**e, "id": f"{i:02}", "x": x, "y": y, "dir": d})
    return entries


def inspect(entries):
    occupied = defaultdict(list)
    for i, e in enumerate(entries):
        if min(e["x"], e["y"]) < 0:
            raise ValueError("坐标越界")
        for p, c in zip(slots(e), e["answer"]):
            occupied[p].append((i, e["dir"], c))
    graph = {i: set() for i in range(len(entries))}
    for (x, y), owners in occupied.items():
        if len({a[2] for a in owners}) != 1 or len({a[1] for a in owners}) < len(owners):
            raise ValueError(f"交叉冲突 {(x, y)}")
        ids = {a[0] for a in owners}
        for i in ids:
            graph[i].update(ids)
        for dx, dy in DIR.values():
            other = occupied.get((x + dx, y + dy))
            if other and not ids.intersection(a[0] for a in other):
                raise ValueError(f"额外相邻字串 {(x, y)}")
    found = {0}
    for _ in entries:
        found.update(set().union(*(graph[i] for i in found)))
    if not entries or len(found) != len(entries):
        raise ValueError("存在孤立的诗句")
    ox, oy, w, h = bounds(occupied)
    if ox or oy:
        raise ValueError("棋盘原点应从 0 开始")
    return {
        "width": w,
        "height": h,
        "crossings": sum(len(a) == 2 for a in occupied.values()),
        "rows": [
            "".join(occupied[(x, y)][0][2] if (x, y) in occupied else "·" for x in range(w))
            for y in range(h)
        ],
    }


def starters(entries):
    """Cover every line once, preferring crossings and varied interior characters."""
    from functools import lru_cache

    cells = defaultdict(list)
    starts = set()
    for i, e in enumerate(entries):
        for j, (pos, ch) in enumerate(zip(slots(e), e["answer"])):
            if j == 0:
                starts.add(pos)
            cells[pos].append((i, ch, j, len(e["answer"])))
    frequency = defaultdict(int)
    for owners in cells.values():
        frequency[owners[0][1]] += 1
    choices = defaultdict(list)
    for pos, owners in cells.items():
        mask = sum(1 << a[0] for a in owners)
        ch = owners[0][1]
        score = (
            (pos in starts) * 5
            + frequency[ch] * 2
            + sum(abs(2 * j - size + 1) for _, _, j, size in owners)
        )
        for i, *_ in owners:
            choices[i].append((mask, score, pos))

    @lru_cache(None)
    def cover(rest):
        if not rest:
            return 0, 0, ()
        i = (rest & -rest).bit_length() - 1
        opts = []
        for mask, score, pos in choices[i]:
            if rest & mask != mask:
                continue
            n, v, points = cover(rest ^ mask)
            opts.append((n + 1, v + score, (pos,) + points))
        return min(opts, default=(999, 0, ()))

    size, _, positions = cover((1 << len(entries)) - 1)
    if size > len(entries):
        raise ValueError("无法让每句恰好预填一字，请换一个排版种子")
    return [list(p) for p in positions]


def check_starters(entries, points):
    if not isinstance(points, list) or not all(
        isinstance(pos, list) and len(pos) == 2 and all(type(v) is int for v in pos)
        for pos in points
    ):
        raise ValueError("预填格应使用整数坐标")
    fixed = {tuple(pos) for pos in points}
    occupied = {p for e in entries for p in slots(e)}
    if len(fixed) != len(points) or not fixed.issubset(occupied):
        raise ValueError("预填格重复或落在盘外")
    if any(len(fixed.intersection(slots(e))) != 1 for e in entries):
        raise ValueError("每句应恰好有一个预填字")
