from collections import Counter
import math
from pathlib import Path

SECURITY_PROTOCOL_OFFSET = 100_000_000_000_000


def parse_warden_parameters(raw_input: str) -> dict:
    fields: dict[str, str] = {}
    for line in raw_input.strip().splitlines():
        cleaned = line.strip()
        if not cleaned:
            continue
        key, value = cleaned.split(":", 1)
        fields[key.strip().lower()] = value.strip()

    return {
        "seed": fields["seed"],
        "password_start": int(fields["password start"]),
        "password_length": int(fields["password length"]),
    }


def find_extension_step(seed_length: int, position: int) -> int:
    offset = position - seed_length
    step = (math.isqrt(8 * offset - 7) + 1) // 2
    assert step * (step - 1) // 2 < offset <= step * (step + 1) // 2
    return step


def trace_letter_to_seed(seed: str, position: int) -> tuple[str, list[tuple[int, int]]]:
    seed_length = len(seed)
    current = position
    hops: list[tuple[int, int]] = []

    while current > seed_length:
        step = find_extension_step(seed_length, current)
        prev_length = seed_length + step * (step - 1) // 2
        index_in_block = current - prev_length - 1
        current = (2 * step - 1) - index_in_block
        hops.append((step, current))

    return seed[current - 1], hops


def generate_pass_password(seed: str, password_start: int, password_length: int) -> dict:
    required_length = password_start + password_length - 1
    stream = list(seed)
    step = 0
    last_copied = ""

    while len(stream) < required_length:
        step += 1
        chunk = stream[step - 1 : 2 * step - 1]
        reversed_chunk = chunk[::-1]
        stream.extend(reversed_chunk)
        last_copied = "".join(reversed_chunk)

    extended_text = "".join(stream)
    start_index = password_start - 1
    end_index = start_index + password_length
    password = extended_text[start_index:end_index]

    traced_password = "".join(
        trace_letter_to_seed(seed, pos)[0]
        for pos in range(password_start, required_length + 1)
    )
    assert traced_password == password

    return {
        "seed": seed,
        "password_start": password_start,
        "password_length": password_length,
        "required_length": required_length,
        "steps_completed": step,
        "final_length": len(extended_text),
        "overshoot_letters": len(extended_text) - required_length,
        "last_appended_block": last_copied,
        "password_letters": Counter(password),
        "stream_letters": Counter(extended_text),
        "password": password,
    }


def generate_protocol_password(
    seed: str,
    base_start: int,
    password_length: int,
    protocol_offset: int = SECURITY_PROTOCOL_OFFSET,
) -> dict:
    shifted_start = base_start + protocol_offset
    shifted_end = shifted_start + password_length - 1
    seed_length = len(seed)

    letters: list[str] = []
    hop_counts: list[int] = []
    first_steps: set[int] = set()

    for pos in range(shifted_start, shifted_end + 1):
        letter, hops = trace_letter_to_seed(seed, pos)
        letters.append(letter)
        hop_counts.append(len(hops))
        if hops:
            first_steps.add(hops[0][0])

    final_step = find_extension_step(seed_length, shifted_end)
    virtual_stream_length = seed_length + final_step * (final_step + 1) // 2
    password = "".join(letters)

    return {
        "seed": seed,
        "protocol_offset": protocol_offset,
        "password_start": shifted_start,
        "password_end": shifted_end,
        "password_length": password_length,
        "steps_required": final_step,
        "virtual_stream_length": virtual_stream_length,
        "window_steps": sorted(first_steps),
        "min_hops": min(hop_counts),
        "max_hops": max(hop_counts),
        "total_hops": sum(hop_counts),
        "password_letters": Counter(password),
        "password": password,
    }


def print_warden_dossier(original: dict, updated: dict) -> None:
    print("=== Word Pass: Underground Neutrino Collector Gatehouse ===")
    print(f"Anticryptographic Seed:       {original['seed']} ({len(original['seed'])} letters)\n")

    print("=== Part 1: Original Pass Password Word (Rejected by Warden) ===")
    print(
        f"Password Slice Window:        "
        f"letters {original['password_start']}..{original['required_length']} "
        f"({original['password_length']} letters)"
    )
    print(f"Extension Steps Executed:     {original['steps_completed']}")
    print(
        f"Extended Stream Length:       {original['final_length']} letters "
        f"(+{original['overshoot_letters']} past window)"
    )
    print(
        f"Final Reversed Block (N={original['steps_completed']}): "
        f"{original['last_appended_block']}"
    )
    print(f"Part 1 Pass Password Word:    {original['password']}\n")

    print("=== Part 2: Updated Security Protocol (+100,000,000,000,000 Shift) ===")
    print(f"Protocol Shift Applied:       +{updated['protocol_offset']:,}")
    print(
        f"Shifted Slice Window:         "
        f"letters {updated['password_start']:,}..{updated['password_end']:,} "
        f"({updated['password_length']} letters)"
    )
    print(f"Virtual Extension Steps (N):  {updated['steps_required']:,}")
    print(f"Virtual Stream Length:        {updated['virtual_stream_length']:,} letters")
    print(
        f"Window Entry Steps Covered:   "
        f"{', '.join(f'{step:,}' for step in updated['window_steps'])}"
    )
    print(
        f"Reverse Trace Depth to Seed:  "
        f"{updated['min_hops']}..{updated['max_hops']} hops "
        f"({updated['total_hops']} total jumps)"
    )
    print(f"Part 2 Pass Password Word:    {updated['password']}\n")

    print("--- Seed Letter Footprint (Part 1 / Part 2 / Part 1 Extended Stream) ---")
    for letter in dict.fromkeys(original["seed"]):
        print(
            f"  '{letter}' | "
            f"Part 1: {original['password_letters'][letter]:>2} | "
            f"Part 2: {updated['password_letters'][letter]:>2} | "
            f"Part 1 stream: {original['stream_letters'][letter]:>4}"
        )


if __name__ == "__main__":
    puzzle_input = Path("day8_input.txt").read_text(encoding="utf-8")
    params = parse_warden_parameters(puzzle_input)
    original_report = generate_pass_password(
        params["seed"],
        params["password_start"],
        params["password_length"],
    )
    updated_report = generate_protocol_password(
        params["seed"],
        params["password_start"],
        params["password_length"],
    )
    print_warden_dossier(original_report, updated_report)
