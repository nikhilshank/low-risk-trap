"""Long-only portfolio optimizers.

min_variance       continuous Markowitz, no limit on the number of stocks
cardinality(...)   hold at most k stocks, optimize the weights       ("optimized weights")
equal_selection    hold exactly k stocks at 1/k each                 ("equal weights")
risk_parity        every stock contributes the same share of the risk
hierarchical_risk_parity   split money down a family tree of similar stocks

The k-stock problems are mixed-integer quadratic programs. The default solver is a multi-start
swap search: hold a set of k stocks, try exchanging one for another, keep the best improvement,
stop when no swap helps. Weights for a fixed set are solved exactly. It needs no license, but it
does not prove optimality. `gurobi_cardinality` does, given a full (e.g. academic) license.
"""
import numpy as np
from scipy.cluster.hierarchy import leaves_list, linkage
from scipy.optimize import nnls
from scipy.spatial.distance import pdist

_PENALTY = 1e4


def _factor(cov):
    """Upper-triangular U with U.T @ U = cov, scaled to unit average variance."""
    scale = np.trace(cov) / len(cov)
    c = cov / scale
    jitter = 0.0
    while True:
        try:
            return np.linalg.cholesky(c + jitter * np.eye(len(c))).T
        except np.linalg.LinAlgError:
            jitter = max(jitter * 10, 1e-10)


def _solve_weights(U, mu, target):
    """min |U x|^2  s.t. sum x = 1, mu.x >= target, x >= 0, written as nonnegative least squares.
    The return floor gets a slack variable; both constraints get a large penalty weight."""
    n = U.shape[1]
    if target is None:
        A = np.vstack([U, np.full((1, n), _PENALTY)])
        b = np.zeros(len(A)); b[-1] = _PENALTY
        x, _ = nnls(A, b, maxiter=50 * n)
    else:
        if mu.max() < target - 1e-9:
            return None
        m = len(U)
        A = np.zeros((m + 2, n + 1)); A[:m, :n] = U
        A[m, :n] = _PENALTY
        A[m + 1, :n] = _PENALTY * (mu - target); A[m + 1, n] = -_PENALTY
        b = np.zeros(m + 2); b[m] = _PENALTY
        x, _ = nnls(A, b, maxiter=50 * (n + 1))
        x = x[:n]
    return x / x.sum()


def min_variance(cov, mu=None, target=None):
    x = _solve_weights(_factor(cov), mu, target)
    if x is None:
        raise ValueError("target return is above every stock's expected return")
    return x


def risk_parity(cov, tol=1e-10, max_sweeps=1000):
    """Weights where every stock contributes the same risk: x_i * (cov @ x)_i is equal for all i.

    One stock at a time, with the rest fixed, that condition is a quadratic in x_i:
    cov_ii x_i^2 + (risk shared with the others) x_i - 1/n = 0. Take the positive root, move to the
    next stock, and repeat until nothing changes. Positive weights with this property are unique."""
    n = len(cov)
    c = cov * n / np.trace(cov)
    diag = np.diag(c)
    x = 1 / np.sqrt(diag * c.sum())   # close to the right size; any positive start works
    for _ in range(max_sweeps):
        for i in range(n):
            shared = c[i] @ x - diag[i] * x[i]
            x[i] = (-shared + np.sqrt(shared**2 + 4 * diag[i] / n)) / (2 * diag[i])
        if np.abs(x * (c @ x) * n - 1).max() < tol:
            return x / x.sum()
    raise ValueError("risk parity did not converge")


def _cluster_variance(cov, idx):
    """Variance of a group of stocks, each weighted by one over its own variance."""
    sub = cov[np.ix_(idx, idx)]
    w = 1 / np.diag(sub)
    w /= w.sum()
    return w @ sub @ w


def hierarchical_risk_parity(cov):
    """Lopez de Prado (2016). Never inverts the covariance matrix.

    1. Tree: stocks are close if their correlations with every stock are alike (single linkage).
    2. Order: line the stocks up as the tree's leaves, so similar stocks are neighbours.
    3. Split: halve the line repeatedly, giving each half money in inverse proportion to its variance."""
    sd = np.sqrt(np.diag(cov))
    corr = np.clip(cov / np.outer(sd, sd), -1, 1)
    distance = np.sqrt((1 - corr) / 2)
    order = leaves_list(linkage(pdist(distance), "single"))   # pdist compares whole rows, not single pairs
    w = np.ones(len(cov))
    groups = [order]
    while groups:
        group = groups.pop()
        if len(group) == 1:
            continue
        left, right = group[:len(group) // 2], group[len(group) // 2:]
        a, b = _cluster_variance(cov, left), _cluster_variance(cov, right)
        w[left] *= b / (a + b)
        w[right] *= a / (a + b)
        groups += [left, right]
    return w


def _starts(cov, mu, k, target, n_random, rng):
    """Starting sets: largest weights in the unlimited portfolio, lowest variance, highest return, random."""
    n = len(cov)
    relaxed = min_variance(cov, mu, target)
    order = np.lexsort((np.diag(cov), -relaxed))
    yield order[:k]
    yield np.argsort(np.diag(cov))[:k]
    if target is not None:
        yield np.argsort(-mu)[:k]
    pool = order[:max(4 * k, 40)]
    for _ in range(n_random):
        yield rng.choice(pool, k, replace=False)


def equal_selection(cov, mu, k, target=None, n_random=20, seed=0):
    """Pick exactly k stocks, each at 1/k. Every one of the k*(n-k) swaps is scored at once."""
    rng = np.random.default_rng(seed)
    n, diag = len(cov), np.diag(cov)
    need = -np.inf if target is None else target * k - 1e-12
    if np.sort(mu)[-k:].sum() < need:
        raise ValueError("target return not reachable with k equal weights")
    best, best_val = None, np.inf
    for start in _starts(cov, mu, k, target, n_random, rng):
        inside = np.zeros(n, bool); inside[start] = True
        while mu[inside].sum() < need:   # repair: trade the lowest-return pick for the best one left
            out = np.where(inside)[0]; inn = np.where(~inside)[0]
            inside[out[np.argmin(mu[out])]] = False
            inside[inn[np.argmax(mu[inn])]] = True
        while True:
            I, J = np.where(inside)[0], np.where(~inside)[0]
            g = cov[:, I].sum(1)
            delta = (diag[I] - 2 * g[I])[:, None] + (diag[J] + 2 * g[J])[None, :] - 2 * cov[np.ix_(I, J)]
            delta[mu[I].sum() - mu[I][:, None] + mu[J][None, :] < need] = np.inf
            a, b = np.unravel_index(np.argmin(delta), delta.shape)
            if delta[a, b] >= -1e-13:
                break
            inside[I[a]], inside[J[b]] = False, True
        val = cov[np.ix_(inside, inside)].sum()
        if val < best_val:
            best, best_val = inside.copy(), val
    return best / k


def cardinality(cov, mu, k, target=None, n_random=None, n_candidates=40, seed=0):
    """Hold at most k stocks with optimized weights. Swaps are screened by the first-order
    condition, then each surviving swap is solved exactly. Small k gets more restarts, because
    its local optima are worse and its restarts are cheaper."""
    n_random = max(10, 200 // k) if n_random is None else n_random
    rng = np.random.default_rng(seed)
    n = len(cov)
    scale = np.trace(cov) / n
    c = cov / scale
    floor = -np.inf if target is None else target

    def value(idx):
        w = _solve_weights(_factor(c[np.ix_(idx, idx)]), mu[idx], target)
        return (np.inf, None) if w is None else (w @ c[np.ix_(idx, idx)] @ w, w)

    starts = list(_starts(cov, mu, k, target, n_random, rng))
    try:
        starts.append(np.where(equal_selection(cov, mu, k, target, n_random=5, seed=seed) > 0)[0])
    except ValueError:
        pass
    best_val, best_x = np.inf, None
    for start in starts:
        idx = np.array(start)
        if mu[idx].max() < floor:
            idx[-1] = np.argmax(mu)
        val, w = value(idx)
        improved = True
        while improved:
            improved = False
            grad = c[:, idx] @ w                       # marginal risk of adding each stock
            held_mu = w @ mu[idx]
            tilt = 0.0
            if target is not None and held_mu < target + 1e-6:   # return floor binds: price it in
                on = w > 1e-8
                if on.sum() > 1 and np.ptp(mu[idx][on]) > 1e-9:
                    tilt = max(np.polyfit(mu[idx][on], grad[idx][on], 1)[0], 0.0)
            score = grad - tilt * mu
            score[idx] = np.inf
            candidates = np.argsort(score)[:n_candidates]
            for slot in np.argsort(w):                 # try dropping the smallest weight first
                trials = []
                for j in candidates:
                    trial = idx.copy(); trial[slot] = j
                    trials.append((*value(trial), trial))
                t = min(trials, key=lambda r: r[0])
                if t[0] < val * (1 - 1e-9):
                    val, w, idx = t
                    improved = True
                    break
        if val < best_val:
            best_val = val
            best_x = np.zeros(n); best_x[idx] = w
    if best_x is None:
        raise ValueError("no feasible portfolio found")
    return best_x


def gurobi_cardinality(cov, mu, k, target=None, equal=False, gap=0.01, time_limit=30, warm_start=None):
    """Same two problems with an optimality guarantee. Returns (weights, reported gap).
    The free pip license stops at about 200 variables, so a 393-stock run needs a full license."""
    import gurobipy as gp
    n = len(cov)
    model = gp.Model()
    model.Params.OutputFlag = 0
    model.Params.MIPGap = gap
    model.Params.TimeLimit = time_limit
    y = model.addMVar(n, vtype="B")
    model.addConstr(y.sum() == k)
    if equal:
        x = y / k
    else:
        x = model.addMVar(n)
        model.addConstr(x.sum() == 1)
        model.addConstr(x <= y)
        if warm_start is not None:
            x.Start = warm_start
    if target is not None:
        model.addConstr(mu @ x >= target)
    model.setObjective(x @ cov @ x)
    model.optimize()
    weights = y.X / k if equal else x.X
    return weights, model.MIPGap
