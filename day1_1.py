from collections import Counter
import math
from pathlib import Path


def solve(raw_input: str) -> dict[str, tuple[list[tuple[int, int]], int]]:
    ids = [int(token) for token in raw_input.split()]
    ranked = Counter(ids).most_common()

    most_common = ranked[:3]
    least_common = ranked[-3:][::-1]

    return {
        "contraptions, gizmos, and apparatuses": (
            most_common,
            math.prod(item_id for item_id, _count in most_common),
        ),
        "thingamabobs, thingamajigs, and screws": (
            least_common,
            math.prod(item_id for item_id, _count in least_common),
        ),
    }


if __name__ == "__main__":
    puzzle_input = Path("day1_1input.txt").read_text(encoding="utf-8")
    results = solve(puzzle_input)

    for label, (items, product) in results.items():
        print(f"--- {label} ---")
        for item_id, count in items:
            print(f"  ID {item_id} (count: {count})")
        print(f"  Product: {product}\n")
