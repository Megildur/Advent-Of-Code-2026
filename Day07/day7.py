from collections import Counter
from fractions import Fraction
from pathlib import Path
import re

SHOVEL_LOCATION = "SHOVEL"
BARREL_LOCATION = "X"

FIXED_PATTERN = re.compile(r"^([A-Z]+)\s+is\s+at\s+([+-]?\d+),([+-]?\d+)$")
OFFSET_PATTERN = re.compile(
    r"^([A-Z]+)\s+is\s+([+-]?\d+),([+-]?\d+)\s+from\s+([A-Z]+)$"
)
BETWEEN_PATTERN = re.compile(
    r"^([A-Z]+)\s+is\s+between\s+([A-Z]+)\s+and\s+([A-Z]+)$"
)

INSTRUCTION_LABELS = {
    "at": "Fixed Landmark Coordinates",
    "offset": "Relative Step Offsets",
    "between": "Midpoint Bearings",
}


def parse_hat_instructions(raw_notes: str) -> list[dict]:
    instructions = []
    for line in raw_notes.strip().splitlines():
        cleaned = line.strip()
        if not cleaned:
            continue

        match = FIXED_PATTERN.match(cleaned)
        if match:
            name, x_str, y_str = match.groups()
            instructions.append(
                {
                    "kind": "at",
                    "name": name,
                    "x": Fraction(int(x_str)),
                    "y": Fraction(int(y_str)),
                    "deps": (),
                    "raw": cleaned,
                }
            )
            continue

        match = OFFSET_PATTERN.match(cleaned)
        if match:
            name, dx_str, dy_str, base = match.groups()
            instructions.append(
                {
                    "kind": "offset",
                    "name": name,
                    "dx": Fraction(int(dx_str)),
                    "dy": Fraction(int(dy_str)),
                    "base": base,
                    "deps": (base,),
                    "raw": cleaned,
                }
            )
            continue

        match = BETWEEN_PATTERN.match(cleaned)
        if match:
            name, left, right = match.groups()
            instructions.append(
                {
                    "kind": "between",
                    "name": name,
                    "left": left,
                    "right": right,
                    "deps": (left, right),
                    "raw": cleaned,
                }
            )
            continue

        raise ValueError(f"Unrecognized instruction: {cleaned}")

    return instructions


def collect_target_closure(instructions: list[dict], target: str) -> list[dict]:
    by_target: dict[str, list[dict]] = {}
    for inst in instructions:
        by_target.setdefault(inst["name"], []).append(inst)

    needed = {target}
    stack = [target]
    while stack:
        current = stack.pop()
        for inst in by_target.get(current, ()):
            for dep in inst["deps"]:
                if dep not in needed:
                    needed.add(dep)
                    stack.append(dep)

    return [inst for inst in instructions if inst["name"] in needed]


def collect_connected_component(instructions: list[dict], target: str) -> list[dict]:
    neighbors: dict[str, set[str]] = {}
    for inst in instructions:
        nodes = (inst["name"], *inst["deps"])
        for node in nodes:
            neighbors.setdefault(node, set()).update(nodes)

    visited = {target}
    stack = [target]
    while stack:
        current = stack.pop()
        for nxt in neighbors.get(current, ()):
            if nxt not in visited:
                visited.add(nxt)
                stack.append(nxt)

    return [inst for inst in instructions if inst["name"] in visited]


def propagate_coordinates(
    instructions: list[dict],
) -> tuple[dict[str, tuple[Fraction, Fraction]], dict[str, int]]:
    coords: dict[str, tuple[Fraction, Fraction]] = {}
    depths: dict[str, int] = {}

    progress = True
    while progress:
        progress = False
        for inst in instructions:
            kind = inst["kind"]
            name = inst["name"]

            if kind == "at":
                if name not in coords:
                    coords[name] = (inst["x"], inst["y"])
                    depths[name] = 0
                    progress = True

            elif kind == "offset":
                base = inst["base"]
                dx, dy = inst["dx"], inst["dy"]
                if base in coords and name not in coords:
                    bx, by = coords[base]
                    coords[name] = (bx + dx, by + dy)
                    depths[name] = depths[base] + 1
                    progress = True
                elif name in coords and base not in coords:
                    nx, ny = coords[name]
                    coords[base] = (nx - dx, ny - dy)
                    depths[base] = depths[name] + 1
                    progress = True

            elif kind == "between":
                left, right = inst["left"], inst["right"]
                if left in coords and right in coords and name not in coords:
                    lx, ly = coords[left]
                    rx, ry = coords[right]
                    coords[name] = ((lx + rx) / 2, (ly + ry) / 2)
                    depths[name] = max(depths[left], depths[right]) + 1
                    progress = True
                elif name in coords and left in coords and right not in coords:
                    nx, ny = coords[name]
                    lx, ly = coords[left]
                    coords[right] = (2 * nx - lx, 2 * ny - ly)
                    depths[right] = max(depths[name], depths[left]) + 1
                    progress = True
                elif name in coords and right in coords and left not in coords:
                    nx, ny = coords[name]
                    rx, ry = coords[right]
                    coords[left] = (2 * nx - rx, 2 * ny - ry)
                    depths[left] = max(depths[name], depths[right]) + 1
                    progress = True

    return coords, depths


def verify_trail_constraints(
    instructions: list[dict],
    coords: dict[str, tuple[Fraction, Fraction]],
) -> bool:
    for inst in instructions:
        kind = inst["kind"]
        name = inst["name"]
        if name not in coords:
            return False
        nx, ny = coords[name]
        if kind == "at":
            if (nx, ny) != (inst["x"], inst["y"]):
                return False
        elif kind == "offset":
            bx, by = coords[inst["base"]]
            if (nx, ny) != (bx + inst["dx"], by + inst["dy"]):
                return False
        elif kind == "between":
            lx, ly = coords[inst["left"]]
            rx, ry = coords[inst["right"]]
            if (nx, ny) != ((lx + rx) / 2, (ly + ry) / 2):
                return False
    return True


def solve_linear_system(instructions: list[dict]) -> dict:
    names = sorted(
        {
            node
            for inst in instructions
            for node in (inst["name"], *inst["deps"])
        }
    )
    index_of = {name: i for i, name in enumerate(names)}

    active_rows: dict[int, list] = {}
    col_to_rows: dict[int, set[int]] = {i: set() for i in range(len(names))}
    redundant_equations = 0

    for row_id, inst in enumerate(instructions):
        kind = inst["kind"]
        coeffs: dict[int, Fraction] = {}

        if kind == "at":
            coeffs[index_of[inst["name"]]] = Fraction(1)
            rx, ry = inst["x"], inst["y"]
        elif kind == "offset":
            coeffs[index_of[inst["name"]]] = Fraction(1)
            base_col = index_of[inst["base"]]
            updated = coeffs.get(base_col, Fraction(0)) - Fraction(1)
            if updated == 0:
                coeffs.pop(base_col, None)
            else:
                coeffs[base_col] = updated
            rx, ry = inst["dx"], inst["dy"]
        else:
            coeffs[index_of[inst["name"]]] = Fraction(2)
            for dep in (inst["left"], inst["right"]):
                dep_col = index_of[dep]
                updated = coeffs.get(dep_col, Fraction(0)) - Fraction(1)
                if updated == 0:
                    coeffs.pop(dep_col, None)
                else:
                    coeffs[dep_col] = updated
            rx, ry = Fraction(0), Fraction(0)

        if not coeffs:
            assert rx == 0 and ry == 0
            redundant_equations += 1
            continue

        active_rows[row_id] = [coeffs, rx, ry]
        for col in coeffs:
            col_to_rows[col].add(row_id)

    echelon_pivots: list[tuple[int, dict[int, Fraction], Fraction, Fraction]] = []

    while active_rows:
        pivot_rid = min(
            active_rows,
            key=lambda rid: (
                len(active_rows[rid][0]),
                min(len(col_to_rows[c]) for c in active_rows[rid][0]),
            ),
        )
        coeffs, rx, ry = active_rows.pop(pivot_rid)
        for col in coeffs:
            col_to_rows[col].discard(pivot_rid)

        pivot_col = min(coeffs, key=lambda col: len(col_to_rows[col]))
        pivot_val = coeffs[pivot_col]

        if pivot_val != 1:
            coeffs = {col: val / pivot_val for col, val in coeffs.items()}
            rx /= pivot_val
            ry /= pivot_val

        echelon_pivots.append((pivot_col, coeffs, rx, ry))

        for other_rid in list(col_to_rows[pivot_col]):
            other_row = active_rows[other_rid]
            other_coeffs = other_row[0]
            factor = other_coeffs.pop(pivot_col)
            col_to_rows[pivot_col].discard(other_rid)

            for col, val in coeffs.items():
                if col == pivot_col:
                    continue
                updated = other_coeffs.get(col, Fraction(0)) - factor * val
                if updated == 0:
                    if col in other_coeffs:
                        del other_coeffs[col]
                        col_to_rows[col].discard(other_rid)
                else:
                    if col not in other_coeffs:
                        col_to_rows[col].add(other_rid)
                    other_coeffs[col] = updated

            other_row[1] -= factor * rx
            other_row[2] -= factor * ry

            if not other_coeffs:
                assert other_row[1] == 0 and other_row[2] == 0
                del active_rows[other_rid]
                redundant_equations += 1

    rref_by_col: dict[int, tuple[dict[int, Fraction], Fraction, Fraction]] = {}

    for pivot_col, coeffs, rx, ry in reversed(echelon_pivots):
        reduced_coeffs: dict[int, Fraction] = {pivot_col: Fraction(1)}
        reduced_rx = rx
        reduced_ry = ry

        for col, val in coeffs.items():
            if col == pivot_col:
                continue
            if col in rref_by_col:
                sub_coeffs, sub_rx, sub_ry = rref_by_col[col]
                reduced_rx -= val * sub_rx
                reduced_ry -= val * sub_ry
                for sub_col, sub_val in sub_coeffs.items():
                    if sub_col == col:
                        continue
                    updated = reduced_coeffs.get(sub_col, Fraction(0)) - val * sub_val
                    if updated == 0:
                        reduced_coeffs.pop(sub_col, None)
                    else:
                        reduced_coeffs[sub_col] = updated
            else:
                updated = reduced_coeffs.get(col, Fraction(0)) + val
                if updated == 0:
                    reduced_coeffs.pop(col, None)
                else:
                    reduced_coeffs[col] = updated

        rref_by_col[pivot_col] = (reduced_coeffs, reduced_rx, reduced_ry)

    resolved_coords: dict[str, tuple[Fraction, Fraction]] = {}
    concrete_coords: dict[str, tuple[Fraction, Fraction]] = {}
    free_locations: list[str] = []

    for col, name in enumerate(names):
        if col in rref_by_col:
            r_coeffs, rx, ry = rref_by_col[col]
            concrete_coords[name] = (rx, ry)
            if len(r_coeffs) == 1:
                resolved_coords[name] = (rx, ry)
        else:
            free_locations.append(name)
            concrete_coords[name] = (Fraction(0), Fraction(0))

    assert verify_trail_constraints(instructions, concrete_coords)

    return {
        "resolved_coords": resolved_coords,
        "concrete_coords": concrete_coords,
        "total_locations": len(names),
        "free_locations": free_locations,
        "rank": len(echelon_pivots),
        "redundant_equations": redundant_equations,
    }


def locate_target(instructions: list[dict], target: str) -> dict:
    trail_instructions = collect_target_closure(instructions, target)
    coords, depths = propagate_coordinates(trail_instructions)

    if target in coords and verify_trail_constraints(trail_instructions, coords):
        solver_mode = "Direct Anchor Propagation"
        direct_resolved = len(coords)
        coupled_resolved = 0
        total_locations = len(coords)
        free_count = 0
        redundant_equations = 0
        target_depth: int | None = depths[target]
    else:
        trail_instructions = collect_connected_component(instructions, target)
        direct_coords, direct_depths = propagate_coordinates(trail_instructions)
        system = solve_linear_system(trail_instructions)
        coords = system["resolved_coords"]
        solver_mode = "Simultaneous Linear Triangulation (Sparse RREF)"
        direct_resolved = len(direct_coords)
        coupled_resolved = len(coords) - direct_resolved
        total_locations = system["total_locations"]
        free_count = len(system["free_locations"])
        redundant_equations = system["redundant_equations"]
        target_depth = direct_depths.get(target)

    assert target in coords
    tx, ty = coords[target]
    assert tx.denominator == 1 and ty.denominator == 1

    target_rules = [inst for inst in trail_instructions if inst["name"] == target]
    primary_rule = target_rules[0]

    target_deps: dict[str, tuple[Fraction, Fraction] | None] = {
        dep: coords.get(dep) for dep in primary_rule["deps"]
    }

    xs = [coord[0] for coord in coords.values()]
    ys = [coord[1] for coord in coords.values()]

    return {
        "target": target,
        "target_coords": (tx.numerator, ty.numerator),
        "target_depth": target_depth,
        "target_rule": primary_rule["raw"],
        "target_deps": target_deps,
        "solver_mode": solver_mode,
        "trail_instructions": len(trail_instructions),
        "trail_kinds": Counter(inst["kind"] for inst in trail_instructions),
        "total_locations": total_locations,
        "resolved_locations": len(coords),
        "direct_resolved": direct_resolved,
        "coupled_resolved": coupled_resolved,
        "free_locations": free_count,
        "redundant_equations": redundant_equations,
        "trail_x_bounds": (min(xs), max(xs)),
        "trail_y_bounds": (min(ys), max(ys)),
    }


def survey_volcano_site(raw_notes: str) -> dict:
    instructions = parse_hat_instructions(raw_notes)
    shovel = locate_target(instructions, SHOVEL_LOCATION)
    barrel = locate_target(instructions, BARREL_LOCATION)

    return {
        "total_instructions": len(instructions),
        "all_kinds": Counter(inst["kind"] for inst in instructions),
        "shovel": shovel,
        "barrel": barrel,
    }


def format_fraction(value: Fraction) -> str:
    if value.denominator == 1:
        return str(value.numerator)
    return f"{value.numerator}/{value.denominator}"


def format_coords(coords: tuple[int, int]) -> str:
    return f"{coords[0]},{coords[1]}"


def format_fraction_coords(coords: tuple[Fraction, Fraction] | None) -> str:
    if coords is None:
        return "underdetermined (cancels out)"
    return f"{format_fraction(coords[0])},{format_fraction(coords[1])}"


def print_volcano_excavation_report(survey: dict) -> None:
    shovel = survey["shovel"]
    barrel = survey["barrel"]
    total = survey["total_instructions"]

    print("=== Lava Flows: Volcano Excavation & Quantum Uncertainty Survey ===")
    print(f"Hat-Taped Instructions Read:    {total}")
    print("\n--- Hat Document Breakdown (Shovel / Giant X / Total in Hat) ---")
    for kind, label in INSTRUCTION_LABELS.items():
        print(
            f"  {label:<28} | "
            f"Shovel: {shovel['trail_kinds'][kind]:>4} | "
            f"Giant X: {barrel['trail_kinds'][kind]:>4} | "
            f"Total: {survey['all_kinds'][kind]:>4}"
        )

    sx_min, sx_max = shovel["trail_x_bounds"]
    sy_min, sy_max = shovel["trail_y_bounds"]
    print("\n=== Part 1: Emergency Backup Shovel (Metamorphic Rock Pile) ===")
    print(f"  Resolution Method:            {shovel['solver_mode']}")
    print(f"  Shovel-Trail Clues Followed:  {shovel['trail_instructions']}")
    print(f"  Non-Shovel Clues Skipped:     {total - shovel['trail_instructions']}")
    print(f"  Locations Resolved on Trail:  {shovel['resolved_locations']}")
    if shovel["target_depth"] is not None:
        print(f"  Chain Depth from Anchors:     {shovel['target_depth']} steps")
    print(
        f"  Trail Survey Bounds:          "
        f"X [{format_fraction(sx_min)}..{format_fraction(sx_max)}], "
        f"Y [{format_fraction(sy_min)}..{format_fraction(sy_max)}]"
    )
    print(f"  Final Bearing Rule:           {shovel['target_rule']}")
    for dep_name, dep_coords in shovel["target_deps"].items():
        print(
            f"  Final Reference ({dep_name}):          "
            f"{format_fraction_coords(dep_coords)}"
        )
    print(
        f"\n  Part 1 {shovel['target']} Coordinates:   "
        f"{format_coords(shovel['target_coords'])}\n"
    )

    bx_min, bx_max = barrel["trail_x_bounds"]
    by_min, by_max = barrel["trail_y_bounds"]
    print("=== Part 2: Barrel of Quantum Uncertainty (Buried Under Giant X) ===")
    print(f"  Resolution Method:            {barrel['solver_mode']}")
    print(f"  Connected Clues Analyzed:     {barrel['trail_instructions']}")
    print(f"  Unrelated Clues Skipped:      {total - barrel['trail_instructions']}")
    print(
        f"  Locations Resolved:           {barrel['resolved_locations']} / "
        f"{barrel['total_locations']}"
    )
    print(f"  Resolved by Direct Steps:     {barrel['direct_resolved']}")
    print(f"  Unlocked by Coupled Algebra:  {barrel['coupled_resolved']}")
    print(f"  Floating / Free Landmarks:    {barrel['free_locations']}")
    print(f"  Redundant Cross-Checks:       {barrel['redundant_equations']}")
    print(
        f"  Excavation Survey Bounds:     "
        f"X [{format_fraction(bx_min)}..{format_fraction(bx_max)}], "
        f"Y [{format_fraction(by_min)}..{format_fraction(by_max)}]"
    )
    print(f"  Final Bearing Rule:           {barrel['target_rule']}")
    for dep_name, dep_coords in barrel["target_deps"].items():
        print(
            f"  Final Reference ({dep_name:<6}):     "
            f"{format_fraction_coords(dep_coords)}"
        )

    sx, sy = shovel["target_coords"]
    bx, by = barrel["target_coords"]
    dx, dy = bx - sx, by - sy
    manhattan = abs(dx) + abs(dy)
    print(
        f"\n  Hike from Shovel to Giant X:  {dx:+d},{dy:+d} "
        f"(Manhattan distance: {manhattan})"
    )
    print(
        f"  Part 2 {barrel['target']} Coordinates:        "
        f"{format_coords(barrel['target_coords'])}"
    )


if __name__ == "__main__":
    puzzle_input = Path("day7_input.txt").read_text(encoding="utf-8")
    volcano_survey = survey_volcano_site(puzzle_input)
    print_volcano_excavation_report(volcano_survey)
