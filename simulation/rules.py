"""The 2026 rules for ranking a group and the third-placed teams."""
from __future__ import annotations


def table(teams, results) -> dict:
    """Points, goal difference and goals from [(home, away, home goals, away goals)]."""
    out = {t: [0, 0, 0] for t in teams}
    for h, a, x, y in results:
        if h in out and a in out:
            out[h][0] += 3 if x > y else 1 if x == y else 0
            out[a][0] += 3 if y > x else 1 if x == y else 0
            out[h][1] += x - y
            out[a][1] += y - x
            out[h][2] += x
            out[a][2] += y
    return {t: tuple(v) for t, v in out.items()}


def _split(teams, key) -> list[list]:
    """Teams in blocks of equal key, best first."""
    blocks = {}
    for t in teams:
        blocks.setdefault(key(t), []).append(t)
    return [blocks[k] for k in sorted(blocks, reverse=True)]


def _head_to_head(tied, results) -> list[list]:
    """Criteria a to c among the tied teams only, applied again to any who stay level."""
    among = table(tied, results)
    blocks = _split(tied, among.get)
    if len(blocks) == 1:
        return blocks
    return [b for block in blocks for b in ([block] if len(block) == 1 else _head_to_head(block, results))]


def rank_group(teams, results, ranking) -> list:
    """Best to worst. Cards are not simulated, so level teams go straight to the FIFA ranking."""
    overall, order = table(teams, results), []
    for block in _split(teams, lambda t: overall[t][0]):
        for tied in ([block] if len(block) == 1 else _head_to_head(block, results)):
            order += sorted(tied, key=lambda t: (-overall[t][1], -overall[t][2], ranking[t]))
    return order


def best_thirds(thirds, ranking) -> list:
    """The eight groups whose third team goes through. `thirds` is {group: (team, (points, difference, goals))}."""
    order = sorted(thirds, key=lambda g: (*(-v for v in thirds[g][1]), ranking[thirds[g][0]]))
    return sorted(order[:8])
