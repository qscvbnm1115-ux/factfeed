"""Proofs for all sizes and all values, not samples: z3 is asked for a counterexample and must answer that none exists.   pip install z3-solver; python tests/prove.py

Each proof is about a model of the rule, written next to the code it stands for. test_rules.py checks that the code itself follows the same rule.
"""
from z3 import *


def prove(name, claim, *given):
    s = Solver(); s.set(timeout=20000); s.add(*given, Not(claim))
    r = s.check()
    print(("proved   " if r == unsat else f"FAILED {r} {s.model() if r == sat else ''} ") + name)
    assert r == unsat, name


def refute(name, claim, *given):
    """The old rule was wrong: show the smallest reason why."""
    s = Solver(); s.add(*given, Not(claim))
    assert s.check() == sat, name
    print("refuted  " + name + "   e.g. " + ", ".join(f"{d} = {s.model()[d]}" for d in sorted(s.model(), key=str) if d.arity() == 0))


T = DeclareSort("Card")
x = Const("x", T)
old, new, wait, raw, done, saved = (Const(n, SetSort(T)) for n in "old new waiting raw done saved".split())
IN = IsMember

# fetch.delta + index.html patch(): gone = old - new, items = new - old
patched = SetUnion(SetDifference(new, old), SetDifference(SetDifference(old, SetDifference(old, new)), SetDifference(new, old)))
prove("the small update always equals the full download", patched == new)

# evolve.chinese + queue: done is the translated part of waiting + raw; the rest waits unless it is already saved
cards = SetUnion(wait, raw)
rest = SetDifference(SetDifference(cards, done), SetUnion(saved, done))
prove("every card is waiting or in the library, never lost", Implies(IN(x, cards), Or(IN(x, rest), IN(x, SetUnion(saved, done)))), IsSubset(done, cards))
prove("no card is both waiting and in the library", Not(And(IN(x, rest), IN(x, SetUnion(saved, done)))), IsSubset(done, cards))
# a stop between saving and crossing off leaves `waiting` unchanged while the library has grown; the next start filters
prove("a crash between the two writes doubles nothing", Not(And(IN(x, SetDifference(wait, SetUnion(saved, done))), IN(x, SetUnion(saved, done)))))

n, k, lost = Ints("waiting_cards kept lost")
refute("old rule: keeping the last 3000 loses nothing", lost == 0, n >= 0, kept := k == If(n > 3000, 3000, n), lost == n - k)

# evolve.save_library: one file more with f cards, count and index follow (induction over files)
count, files, index, f = Ints("count files index f")
prove("count, files and index agree after every added file", And(count + f == files + f, index + f == files + f), count == files, index == files, 0 < f, f <= 160)
prove("the library never shrinks", count + f > count, f > 0)

# social.youtube: the channel at place p of the queue; at least one is asked per run, those asked go behind all others
p, asked, size = Ints("place asked size")
prove("every channel moves up at every run until it is asked", Or(p < asked, And(p - asked < p, p - asked >= 0)), 0 <= p, p < size, 1 <= asked, asked <= 18)
runs = Int("runs")
prove("so with 18 asked per run it is asked within size/18 + 1 runs", p - 18 * runs < 18, 0 <= p, p < size, 18 * runs <= p, 18 * (runs + 1) > p)

# fetch.translate_lines: a batch whose answer lost lines is halved
b = Int("batch")
prove("halving always ends: both halves are smaller and none is empty", And(0 < b / 2, b / 2 < b, 0 < b - b / 2, b - b / 2 < b), b > 1)
prove("the halves together are the batch", b / 2 + (b - b / 2) == b)

# fetch.main: importance above 7 is squeezed, 7 + 3(1 - e^-u), u = (v-7)/3. Of e^-u only this is used: between 0 and 1, and falling
v, w = Reals("v w")
E = Function("e_minus", RealSort(), RealSort())
q = lambda t: If(t <= 7, t, 7 + 3 * (1 - E((t - 7) / 3)))
exp = [And(E((t - 7) / 3) > 0, Implies(t > 7, E((t - 7) / 3) < 1)) for t in (v, w)] + [Implies(And(v > 7, w > 7, v < w), E((v - 7) / 3) > E((w - 7) / 3))]
prove("importance stays below 10", q(v) < 10, *exp)
prove("a weightier story never ranks below a lighter one", Implies(v < w, q(v) < q(w)), *exp)

# fetch.fetch_horizon: a date without a year, d = day of year, now = day within its year
d, today = Ints("day today")
year = lambda fixed: If(And(fixed, d > today + 1), -366, 0)
prove("a date without a year is never in the future", d + year(True) <= today + 1, 1 <= d, d <= 366, 1 <= today, today <= 366)
refute("old rule: the same without the correction", d + year(False) <= today + 1, 1 <= d, d <= 366, 1 <= today, today <= 366)

# evolve.judge: z = days without a video; old rule counted a day when the whole platform was down
z, down = Int("silent_days"), Bool("platform_down")
refute("old rule: an outage evicts no channel", Implies(down, z < 45), z >= 0)
z2 = Int("after")
prove("an outage changes no channel's count", Implies(down, z2 == z), z2 == If(down, z, z + 1))
