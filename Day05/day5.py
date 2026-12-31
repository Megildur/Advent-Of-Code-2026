from collections import Counter
from pathlib import Path
import re

MAX_SCREEN_VALUE = 9999


def parse_microwave_buttons(raw_input: str) -> list[str]:
    return [token.strip() for token in re.findall(r"\[([^\]]+)\]", raw_input)]


def classify_button(label: str) -> str:
    if label == "oct":
        return "Octal Display Conversion"
    if label == "bksp":
        return "Rightmost-Digit Backspace"
    if "->" in label:
        return "Digit Substitution"
    if label.startswith("*"):
        return "Cook-Time Multiplier"
    if label.startswith("/"):
        return "Cook-Time Floor Divider"
    return "Digit Append"


def press_button(value: int, label: str) -> int:
    if label == "oct":
        return int(f"{value:o}")
    if label == "bksp":
        return value // 10
    if "->" in label:
        source, target = label.split("->", 1)
        return int(str(value).replace(source, target))
    if label.startswith("*"):
        return value * int(label[1:])
    if label.startswith("/"):
        return value // int(label[1:])
    return int(f"{value}{label}")


def map_lunch_cook_times(
    buttons: list[str],
    max_presses: int | None = None,
    max_display_value: int | None = None,
) -> dict:
    shortest_paths: dict[int, tuple[str, ...]] = {0: ()}
    frontier = [0]
    safety_blocks = 0
    depth = 0

    while frontier and (max_presses is None or depth < max_presses):
        next_frontier = []
        for current in frontier:
            path = shortest_paths[current]
            for button in buttons:
                nxt = press_button(current, button)
                if max_display_value is not None and nxt > max_display_value:
                    safety_blocks += 1
                    continue
                if nxt not in shortest_paths:
                    shortest_paths[nxt] = path + (button,)
                    next_frontier.append(nxt)
        frontier = next_frontier
        depth += 1

    deepest_presses = max(len(path) for path in shortest_paths.values())
    bucket_limit = max_presses if max_presses is not None else deepest_presses
    by_presses: dict[int, list[int]] = {step: [] for step in range(bucket_limit + 1)}
    for cook_time, path in shortest_paths.items():
        by_presses[len(path)].append(cook_time)
    for values in by_presses.values():
        values.sort()

    highest_cook_time = max(shortest_paths)
    deepest_cook_time = max(by_presses[deepest_presses])

    return {
        "buttons": buttons,
        "button_types": Counter(classify_button(button) for button in buttons),
        "max_presses": max_presses,
        "max_display_value": max_display_value,
        "shortest_paths": shortest_paths,
        "by_presses": by_presses,
        "deepest_presses": deepest_presses,
        "deepest_cook_time": deepest_cook_time,
        "deepest_sequence": shortest_paths[deepest_cook_time],
        "highest_cook_time": highest_cook_time,
        "highest_sequence": shortest_paths[highest_cook_time],
        "safety_blocks": safety_blocks,
        "distinct_count": len(shortest_paths),
        "total_sum": sum(shortest_paths),
    }


def format_sequence(sequence: tuple[str, ...]) -> str:
    if not sequence:
        return "(no buttons pushed)"
    return "".join(f"[{button}]" for button in sequence)


def print_microwave_manual(quick_lunch: dict, compile_marathon: dict) -> None:
    print("=== Magic Smoke Facility: Fancy Microwave Ergonomics Manual ===")
    print(f"Control Panel Layout:        {' '.join(f'[{b}]' for b in quick_lunch['buttons'])}")
    print(f"Ergonomic Buttons Installed: {len(quick_lunch['buttons'])}\n")

    print("--- Button Pad Inventory ---")
    for category, count in sorted(quick_lunch["button_types"].items()):
        print(f"  {category:<26} | Count: {count:>2}")

    print("\n=== Part 1: Quick Lunch Rush (At Most 3 Button Presses) ===")
    for presses, values in quick_lunch["by_presses"].items():
        unit = "press  " if presses == 1 else "presses"
        print(
            f"  {presses} {unit} | "
            f"New cook times: {len(values):>4} | "
            f"Subtotal sum: {sum(values):>8}"
        )
    print(
        f"\nLongest Reachable Cook Time: {quick_lunch['highest_cook_time']} "
        f"via {format_sequence(quick_lunch['highest_sequence'])}"
    )
    print(f"Distinct Cook Times Found:   {quick_lunch['distinct_count']}")
    print(f"Part 1 Total (<= 3 Presses): {quick_lunch['total_sum']}\n")

    total_four_digit_states = MAX_SCREEN_VALUE + 1
    unreachable_states = total_four_digit_states - compile_marathon["distinct_count"]
    extra_cook_times = compile_marathon["distinct_count"] - quick_lunch["distinct_count"]
    extra_sum = compile_marathon["total_sum"] - quick_lunch["total_sum"]

    print("=== Part 2: Code-Compiling Marathon (Unlimited Presses, 4-Digit Safety Limit) ===")
    print(f"Display Ceiling:             0 to {MAX_SCREEN_VALUE} (4 digits max)")
    print(
        f"Reachable Display Values:    {compile_marathon['distinct_count']} / "
        f"{total_four_digit_states} ({unreachable_states} locked out)"
    )
    print(f"Safety-Blocked Transitions:  {compile_marathon['safety_blocks']}")
    print(f"Deepest Sequence Required:   {compile_marathon['deepest_presses']} presses")
    print(
        f"Hardest-to-Reach Cook Time:  {compile_marathon['deepest_cook_time']} "
        f"via {format_sequence(compile_marathon['deepest_sequence'])}"
    )
    print(
        f"Highest Reachable Cook Time: {compile_marathon['highest_cook_time']} "
        f"via {format_sequence(compile_marathon['highest_sequence'])}"
    )
    print(f"Extra Cook Times Unlocked:  +{extra_cook_times}")
    print(f"Extra Sum While Compiling:  +{extra_sum}")
    print(f"Part 2 Total (Any Presses):  {compile_marathon['total_sum']}")


if __name__ == "__main__":
    puzzle_input = Path("day5_input.txt").read_text(encoding="utf-8")
    buttons = parse_microwave_buttons(puzzle_input)
    quick_lunch_report = map_lunch_cook_times(buttons, max_presses=3)
    compile_marathon_report = map_lunch_cook_times(
        buttons,
        max_presses=None,
        max_display_value=MAX_SCREEN_VALUE,
    )
    print_microwave_manual(quick_lunch_report, compile_marathon_report)
