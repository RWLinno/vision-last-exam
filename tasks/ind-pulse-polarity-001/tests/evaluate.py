"""Grade the whole submission. Malformed answers receive zero reward."""

import json
import sys
from pathlib import Path


def invalid(*args):
    raise ValueError("invalid JSON value")


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        invalid()
    return dict(pairs)


def read(path):
    with path.open("rb") as stream:
        raw = stream.read(1048577)
    if len(raw) > 1048576:
        invalid()
    return json.loads(
        raw.decode("utf8"),
        object_pairs_hook=unique,
        parse_constant=invalid,
        parse_float=invalid,
    )


def grade(answer, key):
    if type(answer) is not dict or answer.keys() != key.keys():
        invalid()
    for row in answer.values():
        if (
            type(row) is not list
            or len(row) != 53
            or any(type(x) is not int or x not in (-1, 0, 1) for x in row)
        ):
            invalid()
    errors = sum(x != y for k in key for x, y in zip(answer[k], key[k]))
    return {"reward": int(errors == 0), "incorrect_rows": errors}


def main():
    key = read(Path(__file__).with_name("gt.json"))
    out = Path(sys.argv[2])
    try:
        result = grade(read(Path(sys.argv[1])), key)
    except (ValueError, OSError, ArithmeticError, RecursionError):
        result = {"reward": 0, "error": "Missing or malformed answer"}
    (out / "report.json").write_text(json.dumps(result) + "\n")
    (out / "reward.txt").write_text(str(result["reward"]) + "\n")


if __name__ == "__main__":
    main()
