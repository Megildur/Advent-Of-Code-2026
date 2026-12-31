from collections import Counter, deque
import heapq
from pathlib import Path
import re

ROOT_ROOM = "T"
RECURSIVE_EXPANSIONS = 8

WALL = "#"
FLOOR = "."

N, S, W, E = 0, 1, 2, 3
PORT_NAMES = ("N", "S", "W", "E")

ROOM_HEADER = re.compile(r'^Room\s+"(.)":$')


def parse_workshop_schematic(raw_schematic: str) -> dict[str, tuple[list[str], list[str]]]:
    rooms: dict[str, tuple[list[str], list[str]]] = {}
    lines = [line.strip() for line in raw_schematic.splitlines()]
    i = 0
    total_lines = len(lines)

    while i < total_lines:
        if not lines[i]:
            i += 1
            continue
        match = ROOM_HEADER.match(lines[i])
        assert match is not None
        room_name = match.group(1)
        i += 1

        while i < total_lines and not lines[i]:
            i += 1
        recursive_grid: list[str] = []
        while i < total_lines and lines[i]:
            recursive_grid.append(lines[i])
            i += 1

        while i < total_lines and not lines[i]:
            i += 1
        mundane_grid: list[str] = []
        while i < total_lines and lines[i]:
            mundane_grid.append(lines[i])
            i += 1

        rooms[room_name] = (recursive_grid, mundane_grid)

    return rooms


def solve_mundane_room(grid: list[str]) -> tuple[list[list[int | None]], tuple[int, int, int, int]]:
    height = len(grid)
    width = len(grid[0])
    assert height == width

    n_cols = [c for c in range(width) if grid[0][c] == FLOOR]
    s_cols = [c for c in range(width) if grid[height - 1][c] == FLOOR]
    w_rows = [r for r in range(height) if grid[r][0] == FLOOR]
    e_rows = [r for r in range(height) if grid[r][width - 1] == FLOOR]

    assert len(n_cols) == 1 and len(s_cols) == 1
    assert len(w_rows) == 1 and len(e_rows) == 1

    doorways = (
        (0, n_cols[0]),
        (height - 1, s_cols[0]),
        (w_rows[0], 0),
        (e_rows[0], width - 1),
    )

    matrix: list[list[int | None]] = [[None] * 4 for _ in range(4)]

    for src_port, start in enumerate(doorways):
        dist = {start: 0}
        queue = deque([start])
        while queue:
            r, c = queue.popleft()
            nd = dist[(r, c)] + 1
            for nr, nc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                if (
                    0 <= nr < height
                    and 0 <= nc < width
                    and grid[nr][nc] == FLOOR
                    and (nr, nc) not in dist
                ):
                    dist[(nr, nc)] = nd
                    queue.append((nr, nc))
        for dst_port, goal in enumerate(doorways):
            matrix[src_port][dst_port] = dist.get(goal)

    return matrix, (n_cols[0], s_cols[0], w_rows[0], e_rows[0])


def dijkstra_distances(
    adj: list[list[tuple[int, int]]],
    start: int,
) -> list[int | None]:
    dist: list[int | None] = [None] * len(adj)
    dist[start] = 0
    heap: list[tuple[int, int]] = [(0, start)]

    while heap:
        cur_d, u = heapq.heappop(heap)
        best = dist[u]
        if best is None or cur_d > best:
            continue
        for v, weight in adj[u]:
            nd = cur_d + weight
            prev = dist[v]
            if prev is None or nd < prev:
                dist[v] = nd
                heapq.heappush(heap, (nd, v))

    return dist


def connected_components(adj: list[list[tuple[int, int]]]) -> list[int]:
    n = len(adj)
    comp = [-1] * n
    cid = 0
    for start in range(n):
        if comp[start] != -1:
            continue
        comp[start] = cid
        queue = deque([start])
        while queue:
            u = queue.popleft()
            for v, _ in adj[u]:
                if comp[v] == -1:
                    comp[v] = cid
                    queue.append(v)
        cid += 1
    return comp


def build_recursive_port_graph(
    template: list[str],
    child_dists: dict[str, list[list[int | None]]],
) -> list[list[tuple[int, int]]]:
    k = len(template)
    adj: list[list[tuple[int, int]]] = [[] for _ in range(4 * k * k)]

    for r in range(k):
        row = template[r]
        for c in range(k):
            mat = child_dists[row[c]]
            base = (r * k + c) * 4
            for p1 in range(4):
                row_p1 = mat[p1]
                for p2 in range(p1 + 1, 4):
                    w = row_p1[p2]
                    if w is not None:
                        adj[base + p1].append((base + p2, w))
                        adj[base + p2].append((base + p1, w))
            if r + 1 < k:
                u = base + S
                v = ((r + 1) * k + c) * 4 + N
                adj[u].append((v, 1))
                adj[v].append((u, 1))
            if c + 1 < k:
                u = base + E
                v = (r * k + c + 1) * 4 + W
                adj[u].append((v, 1))
                adj[v].append((u, 1))

    return adj


def solve_recursive_level(
    templates: dict[str, list[str]],
    child_dists: dict[str, list[list[int | None]]],
) -> tuple[dict[str, list[list[int | None]]], dict]:
    sample_template = next(iter(templates.values()))
    k = len(sample_template)
    assert k % 2 == 1
    mid = k // 2

    center_nodes = (
        (0 * k + mid) * 4 + N,
        ((k - 1) * k + mid) * 4 + S,
        (mid * k + 0) * 4 + W,
        (mid * k + (k - 1)) * 4 + E,
    )

    outer_ports: list[tuple[int, int, int]] = []
    for idx in range(k):
        outer_ports.append((N, idx, (0 * k + idx) * 4 + N))
        outer_ports.append((S, idx, ((k - 1) * k + idx) * 4 + S))
        outer_ports.append((W, idx, (idx * k + 0) * 4 + W))
        outer_ports.append((E, idx, (idx * k + (k - 1)) * 4 + E))

    next_dists: dict[str, list[list[int | None]]] = {}
    same_wall_uturns: dict[str, set[tuple[int, int]]] = {}
    non_center_paired = 0
    non_center_leaks = 0

    for name, template in templates.items():
        adj = build_recursive_port_graph(template, child_dists)
        comp = connected_components(adj)

        groups: dict[int, list[tuple[int, int]]] = {}
        for side, idx, node in outer_ports:
            groups.setdefault(comp[node], []).append((side, idx))

        uturns: set[tuple[int, int]] = set()
        for members in groups.values():
            if len(members) < 2:
                continue
            sides_present = {side for side, _ in members}
            has_center = any(idx == mid for _, idx in members)
            for side, idx in members:
                if idx != mid:
                    non_center_paired += 1
                    if has_center or len(sides_present) > 1:
                        non_center_leaks += 1
                    else:
                        uturns.add((side, idx))
        same_wall_uturns[name] = uturns

        matrix: list[list[int | None]] = [[None] * 4 for _ in range(4)]
        for p in range(4):
            matrix[p][p] = 0

        for src_port in range(3):
            dist_map = dijkstra_distances(adj, center_nodes[src_port])
            for dst_port in range(src_port + 1, 4):
                d_val = dist_map[center_nodes[dst_port]]
                matrix[src_port][dst_port] = d_val
                matrix[dst_port][src_port] = d_val

        next_dists[name] = matrix

    assert non_center_leaks == 0

    for template in templates.values():
        for r in range(k):
            for c in range(k):
                cur = template[r][c]
                if r + 1 < k:
                    below = template[r + 1][c]
                    for idx in range(k):
                        if idx != mid:
                            assert not (
                                (S, idx) in same_wall_uturns[cur]
                                and (N, idx) in same_wall_uturns[below]
                            )
                if c + 1 < k:
                    right = template[r][c + 1]
                    for idx in range(k):
                        if idx != mid:
                            assert not (
                                (E, idx) in same_wall_uturns[cur]
                                and (W, idx) in same_wall_uturns[right]
                            )

    return next_dists, {
        "non_center_paired": non_center_paired,
        "non_center_leaks": non_center_leaks,
    }


def classify_doorway_topology(matrix: list[list[int | None]]) -> str:
    visited = [False] * 4
    bridges: list[str] = []
    for p in range(4):
        if visited[p]:
            continue
        group = [q for q in range(4) if matrix[p][q] is not None]
        for q in group:
            visited[q] = True
        if len(group) >= 2:
            bridges.append("-".join(PORT_NAMES[q] for q in group))
    return " | ".join(bridges) if bridges else "Sealed (No Crossings)"


def navigate_unfathomable_workshop(
    raw_schematic: str,
    root_room: str = ROOT_ROOM,
    expansions: int = RECURSIVE_EXPANSIONS,
) -> dict:
    rooms = parse_workshop_schematic(raw_schematic)
    templates: dict[str, list[str]] = {}
    mundane_dists: dict[str, list[list[int | None]]] = {}
    doorway_alignments: set[tuple[int, int, int, int]] = set()
    template_sizes: set[int] = set()
    mundane_sizes: set[int] = set()

    for name, (rec_grid, mun_grid) in rooms.items():
        k = len(rec_grid)
        assert all(len(row) == k for row in rec_grid)
        assert all(ch in rooms for row in rec_grid for ch in row)
        template_sizes.add(k)
        mundane_sizes.add(len(mun_grid))
        templates[name] = rec_grid
        mat, alignment = solve_mundane_room(mun_grid)
        mundane_dists[name] = mat
        doorway_alignments.add(alignment)

    assert len(template_sizes) == 1 and len(mundane_sizes) == 1
    assert len(doorway_alignments) == 1
    n_c, s_c, w_r, e_r = next(iter(doorway_alignments))
    assert n_c == s_c and w_r == e_r

    k = next(iter(template_sizes))
    m = next(iter(mundane_sizes))

    mundane_topologies = Counter(
        classify_doorway_topology(mat) for mat in mundane_dists.values()
    )

    current_dists = mundane_dists
    ladder: list[dict] = []

    for depth in range(1, expansions + 2):
        current_dists, audit = solve_recursive_level(templates, current_dists)
        root_mat = current_dists[root_room]
        steps_w_to_e = root_mat[W][E]
        assert steps_w_to_e is not None
        ladder.append(
            {
                "expansions": depth - 1,
                "rooms_per_side": k**depth,
                "tiles_per_side": (k**depth) * m,
                "root_topology": classify_doorway_topology(root_mat),
                "steps_w_to_e": steps_w_to_e,
                "non_center_paired": audit["non_center_paired"],
            }
        )

    final_topologies = Counter(
        classify_doorway_topology(mat) for mat in current_dists.values()
    )

    return {
        "root_room": root_room,
        "room_count": len(rooms),
        "template_size": k,
        "mundane_size": m,
        "doorway_coords": (n_c, w_r),
        "mundane_topologies": mundane_topologies,
        "final_topologies": final_topologies,
        "ladder": ladder,
        "final_steps": ladder[-1]["steps_w_to_e"],
    }


def print_workshop_delivery_log(report: dict) -> None:
    k = report["template_size"]
    m = report["mundane_size"]
    ns_col, we_row = report["doorway_coords"]

    print("=== Unfathomable Workshop: Space-Warping Receiving Department Route ===")
    print(f"Root Workshop Blueprint:        Room \"{report['root_room']}\" (Recursive Mode)")
    print(f"Distinct Room Types Cataloged:  {report['room_count']}")
    print(f"Template / Mundane Grid Scale:  {k}x{k} rooms / {m}x{m} tiles per mundane room")
    print(f"Aligned Mundane Doorways:       N/S at col {ns_col}, W/E at row {we_row}\n")

    print("--- Mundane Room Doorway Topologies ---")
    for topology, count in sorted(
        report["mundane_topologies"].items(),
        key=lambda item: (-item[1], item[0]),
    ):
        print(f"  {topology:<24} | Blueprints: {count:>2}")

    print("\n--- Space-Warping Expansion Ladder (Front Door to Receiving Department) ---")
    for stage in report["ladder"]:
        exp = stage["expansions"]
        label = "0 expansions (base)" if exp == 0 else f"{exp} expansion" if exp == 1 else f"{exp} expansions"
        print(
            f"  {label:<20} | "
            f"Map: {stage['tiles_per_side']:>17,} x {stage['tiles_per_side']:<17,} | "
            f"Fewest Steps: {stage['steps_w_to_e']:>18,}"
        )

    final_stage = report["ladder"][-1]
    print("\n--- Final Delivery Manifest ---")
    print(f"Final Expanded Workshop Side:   {final_stage['tiles_per_side']:,} tiles")
    print(f"Root Room \"{report['root_room']}\" Final Wiring:    {final_stage['root_topology']}")
    print(f"Fewest Steps to Receiving Dept: {report['final_steps']}")


if __name__ == "__main__":
    puzzle_input = Path("day12_input.txt").read_text(encoding="utf-8")
    workshop_report = navigate_unfathomable_workshop(puzzle_input)
    print_workshop_delivery_log(workshop_report)
