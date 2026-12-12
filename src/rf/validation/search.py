"""Exhaustive least-squares search using within-segment sums.

Only rankings use the fast formulas. Refit the winners on the original data.
Uncertain rankings and poorly conditioned designs go to the reference search.
"""
import numpy as np


def _prefix(a):
    return np.concatenate([np.zeros((*a.shape[:-1], 1)), np.cumsum(a, axis=-1)], axis=-1)


class Profiles:
    """One cost path, one or more price paths. All cuts index the first later row."""

    def __init__(self, prices, costs, model):
        if model not in ("C", "C/S"):
            raise ValueError("Unknown break model")
        self.model = model
        x = costs - costs.mean()
        y = np.atleast_2d(prices)
        y = y - y.mean(axis=1, keepdims=True)
        self.n = len(x)
        self.rows = np.arange(len(y))[:, None]
        self.sx, self.xx = _prefix(x), _prefix(x*x)
        self.sy, self.xy = _prefix(y), _prefix(y*x)
        self.total = np.sum(y*y, axis=1)
        self.unsafe = (self.xx[-1] <= 1e-12 * (costs @ costs)) | (
            self.total <= 1e-12 * np.sum(np.atleast_2d(prices)**2, axis=1))

    def scores(self, k, first=None):
        # Project off the segment means. For C, pool the centred cross-products
        # before fitting the common slope. C/S fits a slope in each segment.
        if first is None:
            edges = (0, k, self.n)
        else:
            edges = (0, np.minimum(k, first), np.maximum(k, first), self.n)
        explained = xx = xy = 0.
        with np.errstate(divide="ignore", invalid="ignore"):
            for a, b in zip(edges, edges[1:]):
                count = b - a
                dx = self.sx[b] - self.sx[a]
                dy = self.sy[self.rows, b] - self.sy[self.rows, a]
                sxx = self.xx[b] - self.xx[a] - dx*dx / count
                sxy = self.xy[self.rows, b] - self.xy[self.rows, a] - dx*dy / count
                explained = explained + dy*dy / count
                if self.model == "C/S":
                    explained += np.where(sxx > self.xx[-1]*1e-8, sxy*sxy/sxx, np.nan)
                else:
                    xx = xx + sxx
                    xy = xy + sxy
            if self.model == "C":
                explained += np.where(xx > self.xx[-1]*1e-8, xy*xy/xx, np.nan)
        return self.total[:, None] - explained

    def winners(self, grid, first=None, spacing=0):
        eligible = (np.ones((len(self.rows), len(grid)), dtype=bool) if first is None
                    else np.abs(first[:, None] - grid) >= spacing)
        # Excluded cuts may coincide with the first break. Substitute a legal
        # cut for arithmetic only, then remove those entries from consideration.
        k = grid if first is None else np.where(
            eligible, grid, grid[eligible.argmax(axis=1), None])
        scores = self.scores(k, None if first is None else first[:, None])
        scores[~eligible] = np.inf
        bad = self.unsafe | np.any(eligible & ~np.isfinite(scores), axis=1)
        best = grid[np.argmin(scores, axis=1)]
        if len(grid) > 1:
            pair = np.partition(scores, 1, axis=1)[:, :2]
            with np.errstate(invalid="ignore"):
                bad |= pair[:, 1] - pair[:, 0] <= 1e-8 * self.total
        return best, bad
