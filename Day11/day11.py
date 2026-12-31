from collections import Counter
from pathlib import Path
import re

PI_ITEM_NUMBER = 2026

ADD_PATTERN = re.compile(
    r"^acc\s*=\s*acc\s*\+\s*([+-]?\d+)(?:\s+if\s+acc\s*([<>])\s*([+-]?\d+))?$",
    re.IGNORECASE,
)
SUB_PATTERN = re.compile(
    r"^acc\s*=\s*([+-]?\d+)\s*-\s*acc(?:\s+if\s+acc\s*([<>])\s*([+-]?\d+))?$",
    re.IGNORECASE,
)

INSTRUCTION_LABELS = {
    ("add", False): "Unconditional Offset (acc = acc + X)",
    ("add", True): "Conditional Offset (acc = acc + X if ...)",
    ("sub", False): "Unconditional Reflection (acc = X - acc)",
    ("sub", True): "Conditional Reflection (acc = X - acc if ...)",
}


def parse_logistics_software(raw_program: str) -> list[dict]:
    instructions = []
    for line in raw_program.strip().splitlines():
        cleaned = line.strip()
        if not cleaned:
            continue

        match = ADD_PATTERN.match(cleaned)
        if match:
            value_str, op, threshold_str = match.groups()
            instructions.append(
                {
                    "kind": "add",
                    "value": int(value_str),
                    "cond_op": op,
                    "threshold": int(threshold_str) if threshold_str is not None else None,
                }
            )
            continue

        match = SUB_PATTERN.match(cleaned)
        if match:
            value_str, op, threshold_str = match.groups()
            instructions.append(
                {
                    "kind": "sub",
                    "value": int(value_str),
                    "cond_op": op,
                    "threshold": int(threshold_str) if threshold_str is not None else None,
                }
            )
            continue

        raise ValueError(f"Unrecognized instruction: {cleaned}")

    return instructions


def condition_matches(acc: int, cond_op: str | None, threshold: int | None) -> bool:
    if cond_op is None or threshold is None:
        return True
    if cond_op == "<":
        return acc < threshold
    return acc > threshold


def evaluate_location_id(instructions: list[dict], location_id: int) -> int:
    acc = location_id
    for inst in instructions:
        if condition_matches(acc, inst["cond_op"], inst["threshold"]):
            if inst["kind"] == "add":
                acc = acc + inst["value"]
            else:
                acc = inst["value"] - acc
    return acc


def run_logistics_software(instructions: list[dict], item_number: int) -> dict:
    acc = item_number
    min_acc = acc
    max_acc = acc
    instruction_counts = Counter()
    executed_counts = Counter()
    skipped_counts = Counter()

    for inst in instructions:
        key = (inst["kind"], inst["cond_op"] is not None)
        instruction_counts[key] += 1

        if condition_matches(acc, inst["cond_op"], inst["threshold"]):
            if inst["kind"] == "add":
                acc = acc + inst["value"]
            else:
                acc = inst["value"] - acc
            executed_counts[key] += 1
            if acc < min_acc:
                min_acc = acc
            if acc > max_acc:
                max_acc = acc
        else:
            skipped_counts[key] += 1

    return {
        "item_number": item_number,
        "location_id": acc,
        "total_instructions": len(instructions),
        "executed_total": sum(executed_counts.values()),
        "skipped_total": sum(skipped_counts.values()),
        "instruction_counts": instruction_counts,
        "executed_counts": executed_counts,
        "skipped_counts": skipped_counts,
        "min_acc": min_acc,
        "max_acc": max_acc,
    }


def invert_logistics_software(instructions: list[dict], target_item: int) -> dict:
    n = len(instructions)
    totals = [0] * (n + 1)
    branch_consts = [0] * n
    totals[n] = 1

    def prefix_count(start_index: int, query_x: int) -> int:
        result = 0
        sign = 1
        x = query_x

        for j in range(start_index, n):
            inst = instructions[j]
            kind = inst["kind"]
            val = inst["value"]
            op = inst["cond_op"]
            thr = inst["threshold"]

            if kind == "add":
                if op is None:
                    x = x + val
                elif op == "<":
                    if x < thr:
                        x = x + val
                    else:
                        result += sign * branch_consts[j]
                else:
                    if x > thr:
                        result += sign * branch_consts[j]
                        x = x + val
            else:
                if op is None:
                    result += sign * totals[j + 1]
                    sign = -sign
                    x = val - x - 1
                elif op == "<":
                    if x < thr:
                        result += sign * totals[j + 1]
                        sign = -sign
                        x = val - x - 1
                    else:
                        result += sign * branch_consts[j]
                else:
                    if x > thr:
                        result += sign * branch_consts[j]
                        sign = -sign
                        x = val - x - 1

        if target_item <= x:
            result += sign
        return result

    expanding_branches = 0
    shrinking_branches = 0
    neutral_branches = 0

    for j in range(n - 1, -1, -1):
        inst = instructions[j]
        kind = inst["kind"]
        val = inst["value"]
        op = inst["cond_op"]
        thr = inst["threshold"]
        next_total = totals[j + 1]

        if op is None:
            totals[j] = next_total
            continue

        if kind == "add":
            if op == "<":
                p_taken = prefix_count(j + 1, thr - 1 + val)
                p_skip = prefix_count(j + 1, thr - 1)
                totals[j] = p_taken + next_total - p_skip
                branch_consts[j] = p_taken - p_skip
            else:
                p_skip = prefix_count(j + 1, thr)
                p_taken_lo = prefix_count(j + 1, thr + val)
                totals[j] = p_skip + next_total - p_taken_lo
                branch_consts[j] = p_skip - p_taken_lo
        else:
            if op == "<":
                p_taken_lo = prefix_count(j + 1, val - thr)
                p_skip = prefix_count(j + 1, thr - 1)
                totals[j] = 2 * next_total - p_taken_lo - p_skip
                branch_consts[j] = next_total - p_taken_lo - p_skip
            else:
                p_skip = prefix_count(j + 1, thr)
                p_taken = prefix_count(j + 1, val - thr - 1)
                totals[j] = p_skip + p_taken
                branch_consts[j] = totals[j]

        if totals[j] > next_total:
            expanding_branches += 1
        elif totals[j] < next_total:
            shrinking_branches += 1
        else:
            neutral_branches += 1

    total_locations = totals[0]

    def kth_location(k: int) -> int:
        if prefix_count(0, 0) >= k:
            hi = 0
            lo = -1
            while prefix_count(0, lo) >= k:
                hi = lo
                lo *= 2
        else:
            lo = 0
            hi = 1
            while prefix_count(0, hi) < k:
                lo = hi
                hi *= 2

        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if prefix_count(0, mid) >= k:
                hi = mid
            else:
                lo = mid
        return hi

    min_location: int | None = None
    max_location: int | None = None
    median_location: int | None = None
    negative_locations = 0
    zero_included = False
    positive_locations = 0

    if total_locations > 0:
        min_location = kth_location(1)
        max_location = kth_location(total_locations)
        median_location = kth_location((total_locations + 1) // 2)

        sample_ranks = {
            1,
            total_locations,
            (total_locations + 1) // 2,
            max(1, total_locations // 4),
            max(1, (3 * total_locations) // 4),
        }
        for rank in sample_ranks:
            loc = kth_location(rank)
            assert evaluate_location_id(instructions, loc) == target_item
        assert evaluate_location_id(instructions, min_location - 1) != target_item
        assert evaluate_location_id(instructions, max_location + 1) != target_item

        negative_locations = prefix_count(0, -1)
        at_or_below_zero = prefix_count(0, 0)
        zero_included = at_or_below_zero > negative_locations
        positive_locations = total_locations - at_or_below_zero

    return {
        "target_item": target_item,
        "total_locations": total_locations,
        "peak_intermediate": max(totals),
        "expanding_branches": expanding_branches,
        "shrinking_branches": shrinking_branches,
        "neutral_branches": neutral_branches,
        "min_location": min_location,
        "max_location": max_location,
        "median_location": median_location,
        "negative_locations": negative_locations,
        "zero_included": zero_included,
        "positive_locations": positive_locations,
    }


def print_warehouse_manifest(forward: dict, reverse: dict) -> None:
    print("=== Sprawling Warehouse: Backup Logistics Emulator (Post-Coffee Spill) ===")
    print("Requested Artifact:             Official North Pole Hard Copy of Pi")
    print(f"Target Item Number:             {forward['item_number']}")
    print(f"Backup Program Instructions:    {forward['total_instructions']}\n")

    print("=== Part 1: Forward Run (Where the Operation Manual Was Shelved) ===")
    print(f"  Input Seed (acc init):        {forward['item_number']}")
    print(
        f"  Execution Summary:            "
        f"{forward['executed_total']} executed / {forward['skipped_total']} skipped"
    )
    print(f"  Lowest Register Value:        {forward['min_acc']:,}")
    print(f"  Highest Register Value:       {forward['max_acc']:,}")

    print("\n--- Part 1 Assembly Operation Audit ---")
    for key, label in INSTRUCTION_LABELS.items():
        total = forward["instruction_counts"][key]
        executed = forward["executed_counts"][key]
        skipped = forward["skipped_counts"][key]
        print(
            f"  {label:<45} | "
            f"Total: {total:>3} | Run: {executed:>3} | Skip: {skipped:>3}"
        )
    print(f"\n  Part 1 Output (Manual Location ID): {forward['location_id']}\n")

    print("=== Part 2: Reverse Lookup (Every Location Storing Pieces of Pi) ===")
    print(f"  Target Output Item Number:    {reverse['target_item']}")
    print(
        f"  Conditional Branch Effects:   "
        f"{reverse['expanding_branches']} expanding / "
        f"{reverse['shrinking_branches']} shrinking / "
        f"{reverse['neutral_branches']} neutral"
    )
    print(f"  Peak Intermediate Preimage:   {reverse['peak_intermediate']:,} candidates")

    if reverse["min_location"] is not None and reverse["max_location"] is not None:
        span = reverse["max_location"] - reverse["min_location"] + 1
        density = 100.0 * reverse["total_locations"] / span
        print(f"  Lowest Valid Location ID:     {reverse['min_location']:,}")
        print(f"  Median Valid Location ID:     {reverse['median_location']:,}")
        print(f"  Highest Valid Location ID:    {reverse['max_location']:,}")
        print(f"  Warehouse Aisle Span:         {span:,} IDs ({density:.4f}% populated)")
        print(
            f"  Sign Distribution:            "
            f"{reverse['negative_locations']:,} negative | "
            f"{1 if reverse['zero_included'] else 0} zero | "
            f"{reverse['positive_locations']:,} positive"
        )

    print(
        f"\n  Part 2 Total Location IDs Producing {reverse['target_item']}: "
        f"{reverse['total_locations']}"
    )


if __name__ == "__main__":
    puzzle_input = Path("day11_input.txt").read_text(encoding="utf-8")
    program = parse_logistics_software(puzzle_input)
    forward_report = run_logistics_software(program, PI_ITEM_NUMBER)
    reverse_report = invert_logistics_software(program, PI_ITEM_NUMBER)
    print_warehouse_manifest(forward_report, reverse_report)
