from collections import Counter
from pathlib import Path

WILDCARD = "?"
BARCODE_COLORS = {
    "r": "Red",
    "o": "Orange",
    "y": "Yellow",
    "g": "Green",
    "b": "Blue",
    "v": "Violet",
}


def minimum_printer_instructions(barcode: str) -> int:
    length = len(barcode)
    if length == 0:
        return 0

    present_colors = {ch for ch in barcode if ch != WILDCARD}
    if len(present_colors) <= 1:
        return 1

    known_mask = int("".join("1" if ch != WILDCARD else "0" for ch in barcode), 2)
    color_pairs = []
    for color in present_colors:
        mask = int("".join("1" if ch == color else "0" for ch in barcode), 2)
        color_pairs.append((mask, known_mask ^ mask))

    bad_cache: dict[int, bool] = {}

    def has_conflict(distance: int) -> bool:
        cached = bad_cache.get(distance)
        if cached is not None:
            return cached
        conflict = any((mask >> distance) & other for mask, other in color_pairs)
        bad_cache[distance] = conflict
        return conflict

    for period in range(2, length + 1):
        if all(not has_conflict(step) for step in range(period, length, period)):
            return period

    return length


def reconstruct_printer_template(barcode: str, period: int) -> str:
    slots = [WILDCARD] * period
    for index, color in enumerate(barcode):
        if color != WILDCARD:
            slots[index % period] = color
    return "".join(slots)


def verify_printer_program(barcode: str, instructions: str) -> bool:
    period = len(instructions)
    return all(
        color == WILDCARD or instructions[index % period] == color
        for index, color in enumerate(barcode)
    )


def format_template_preview(template: str, limit: int = 64) -> str:
    if len(template) <= limit:
        return template
    return f"{template[:32]}...{template[-16:]}"


def audit_perilous_pier(raw_manifest: str) -> dict:
    barcodes = [line.strip() for line in raw_manifest.strip().splitlines() if line.strip()]
    instructions_by_length = Counter()
    surviving_colors = Counter()
    total_stripes = 0
    damaged_stripes = 0
    completely_illegible = 0

    for barcode in barcodes:
        total_stripes += len(barcode)
        wildcards = barcode.count(WILDCARD)
        damaged_stripes += wildcards
        if wildcards == len(barcode):
            completely_illegible += 1

        for ch in barcode:
            if ch != WILDCARD:
                surviving_colors[ch] += 1

        needed = minimum_printer_instructions(barcode)
        instructions_by_length[needed] += 1

    total_instructions = sum(
        needed * count for needed, count in instructions_by_length.items()
    )

    giant_barcode = "".join(barcodes)
    giant_instructions = minimum_printer_instructions(giant_barcode)
    giant_template = reconstruct_printer_template(giant_barcode, giant_instructions)
    giant_wildcard_slots = giant_template.count(WILDCARD)

    return {
        "containers": len(barcodes),
        "total_stripes": total_stripes,
        "legible_stripes": total_stripes - damaged_stripes,
        "damaged_stripes": damaged_stripes,
        "completely_illegible": completely_illegible,
        "surviving_colors": surviving_colors,
        "instructions_by_length": dict(sorted(instructions_by_length.items())),
        "total_instructions": total_instructions,
        "instructions_saved": total_stripes - total_instructions,
        "giant_barcode": giant_barcode,
        "newlines_stripped": max(0, len(barcodes) - 1),
        "giant_instructions": giant_instructions,
        "giant_template": giant_template,
        "giant_locked_slots": giant_instructions - giant_wildcard_slots,
        "giant_wildcard_slots": giant_wildcard_slots,
        "giant_cycles": total_stripes / giant_instructions if giant_instructions else 0.0,
        "giant_instructions_saved": total_stripes - giant_instructions,
    }


def print_pier_manifest_report(audit: dict) -> None:
    print("=== Perilous Pier: Parabola Shipment Barcode Repair Log ===")
    print(f"Lines in Document:              {audit['containers']}")
    print(f"Total Barcode Stripes:          {audit['total_stripes']}")
    print(f"Surviving Color Stripes:        {audit['legible_stripes']}")
    print(f"Weather-Damaged (?) Stripes:    {audit['damaged_stripes']}")
    print(f"Completely Illegible Lines:     {audit['completely_illegible']}\n")

    print("--- Surviving Pigment Inventory ---")
    for code, name in BARCODE_COLORS.items():
        print(f"  {name:<7} ({code}) | Readable stripes: {audit['surviving_colors'][code]:>4}")

    print("\n=== Part 1: Individual Container Manifest (Original Per-Line Reading) ===")
    for needed, count in audit["instructions_by_length"].items():
        unit = "instruction " if needed == 1 else "instructions"
        subtotal = needed * count
        print(
            f"  {needed:>2} {unit} | "
            f"Containers: {count:>4} | "
            f"Subtotal instructions: {subtotal:>4}"
        )
    print(f"\nInstructions saved by per-container repeat loops: {audit['instructions_saved']}")
    print(f"Part 1 Total (Separate Barcodes):                 {audit['total_instructions']}\n")

    print("=== Part 2: Reassembled Giant Barcode (Post-Miscommunication Newline Strip) ===")
    print(f"Spurious Newlines Stripped:     {audit['newlines_stripped']}")
    print(f"Giant Barcode Length:           {audit['total_stripes']} stripes")
    print(f"Locked Color Slots in Cycle:    {audit['giant_locked_slots']}")
    print(f"Flexible Wildcard (?) Slots:    {audit['giant_wildcard_slots']}")
    print(f"Printer Loop Repeats Needed:    {audit['giant_cycles']:.2f} cycles")
    print(f"Minimal Sequence Preview:       {format_template_preview(audit['giant_template'])}")
    print(f"Instructions Saved vs Linear:   {audit['giant_instructions_saved']}")

    cost_delta = audit["total_instructions"] - audit["giant_instructions"]
    print(f"Licensing Reduction vs Part 1:  {cost_delta:+d} instructions")
    print(f"Part 2 Total (Single Giant Barcode):              {audit['giant_instructions']}")


if __name__ == "__main__":
    puzzle_input = Path("day4_input.txt").read_text(encoding="utf-8")
    pier_audit = audit_perilous_pier(puzzle_input)
    filled_giant_program = pier_audit["giant_template"].replace(WILDCARD, "r")
    assert verify_printer_program(pier_audit["giant_barcode"], filled_giant_program)
    print_pier_manifest_report(pier_audit)
