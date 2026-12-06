from fractions import Fraction
import math
from pathlib import Path

CALIBRATION_ANCHORS = {
    1: (47, 30),
    2: (29, 59),
    3: (56, 35),
}

TARGET_LIGHT_ID = 2026


def parse_lighting_manual(raw_manual: str) -> dict[int, set[int]]:
    adjacency: dict[int, set[int]] = {}
    for line in raw_manual.strip().splitlines():
        cleaned = line.strip()
        if not cleaned:
            continue
        source_text, targets_text = cleaned.split("-", 1)
        source = int(source_text.strip())
        adjacency.setdefault(source, set())
        for token in targets_text.split(","):
            token = token.strip()
            if not token:
                continue
            target = int(token)
            adjacency[source].add(target)
            adjacency.setdefault(target, set()).add(source)
    return adjacency


def unfold_lighting_grid(adjacency: dict[int, set[int]]) -> list[list[int]]:
    if len(adjacency) == 1:
        return [[next(iter(adjacency))]]

    corners = sorted(
        light for light, neighbors in adjacency.items() if len(neighbors) == 2
    )
    start = corners[0]
    first_step = min(adjacency[start])

    top_row = [start, first_step]
    visited = {start, first_step}
    current = first_step

    while len(adjacency[current]) != 2:
        current = next(
            neighbor
            for neighbor in adjacency[current]
            if neighbor not in visited and len(adjacency[neighbor]) <= 3
        )
        top_row.append(current)
        visited.add(current)

    side = len(top_row)
    grid = [top_row]

    for r in range(1, side):
        prev_row = grid[r - 1]
        row_start = next(
            neighbor for neighbor in adjacency[prev_row[0]] if neighbor not in visited
        )
        row = [row_start]
        visited.add(row_start)
        for c in range(1, side):
            cell = next(
                iter((adjacency[prev_row[c]] & adjacency[row[c - 1]]) - visited)
            )
            row.append(cell)
            visited.add(cell)
        grid.append(row)

    return grid


def verify_unfolded_grid(
    grid: list[list[int]], adjacency: dict[int, set[int]]
) -> bool:
    side = len(grid)
    if side * side != len(adjacency):
        return False
    for r in range(side):
        for c in range(side):
            expected = set()
            if r > 0:
                expected.add(grid[r - 1][c])
            if r + 1 < side:
                expected.add(grid[r + 1][c])
            if c > 0:
                expected.add(grid[r][c - 1])
            if c + 1 < side:
                expected.add(grid[r][c + 1])
            if adjacency[grid[r][c]] != expected:
                return False
    return True


def calibrate_airfield_orientation(
    grid: list[list[int]],
    anchors: dict[int, tuple[int, int]],
) -> dict:
    raw_positions = {
        light: (r, c)
        for r, row in enumerate(grid)
        for c, light in enumerate(row)
    }

    id1, id2, id3 = list(anchors)[:3]
    r1, c1 = raw_positions[id1]
    r2, c2 = raw_positions[id2]
    r3, c3 = raw_positions[id3]
    x1, y1 = anchors[id1]
    x2, y2 = anchors[id2]
    x3, y3 = anchors[id3]

    dr2, dc2 = r2 - r1, c2 - c1
    dr3, dc3 = r3 - r1, c3 - c1
    det = dr2 * dc3 - dc2 * dr3
    assert det != 0

    dx2, dx3 = x2 - x1, x3 - x1
    dy2, dy3 = y2 - y1, y3 - y1

    a = Fraction(dx2 * dc3 - dx3 * dc2, det)
    b = Fraction(dr2 * dx3 - dr3 * dx2, det)
    d = Fraction(dy2 * dc3 - dy3 * dc2, det)
    e = Fraction(dr2 * dy3 - dr3 * dy2, det)
    tx = x1 - a * r1 - b * c1
    ty = y1 - d * r1 - e * c1

    wire_length_sq = a * a + d * d
    assert wire_length_sq == b * b + e * e
    assert a * b + d * e == 0

    def map_point(r: int, c: int) -> tuple[int, int]:
        x = a * r + b * c + tx
        y = d * r + e * c + ty
        assert x.denominator == 1 and y.denominator == 1
        return x.numerator, y.numerator

    for light_id, expected_coords in anchors.items():
        assert map_point(*raw_positions[light_id]) == expected_coords

    calibrated_positions = {
        light: map_point(r, c)
        for light, (r, c) in raw_positions.items()
    }

    xs = [coord[0] for coord in calibrated_positions.values()]
    ys = [coord[1] for coord in calibrated_positions.values()]

    return {
        "raw_positions": raw_positions,
        "calibrated_positions": calibrated_positions,
        "row_step": (a, d),
        "col_step": (b, e),
        "wire_spacing": math.sqrt(float(wire_length_sq)),
        "flipped": (a * e - b * d) < 0,
        "x_bounds": (min(xs), max(xs)),
        "y_bounds": (min(ys), max(ys)),
    }


def inspect_airfield_grid(
    raw_manual: str,
    anchors: dict[int, tuple[int, int]],
    target_light: int,
) -> dict:
    adjacency = parse_lighting_manual(raw_manual)
    grid = unfold_lighting_grid(adjacency)
    assert verify_unfolded_grid(grid, adjacency)

    side = len(grid)
    mid = side // 2
    center_light = grid[mid][mid]

    corners = sorted(
        light for light, neighbors in adjacency.items() if len(neighbors) == 2
    )
    perimeter_count = sum(
        1 for neighbors in adjacency.values() if len(neighbors) == 3
    )
    interior_count = sum(
        1 for neighbors in adjacency.values() if len(neighbors) == 4
    )

    calibration = calibrate_airfield_orientation(grid, anchors)

    return {
        "grid": grid,
        "side": side,
        "total_lights": len(adjacency),
        "total_wires": sum(len(neighbors) for neighbors in adjacency.values()) // 2,
        "corners": corners,
        "perimeter_count": perimeter_count,
        "interior_count": interior_count,
        "center_coords": (mid, mid),
        "center_light": center_light,
        "center_neighbors": sorted(adjacency[center_light]),
        "anchors": anchors,
        "target_light": target_light,
        "target_neighbors": sorted(adjacency[target_light]),
        "calibration": calibration,
    }


def format_coords(coords: tuple[int, int]) -> str:
    return f"{coords[0]},{coords[1]}"


def format_step(step: tuple[Fraction, Fraction]) -> str:
    return f"({step[0]}, {step[1]})"


def print_airfield_schematic(report: dict) -> None:
    side = report["side"]
    row, col = report["center_coords"]
    calibration = report["calibration"]
    raw_positions = calibration["raw_positions"]
    calibrated_positions = calibration["calibrated_positions"]
    target_light = report["target_light"]
    target_raw = raw_positions[target_light]
    target_coords = calibrated_positions[target_light]
    center_calibrated = calibrated_positions[report["center_light"]]

    print("=== Obscured Airfield: Tangled Lighting Grid Untangler ===")
    print(f"Airfield Grid Dimensions:     {side} x {side} square array")
    print(f"Total Airfield Lights:        {report['total_lights']}")
    print(f"Total Wire Connections:       {report['total_wires']}\n")

    print("--- Wiring Topology Breakdown ---")
    print(
        f"  Corner Beacons (2 wires):   {len(report['corners']):>4} "
        f"({', '.join(str(c) for c in report['corners'])})"
    )
    print(f"  Perimeter Lights (3 wires): {report['perimeter_count']:>4}")
    print(f"  Interior Lights (4 wires):  {report['interior_count']:>4}\n")

    print("=== Part 1: Raw Unfolded Array (Center Beacon Fix) ===")
    print(f"  Grid Center Position:       row {row}, col {col}")
    print(
        f"  Orthogonal Neighbors:       "
        f"{', '.join(str(n) for n in report['center_neighbors'])}"
    )
    print(f"  Part 1 Middle Light ID:     {report['center_light']}\n")

    print("=== Part 2: Calibrated Airfield Orientation (Anchor Beacon Alignment) ===")
    print("  Calibration Beacons:")
    for anchor_id, expected_coords in report["anchors"].items():
        ar, ac = raw_positions[anchor_id]
        print(
            f"    Beacon {anchor_id:<4} | "
            f"Raw Grid (row {ar:>2}, col {ac:>2}) -> "
            f"Airfield {format_coords(expected_coords)}"
        )

    orientation_note = "Flipped (mirrored)" if calibration["flipped"] else "Unflipped (direct rotation)"
    x_min, x_max = calibration["x_bounds"]
    y_min, y_max = calibration["y_bounds"]

    print(f"\n  Grid Handedness:            {orientation_note}")
    print(
        f"  Axis Step Vectors:          "
        f"row {format_step(calibration['row_step'])}, "
        f"col {format_step(calibration['col_step'])}"
    )
    print(f"  Unit Wire Spacing:          {calibration['wire_spacing']:.4g}")
    print(f"  Calibrated Airfield Span:   X [{x_min}..{x_max}], Y [{y_min}..{y_max}]")
    print(
        f"  Calibrated Center Beacon:   "
        f"Light {report['center_light']} at {format_coords(center_calibrated)}"
    )
    print(
        f"  Target Beacon Raw Position: "
        f"row {target_raw[0]}, col {target_raw[1]} "
        f"(neighbors: {', '.join(str(n) for n in report['target_neighbors'])})"
    )
    print(
        f"\n  Part 2 Light {target_light} Coordinates: {format_coords(target_coords)}"
    )


if __name__ == "__main__":
    puzzle_input = Path("day6_input.txt").read_text(encoding="utf-8")
    airfield_report = inspect_airfield_grid(
        puzzle_input,
        CALIBRATION_ANCHORS,
        TARGET_LIGHT_ID,
    )
    print_airfield_schematic(airfield_report)
