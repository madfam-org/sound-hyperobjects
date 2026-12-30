"""Choose playable air paths from the impedance maxima of each assembled bore.

The tablature here describes the virtual instrument. It does not prescribe
a fingering for a particular manufactured instrument or claim its tuning.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np
from scipy.signal import find_peaks

from .field import cents, hz
from .transmission import response


@dataclass(frozen=True)
class Stop:
    note: int
    frequency: float
    height: float
    order: int
    holes: int = 0
    valves: int = 0
    travel: float = 0
    shade: int = -1
    opening: float = 0

    @property
    def error(self):
        return cents(self.frequency, hz(self.note))

    def args(self):
        return {
            "holes": self.holes,
            "valves": self.valves,
            "travel": self.travel,
            "shading": {self.shade: self.opening} if self.shade >= 0 else None,
        }


# Concert-pitch controls on the modeled examples.
LADDERS = {
    "flute": tuple(range(60, 74)),
    "recorder": (72, 74, 76, 77, 79, 81, 83, 84),
    "clarinet": tuple(range(50, 69)),
    "oboe": tuple(range(58, 74)),
    "saxophone": (44, 45, 46, *range(49, 60)),
    "bassoon": (*range(34, 43), *range(46, 57)),
    "bagpipe": (68, 70, 72, 74, 75, 77, 79, 80, 82),
}
REGISTERS = {
    "flute": (60, 96),
    "recorder": (72, 98),
    "oboe": (58, 91),
    "clarinet": (50, 91),
    "saxophone": (44, 76),
    "bassoon": (34, 75),
    "trumpet": (52, 82),
    "trombone": (40, 72),
    "horn": (35, 77),
    "euphonium": (36, 72),
    "tuba": (28, 60),
}


def vent_states(n):
    """Bell-to-inlet ladders, register vents, forked holes and alternate vents."""
    out = {}
    for i in range(n + 1):
        state = (1 << n) - (1 << i)
        out[state] = 0
    for i in range(n + 1):
        state = (1 << n) - (1 << i)
        for upper in (0, 1, 2, 3):
            if upper >= 1 << n:
                continue
            out.setdefault(state | upper, 1)
            for j in range(i + 1, min(n, i + 4)):
                out.setdefault((state & ~(1 << j)) | upper, 2)
    return out


def action_grid(d):
    if d.holes:
        return [Stop(0, 0.0, 0.0, 0, holes=m) for m in vent_states(len(d.holes))]
    if d.slide:
        return [Stop(0, 0.0, 0.0, 0, travel=x) for x in np.linspace(0, 1, 71)]
    return [Stop(0, 0.0, 0.0, 0, valves=m) for m in range(1 << len(d.valves))]


def arguments(states):
    def vector(name):
        v = np.array([getattr(s, name) for s in states])
        return v[0] if np.all(v == v[0]) else v[:, None]

    return {
        "holes": vector("holes"),
        "valves": vector("valves"),
        "travel": vector("travel"),
    }


def survey(d, speed, hi):
    """Find bore resonances over every register. Count only peaks with local contrast."""
    records = []
    states = action_grid(d)
    lo = max(10, min(100, 28000 / d.mm))
    axis = np.geomspace(lo, hi, 2161)
    for i in range(0, len(states), 36):
        group = states[i : i + 36]
        curve = response(d, axis, speed=speed, **arguments(group)).peak
        for s, q in zip(group, np.atleast_2d(curve), strict=True):
            log = np.log(np.maximum(1.0e-15, q))
            ids = find_peaks(log, prominence=0.085)[0]
            idx = ids[axis[ids] < hi * 0.99]
            delta = (
                (log[idx + 1] - log[idx - 1])
                * 0.5
                / (2 * log[idx] - log[idx - 1] - log[idx + 1])
            )
            freq = axis[idx] * np.exp(delta * math.log(axis[1] / axis[0]))
            records.extend(
                replace(s, frequency=float(f), order=j + 1, height=float(y))
                for j, (f, y) in enumerate(zip(freq, q[idx]))
            )
    return records


def refine(d, speed, stops):
    """Optimize pressure (or flow at a flue) locally with a parabolic fit in log space."""
    if not stops:
        return []
    f = np.array([s.frequency for s in stops])
    args = arguments(stops)
    if any(s.shade >= 0 for s in stops):
        if len(stops) > 1:
            raise ValueError("Refine partially covered vents individually")
        args = stops[0].args()
    step = 0.0035
    for _ in range(6):
        grid = f[:, None] * np.exp(np.array([-step, 0, step]))
        z = np.log(np.maximum(response(d, grid, speed=speed, **args).peak, 1e-15))
        a, b, c = z.T
        delta = 0.5 * (c - a) / np.maximum(2 * b - a - c, 1e-14)
        f *= np.exp(step * np.clip(delta, -1, 1))
        step *= 0.34
    values = response(d, f[:, None], speed=speed, **args).peak.ravel()
    return [
        replace(s, frequency=float(f0), height=float(v))
        for s, f0, v in zip(stops, f, values, strict=True)
    ]


def approach(d, speed, s, boundary):
    """Find a continuous control setting whose pressure peak is at the target."""
    goal = hz(s.note)

    def g(x):
        a = boundary(x)
        width = 0.00003
        probe = goal * np.exp(np.array([-width, 0, width]))
        q = np.log(np.maximum(response(d, probe, speed=speed, **a.args()).peak, 1e-15))
        return q[2] - q[0], q[2] - 2 * q[1] + q[0]

    # Find a nearby zero of the frequency derivative with negative curvature.
    from scipy.optimize import brentq

    x = np.linspace(0, 1, 17)
    states = [boundary(v) for v in x]
    f = goal * np.exp(np.array([[-0.00003, 0.00003]]))
    if d.slide:
        vals = response(
            d, f, speed=speed, travel=np.array([p.travel for p in states])[:, None]
        )
    else:
        vals = response(
            d,
            f,
            speed=speed,
            holes=states[0].holes,
            shading={states[0].shade: np.array([p.opening for p in states])[:, None]},
        )
    y = np.diff(np.log(np.maximum(vals.peak, 1e-15)), axis=1).ravel()
    found = []
    for i in np.where(y[1:] * y[:-1] <= 0)[0]:
        root = brentq(lambda t: g(t)[0], x[i], x[i + 1], xtol=1e-9)
        if g(root)[1] < -1.0e-9:
            q = boundary(root)
            amp = float(response(d, goal, speed=speed, **q.args()).peak)
            found.append(replace(q, frequency=goal, height=amp))
    return found


def plan(d, slug, speed):
    """Use physical stops first. Select nearby true partials for upper registers."""
    ladder = LADDERS.get(slug, ())
    start, end = REGISTERS.get(slug, (68, 82))
    offered = survey(d, speed, 1.32 * hz(end))
    pattern = vent_states(len(d.holes)) if d.holes else {}
    main = 1 << len(d.holes)
    chosen = []
    for n in ladder if slug == "bagpipe" else range(start, end + 1):

        def penalty(s, n=n):
            deviation = abs(cents(s.frequency, hz(n)))
            difficulty = pattern.get(s.holes, 0) + s.valves.bit_count() * 0.5
            return (
                deviation
                + 1.75 * difficulty
                + 1.1 * s.order
                - 2 * math.log(max(0.01, s.height))
            )

        if n in ladder:
            opening = main - (main >> ladder.index(n))
            s = min(
                (s for s in offered if s.holes == opening), key=lambda p: p.frequency
            )
        else:
            s = min(offered, key=penalty)
        chosen.append(replace(s, note=n))
    new = refine(d, speed, chosen)
    for j, s in enumerate(new):
        if d.slide:
            matches = approach(d, speed, s, lambda t, s=s: replace(s, travel=t))
            if matches:
                q = min(matches, key=lambda q: abs(q.travel - s.travel))
                count = 1 + sum(
                    1
                    for r in offered
                    if abs(r.travel - s.travel) < 1e-7
                    and r.frequency < s.frequency * 0.98
                )
                new[j] = replace(q, order=count)
        elif d.holes and abs(s.error) > 3:
            # A partially open hole is modelled as a restriction on the true chimney.
            # Search the nearest discrete endpoints, not an arbitrary pitch correction.
            close = sorted(
                (r for r in offered if abs(cents(r.frequency, hz(s.note))) < 320),
                key=lambda r: abs(cents(r.frequency, hz(s.note))),
            )
            subset = []
            for r in close[:8]:
                if (r.holes, r.order) not in [(v.holes, v.order) for v in subset]:
                    subset.append(r)
            hits = []
            for r in subset:
                i = (r.holes & -r.holes).bit_length() - 1 if r.holes else len(d.holes)
                first = max(0, i - 2)
                for h in range(first, min(i + 2, len(d.holes))):
                    base = replace(r, note=s.note, shade=h, holes=r.holes | (1 << h))
                    hits.extend(
                        approach(
                            d, speed, s, lambda t, base=base: replace(base, opening=t)
                        )
                    )
                if hits:
                    break
            if hits:
                new[j] = max(hits, key=lambda q: q.height)
    return new
