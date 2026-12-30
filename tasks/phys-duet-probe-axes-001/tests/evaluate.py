"""Offline binary verifier for Duet. Only the simulator key is trusted."""
import json
import sys
from decimal import Decimal, localcontext
from pathlib import Path

# cos(pi/30)^2. Compare squared dot products to avoid acos and degree rounding.
COS2 = Decimal("0.9890738003669028189642833739347997662298689044313385539425888318202984")


def reject_constant(_):
    raise ValueError("non-standard number")


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def load(path):
    return json.loads(
        path.read_text(encoding="utf-8"),
        parse_constant=reject_constant,
        object_pairs_hook=unique,
        parse_float=Decimal,
    )


def inner(a, b):
    return sum(x * y for x, y in zip(a, b))


def compare(answer, truth):
    if type(answer) is not dict or answer.keys() != truth.keys():
        return 0, "clip keys"
    signs = {}
    for name, ref in truth.items():
        item = answer[name]
        if type(item) is not dict or item.keys() != ref.keys():
            return 0, "fields"
        if item["channel"] != ref["channel"]:
            return 0, "pairing"
        start = item["start"]
        if type(start) is not int or not 0 <= start <= 8 or abs(start - ref["start"]) > 1:
            return 0, "timing"
        axis = item["axis"]
        if type(axis) is not list or len(axis) != 3:
            return 0, "axis shape"
        if any(type(x) not in (int, Decimal) or abs(x) > Decimal("1.001") for x in axis):
            return 0, "axis component"
        n2 = inner(axis, axis)
        if not Decimal("0.998001") <= n2 <= Decimal("1.002001"):
            return 0, "axis norm"
        target = ref["axis"]
        product = inner(axis, target)
        if product * product < COS2 * n2 * inner(target, target):
            return 0, "axis angle"
        sign = product > 0
        if signs.setdefault(ref["channel"], sign) != sign:
            return 0, "inconsistent pair signs"
    return 1, "accepted"


def grade(path, truth):
    try:
        if path.is_symlink() or not path.is_file():
            return 0, "missing answer"
        with localcontext() as ctx:
            ctx.prec = 76
            return compare(load(path), truth)
    except (ArithmeticError, OSError, ValueError, RecursionError, TypeError):
        return 0, "invalid answer"


if __name__ == "__main__":
    answer, logs = map(Path, sys.argv[1:])
    reward, reason = grade(answer, load(Path(__file__).with_name("gt.json")))
    logs.mkdir(parents=True, exist_ok=True)
    result = {"reward": reward, "reason": reason}
    (logs / "report.json").write_text(json.dumps(result) + "\n", encoding="utf-8")
    (logs / "reward.txt").write_text(f"{reward}\n", encoding="ascii")
    print(json.dumps(result))
