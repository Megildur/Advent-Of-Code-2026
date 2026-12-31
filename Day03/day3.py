from collections import Counter
from pathlib import Path

TREE = "#"
GROUND = "."


def survey_foggy_forest(raw_map: str) -> dict:
    grid = [line.strip() for line in raw_map.strip().splitlines() if line.strip()]
    height = len(grid)
    width = len(grid[0]) if height else 0

    trees = [
        (r, c)
        for r, row in enumerate(grid)
        for c, cell in enumerate(row)
        if cell == TREE
    ]

    aligned_by_step = Counter()
    diamond_squares = 0
    tilted_squares = 0
    rotated_by_span = Counter()

    num_trees = len(trees)
    for i in range(num_trees):
        r1, c1 = trees[i]
        for j in range(i + 1, num_trees):
            r2, c2 = trees[j]
            if c2 <= c1:
                continue
            dr = r2 - r1
            dc = c2 - c1
            if r2 + dc < height and c1 - dr >= 0:
                if grid[r2 + dc][c2 - dr] == TREE and grid[r1 + dc][c1 - dr] == TREE:
                    if dr == 0:
                        aligned_by_step[dc] += 1
                    else:
                        rotated_by_span[dr + dc] += 1
                        if dr == dc:
                            diamond_squares += 1
                        else:
                            tilted_squares += 1

    total_trees = num_trees
    total_plots = height * width
    total_aligned = sum(aligned_by_step.values())
    total_rotated = diamond_squares + tilted_squares

    return {
        "dimensions": (height, width),
        "trees": total_trees,
        "ground": total_plots - total_trees,
        "aligned_by_step": dict(sorted(aligned_by_step.items())),
        "total_aligned": total_aligned,
        "diamond_squares": diamond_squares,
        "tilted_squares": tilted_squares,
        "rotated_by_span": dict(sorted(rotated_by_span.items())),
        "total_rotated": total_rotated,
        "total_all_squares": total_aligned + total_rotated,
    }


def print_petrichor_report(survey: dict) -> None:
    height, width = survey["dimensions"]
    print("=== Foggy Forest: Petrichor & Afforestation Survey ===")
    print(f"Forest Canopy Grid:       {height} rows x {width} columns")
    print(f"Trees (#) Mapped:         {survey['trees']}")
    print(f"Open Ground (.) Plots:    {survey['ground']}\n")

    print("=== Part 1: Grid-Aligned Afforestation Groves (Original Survey) ===")
    for step, count in survey["aligned_by_step"].items():
        footprint = f"{step + 1}x{step + 1}"
        print(f"  Spacing {step:>3} ({footprint:>7} footprint) | Squares detected: {count:>4}")
    print(f"\nPart 1 Total (Grid-Aligned Squares): {survey['total_aligned']}\n")

    print("=== Part 2: All-Rotation Afforestation Groves (Updated Survey) ===")
    print(f"  Grid-Aligned Groves (0 deg):       {survey['total_aligned']:>5}")
    print(f"  Diamond Groves (45 deg rotated):   {survey['diamond_squares']:>5}")
    print(f"  Skewed / Tilted Groves (any angle):{survey['tilted_squares']:>5}")
    print(f"  Newly Uncovered Rotated Groves:   +{survey['total_rotated']:>5}")
    if survey["rotated_by_span"]:
        smallest_span = min(survey["rotated_by_span"])
        largest_span = max(survey["rotated_by_span"])
        print(
            f"  Rotated Bounding Spans:            "
            f"{smallest_span + 1}x{smallest_span + 1} to {largest_span + 1}x{largest_span + 1}"
        )
    print(f"\nPart 2 Total (All Squares at Any Rotation): {survey['total_all_squares']}")


if __name__ == "__main__":
    puzzle_input = Path("day3_input.txt").read_text(encoding="utf-8")
    forest_survey = survey_foggy_forest(puzzle_input)
    print_petrichor_report(forest_survey)
