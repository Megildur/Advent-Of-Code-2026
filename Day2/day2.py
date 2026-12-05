from collections import Counter
from pathlib import Path

WAYPOINT_COLORS = {
    "r": ("Red", 0),
    "o": ("Orange", 1),
    "y": ("Yellow", 2),
    "g": ("Green", 3),
    "b": ("Blue", 4),
    "v": ("Violet", 5),
}

CYCLE_LENGTH = len(WAYPOINT_COLORS)


def step_distance(current_position: int, target_position: int) -> int:
    return (target_position - current_position) % CYCLE_LENGTH or CYCLE_LENGTH


def run_farm_robot(program: str, start_color: str = "r") -> dict:
    cleaned_program = "".join(program.split())
    current_position = WAYPOINT_COLORS[start_color][1]
    total_distance = 0
    color_stats = {
        code: {"name": name, "visits": 0, "distance": 0}
        for code, (name, _) in WAYPOINT_COLORS.items()
    }

    for target_color in cleaned_program:
        target_position = WAYPOINT_COLORS[target_color][1]
        distance = step_distance(current_position, target_position)
        total_distance += distance
        color_stats[target_color]["visits"] += 1
        color_stats[target_color]["distance"] += distance
        current_position = target_position

    final_code = cleaned_program[-1] if cleaned_program else start_color

    return {
        "starting_waypoint": WAYPOINT_COLORS[start_color][0],
        "final_waypoint": WAYPOINT_COLORS[final_code][0],
        "waypoints_visited": len(cleaned_program),
        "color_stats": color_stats,
        "total_distance": total_distance,
    }


def rearrange_program(program: str, start_color: str = "r") -> str:
    remaining = Counter("".join(program.split()))
    current_position = WAYPOINT_COLORS[start_color][1]
    rearranged = []

    while remaining:
        furthest_color = max(
            remaining,
            key=lambda code: step_distance(current_position, WAYPOINT_COLORS[code][1]),
        )
        rearranged.append(furthest_color)
        current_position = WAYPOINT_COLORS[furthest_color][1]
        remaining[furthest_color] -= 1
        if remaining[furthest_color] == 0:
            del remaining[furthest_color]

    return "".join(rearranged)


def print_expedition_log(title: str, expedition: dict) -> None:
    print(f"=== {title} ===")
    print(f"Starting waypoint: {expedition['starting_waypoint']}")
    print(f"Final waypoint:    {expedition['final_waypoint']}")
    print(f"Waypoints visited: {expedition['waypoints_visited']}\n")

    for code, stats in expedition["color_stats"].items():
        print(
            f"  {stats['name']:<7} ({code}) | "
            f"Visits: {stats['visits']:>4} | "
            f"Distance to {stats['name'].lower():<6}: {stats['distance']:>5}"
        )

    print(f"\nTotal distance traveled: {expedition['total_distance']}\n")


if __name__ == "__main__":
    puzzle_input = Path("day2_input.txt").read_text(encoding="utf-8")

    original_run = run_farm_robot(puzzle_input)
    rearranged_run = run_farm_robot(rearrange_program(puzzle_input))

    print_expedition_log(
        "Part 1: Original Farmland Program (As Found)",
        original_run,
    )
    print_expedition_log(
        "Part 2: Broken-Keyboard Rearranged Program (Elves' Long-Distance Trick)",
        rearranged_run,
    )

    distance_gained = rearranged_run["total_distance"] - original_run["total_distance"]
    print(f"Extra distance squeezed from the broken keyboard: +{distance_gained}")
