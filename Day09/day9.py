from collections import Counter, deque
from pathlib import Path

OBSTRUCTION = "#"
DAMAGED = "."

UNKNOWN = -1
ABSENT = 0
PRESENT = 1

TILE_SPECS = {
    "|": ("Vertical Trace", 2, frozenset({"N", "S"})),
    "-": ("Horizontal Trace", 3, frozenset({"W", "E"})),
    "F": ("Top-Left Corner Trace", 5, frozenset({"S", "E"})),
    "7": ("Top-Right Corner Trace", 7, frozenset({"S", "W"})),
    "L": ("Bottom-Left Corner Trace", 11, frozenset({"N", "E"})),
    "J": ("Bottom-Right Corner Trace", 13, frozenset({"N", "W"})),
}

DIRS_TO_TILE = {dirs: symbol for symbol, (_, _, dirs) in TILE_SPECS.items()}
OPPOSITE_DIR = {"N": "S", "S": "N", "W": "E", "E": "W"}
DIR_DELTAS = {"N": (-1, 0), "S": (1, 0), "W": (0, -1), "E": (0, 1)}


def build_board_graph(grid: list[str]) -> tuple:
    height = len(grid)
    width = len(grid[0]) if height else 0

    cell_id: dict[tuple[int, int], int] = {}
    cell_coords: list[tuple[int, int]] = []

    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            if ch != OBSTRUCTION:
                cell_id[(r, c)] = len(cell_coords)
                cell_coords.append((r, c))

    num_cells = len(cell_coords)
    cell_edges: list[dict[str, int]] = [{} for _ in range(num_cells)]
    edge_endpoints: list[tuple[int, int]] = []

    for u, (r, c) in enumerate(cell_coords):
        if c + 1 < width and (r, c + 1) in cell_id:
            v = cell_id[(r, c + 1)]
            eid = len(edge_endpoints)
            edge_endpoints.append((u, v))
            cell_edges[u]["E"] = eid
            cell_edges[v]["W"] = eid
        if r + 1 < height and (r + 1, c) in cell_id:
            v = cell_id[(r + 1, c)]
            eid = len(edge_endpoints)
            edge_endpoints.append((u, v))
            cell_edges[u]["S"] = eid
            cell_edges[v]["N"] = eid

    edge_state = [UNKNOWN] * len(edge_endpoints)

    for u, (r, c) in enumerate(cell_coords):
        ch = grid[r][c]
        if ch == DAMAGED:
            continue
        required_dirs = TILE_SPECS[ch][2]
        for direction in ("N", "S", "W", "E"):
            want = PRESENT if direction in required_dirs else ABSENT
            eid = cell_edges[u].get(direction)
            if eid is None:
                assert want == ABSENT
            else:
                if edge_state[eid] != UNKNOWN:
                    assert edge_state[eid] == want
                edge_state[eid] = want

    return cell_id, cell_coords, cell_edges, edge_endpoints, edge_state


def run_local_propagation(
    cell_edges: list[dict[str, int]],
    edge_endpoints: list[tuple[int, int]],
    edge_state: list[int],
) -> None:
    num_cells = len(cell_edges)
    queue = deque(range(num_cells))
    in_queue = [True] * num_cells

    while queue:
        u = queue.popleft()
        in_queue[u] = False
        ones = 0
        unknowns: list[int] = []

        for eid in cell_edges[u].values():
            state = edge_state[eid]
            if state == PRESENT:
                ones += 1
            elif state == UNKNOWN:
                unknowns.append(eid)

        assert ones <= 2 and ones + len(unknowns) >= 2
        if not unknowns:
            continue

        forced: int | None = None
        if ones == 2:
            forced = ABSENT
        elif ones + len(unknowns) == 2:
            forced = PRESENT

        if forced is not None:
            for eid in unknowns:
                edge_state[eid] = forced
                a, b = edge_endpoints[eid]
                other = b if a == u else a
                if not in_queue[other]:
                    in_queue[other] = True
                    queue.append(other)


def dinic_max_flow(graph: list[list[list[int]]], source: int, sink: int) -> int:
    n = len(graph)
    total_flow = 0

    while True:
        level = [-1] * n
        level[source] = 0
        bfs = deque([source])
        while bfs:
            u = bfs.popleft()
            next_level = level[u] + 1
            for v, cap, _ in graph[u]:
                if cap > 0 and level[v] == -1:
                    level[v] = next_level
                    bfs.append(v)

        if level[sink] == -1:
            break

        it = [0] * n
        while True:
            path_nodes = [source]
            path_edges: list[tuple[int, int]] = []
            while path_nodes:
                u = path_nodes[-1]
                if u == sink:
                    break
                adj_u = graph[u]
                advanced = False
                while it[u] < len(adj_u):
                    idx = it[u]
                    v, cap, _ = adj_u[idx]
                    if cap > 0 and level[v] == level[u] + 1:
                        path_edges.append((u, idx))
                        path_nodes.append(v)
                        advanced = True
                        break
                    it[u] += 1
                if not advanced:
                    level[u] = -1
                    path_nodes.pop()
                    if path_edges:
                        path_edges.pop()
                        it[path_nodes[-1]] += 1

            if not path_nodes:
                break

            bottleneck = min(graph[u][idx][1] for u, idx in path_edges)
            for u, idx in path_edges:
                v, cap, rev = graph[u][idx]
                graph[u][idx][1] = cap - bottleneck
                graph[v][rev][1] += bottleneck
            total_flow += bottleneck

    return total_flow


def compute_sccs(adj: list[list[int]]) -> list[int]:
    n = len(adj)
    index = [-1] * n
    lowlink = [0] * n
    on_stack = [False] * n
    tarjan_stack: list[int] = []
    scc_id = [-1] * n
    current_index = 0
    current_scc = 0

    for start in range(n):
        if index[start] != -1:
            continue
        call_stack: list[tuple[int, int]] = [(start, 0)]
        index[start] = lowlink[start] = current_index
        current_index += 1
        tarjan_stack.append(start)
        on_stack[start] = True

        while call_stack:
            u, pos = call_stack[-1]
            neighbors = adj[u]
            if pos < len(neighbors):
                call_stack[-1] = (u, pos + 1)
                w = neighbors[pos]
                if index[w] == -1:
                    index[w] = lowlink[w] = current_index
                    current_index += 1
                    tarjan_stack.append(w)
                    on_stack[w] = True
                    call_stack.append((w, 0))
                elif on_stack[w]:
                    if index[w] < lowlink[u]:
                        lowlink[u] = index[w]
            else:
                call_stack.pop()
                if lowlink[u] == index[u]:
                    while True:
                        w = tarjan_stack.pop()
                        on_stack[w] = False
                        scc_id[w] = current_scc
                        if w == u:
                            break
                    current_scc += 1
                if call_stack:
                    parent = call_stack[-1][0]
                    if lowlink[u] < lowlink[parent]:
                        lowlink[parent] = lowlink[u]

    return scc_id


def run_global_deduction(
    cell_coords: list[tuple[int, int]],
    cell_edges: list[dict[str, int]],
    edge_endpoints: list[tuple[int, int]],
    edge_state: list[int],
) -> None:
    unknown_edges = [eid for eid, state in enumerate(edge_state) if state == UNKNOWN]
    if not unknown_edges:
        return

    active_cells = sorted(
        {node for eid in unknown_edges for node in edge_endpoints[eid]}
    )
    local_id = {u: idx for idx, u in enumerate(active_cells)}
    num_active = len(active_cells)
    source = num_active
    sink = num_active + 1
    graph: list[list[list[int]]] = [[] for _ in range(num_active + 2)]

    def add_flow_edge(u: int, v: int, cap: int) -> int:
        idx = len(graph[u])
        rev = len(graph[v])
        graph[u].append([v, cap, rev])
        graph[v].append([u, 0, idx])
        return idx

    left_need = 0
    right_need = 0

    for u in active_cells:
        r, c = cell_coords[u]
        ones = sum(1 for eid in cell_edges[u].values() if edge_state[eid] == PRESENT)
        need = 2 - ones
        assert need > 0
        lid = local_id[u]
        if (r + c) % 2 == 0:
            add_flow_edge(source, lid, need)
            left_need += need
        else:
            add_flow_edge(lid, sink, need)
            right_need += need

    assert left_need == right_need

    flow_records: list[tuple[int, int, int]] = []
    for eid in unknown_edges:
        u, v = edge_endpoints[eid]
        ur, uc = cell_coords[u]
        if (ur + uc) % 2 == 0:
            lu, rv = local_id[u], local_id[v]
        else:
            lu, rv = local_id[v], local_id[u]
        idx = add_flow_edge(lu, rv, 1)
        flow_records.append((eid, lu, idx))

    max_flow = dinic_max_flow(graph, source, sink)
    assert max_flow == left_need

    residual_adj: list[list[int]] = [[] for _ in range(num_active)]
    for _, lu, idx in flow_records:
        rv, cap, _ = graph[lu][idx]
        if cap == 0:
            residual_adj[rv].append(lu)
        else:
            residual_adj[lu].append(rv)

    scc_id = compute_sccs(residual_adj)

    for eid, lu, idx in flow_records:
        rv, cap, _ = graph[lu][idx]
        if scc_id[lu] != scc_id[rv]:
            edge_state[eid] = PRESENT if cap == 0 else ABSENT


class SingleLoopSolver:
    def __init__(
        self,
        cell_edges: list[dict[str, int]],
        edge_endpoints: list[tuple[int, int]],
    ) -> None:
        self.num_cells = len(cell_edges)
        self.num_edges = len(edge_endpoints)
        self.cell_edge_list = [list(edges.values()) for edges in cell_edges]
        self.edge_endpoints = edge_endpoints
        self.edge_between: dict[tuple[int, int], int] = {}
        for eid, (u, v) in enumerate(edge_endpoints):
            self.edge_between[(u, v)] = eid
            self.edge_between[(v, u)] = eid

        self.edge_state = [UNKNOWN] * self.num_edges
        self.deg_present = [0] * self.num_cells
        self.deg_unknown = [len(edges) for edges in self.cell_edge_list]
        self.other_end = list(range(self.num_cells))
        self.path_len = [1] * self.num_cells
        self.remaining_unknown = self.num_edges
        self.present_count = 0

        self.edge_trail: list[int] = []
        self.path_trail: list[tuple[int, int, int, int, int, int]] = []

    def checkpoint(self) -> tuple[int, int]:
        return len(self.edge_trail), len(self.path_trail)

    def rollback(self, cp: tuple[int, int]) -> None:
        edge_mark, path_mark = cp

        while len(self.path_trail) > path_mark:
            a, old_end_a, old_len_a, b, old_end_b, old_len_b = self.path_trail.pop()
            self.other_end[a] = old_end_a
            self.path_len[a] = old_len_a
            self.other_end[b] = old_end_b
            self.path_len[b] = old_len_b

        while len(self.edge_trail) > edge_mark:
            eid = self.edge_trail.pop()
            prev_state = self.edge_state[eid]
            self.edge_state[eid] = UNKNOWN
            self.remaining_unknown += 1
            u, v = self.edge_endpoints[eid]
            self.deg_unknown[u] += 1
            self.deg_unknown[v] += 1
            if prev_state == PRESENT:
                self.present_count -= 1
                self.deg_present[u] -= 1
                self.deg_present[v] -= 1

    def propagate(self, assignments: list[tuple[int, int]]) -> bool:
        cp = self.checkpoint()
        queue = deque(assignments)

        while queue:
            eid, desired = queue.popleft()
            current = self.edge_state[eid]
            if current == desired:
                continue
            if current != UNKNOWN:
                self.rollback(cp)
                return False

            u, v = self.edge_endpoints[eid]
            self.edge_state[eid] = desired
            self.edge_trail.append(eid)
            self.remaining_unknown -= 1
            self.deg_unknown[u] -= 1
            self.deg_unknown[v] -= 1

            if desired == PRESENT:
                self.present_count += 1
                self.deg_present[u] += 1
                self.deg_present[v] += 1
                if self.deg_present[u] > 2 or self.deg_present[v] > 2:
                    self.rollback(cp)
                    return False

                if self.other_end[u] == v:
                    if self.path_len[u] < self.num_cells:
                        self.rollback(cp)
                        return False
                else:
                    a = self.other_end[u]
                    b = self.other_end[v]
                    new_len = self.path_len[u] + self.path_len[v]
                    self.path_trail.append(
                        (
                            a,
                            self.other_end[a],
                            self.path_len[a],
                            b,
                            self.other_end[b],
                            self.path_len[b],
                        )
                    )
                    self.other_end[a] = b
                    self.other_end[b] = a
                    self.path_len[a] = new_len
                    self.path_len[b] = new_len

                    closing_eid = self.edge_between.get((a, b))
                    if new_len < self.num_cells:
                        if closing_eid is not None and self.edge_state[closing_eid] == UNKNOWN:
                            queue.append((closing_eid, ABSENT))
                    else:
                        if closing_eid is None or self.edge_state[closing_eid] == ABSENT:
                            self.rollback(cp)
                            return False
                        if self.edge_state[closing_eid] == UNKNOWN:
                            queue.append((closing_eid, PRESENT))

            for node in (u, v):
                dp = self.deg_present[node]
                du = self.deg_unknown[node]
                if dp + du < 2:
                    self.rollback(cp)
                    return False
                if du == 0:
                    continue
                if dp == 2:
                    for neid in self.cell_edge_list[node]:
                        if self.edge_state[neid] == UNKNOWN:
                            queue.append((neid, ABSENT))
                elif dp + du == 2:
                    for neid in self.cell_edge_list[node]:
                        if self.edge_state[neid] == UNKNOWN:
                            queue.append((neid, PRESENT))

        return True

    def is_biconnected(self) -> bool:
        if self.remaining_unknown == 0:
            return self.present_count == self.num_cells

        active_cells = [u for u, du in enumerate(self.deg_unknown) if du > 0]
        m = len(active_cells)
        if m == 0:
            return self.present_count == self.num_cells

        local_id = {u: idx for idx, u in enumerate(active_cells)}
        adj: list[list[tuple[int, int]]] = [[] for _ in range(m)]
        local_eid = 0

        for idx, u in enumerate(active_cells):
            if self.deg_present[u] == 1:
                v = self.other_end[u]
                if u < v:
                    v_idx = local_id[v]
                    adj[idx].append((v_idx, local_eid))
                    adj[v_idx].append((idx, local_eid))
                    local_eid += 1

        for idx, u in enumerate(active_cells):
            for eid in self.cell_edge_list[u]:
                if self.edge_state[eid] == UNKNOWN:
                    a, b = self.edge_endpoints[eid]
                    v = b if a == u else a
                    if u < v:
                        v_idx = local_id[v]
                        adj[idx].append((v_idx, local_eid))
                        adj[v_idx].append((idx, local_eid))
                        local_eid += 1

        if m == 2:
            return len(adj[0]) >= 2

        disc = [-1] * m
        low = [0] * m
        disc[0] = low[0] = 0
        timer = 1
        visited_count = 1
        root_children = 0
        stack: list[tuple[int, int, int]] = [(0, -1, 0)]

        while stack:
            u, parent_eid, pos = stack[-1]
            neighbors = adj[u]
            if pos < len(neighbors):
                stack[-1] = (u, parent_eid, pos + 1)
                w, eid = neighbors[pos]
                if eid == parent_eid:
                    continue
                if disc[w] == -1:
                    disc[w] = low[w] = timer
                    timer += 1
                    visited_count += 1
                    if u == 0:
                        root_children += 1
                        if root_children >= 2:
                            return False
                    stack.append((w, eid, 0))
                elif disc[w] < low[u]:
                    low[u] = disc[w]
            else:
                stack.pop()
                if stack:
                    parent = stack[-1][0]
                    if low[u] < low[parent]:
                        low[parent] = low[u]
                    if parent != 0 and low[u] >= disc[parent]:
                        return False

        return visited_count == m

    def choose_branch_edge(self) -> int:
        best_cell = -1
        best_key = (99, 99, 1)
        for u in range(self.num_cells):
            du = self.deg_unknown[u]
            if du == 0:
                continue
            key = (du, 1 - self.deg_present[u], -self.path_len[u])
            if key < best_key:
                best_key = key
                best_cell = u

        best_eid = -1
        best_edge_key = (99, 99, 1)
        for eid in self.cell_edge_list[best_cell]:
            if self.edge_state[eid] != UNKNOWN:
                continue
            a, b = self.edge_endpoints[eid]
            other = b if a == best_cell else a
            edge_key = (
                self.deg_unknown[other],
                1 - self.deg_present[other],
                -self.path_len[other],
            )
            if edge_key < best_edge_key:
                best_edge_key = edge_key
                best_eid = eid

        return best_eid

    def solve_backtrack(self) -> tuple[int, int]:
        branches = 0
        backtracks = 0
        stack: list[tuple[int, int, tuple[int, int]]] = []

        while self.remaining_unknown > 0:
            eid = self.choose_branch_edge()
            branches += 1
            cp = self.checkpoint()
            if self.propagate([(eid, PRESENT)]) and self.is_biconnected():
                stack.append((eid, ABSENT, cp))
                continue
            self.rollback(cp)
            backtracks += 1

            if self.propagate([(eid, ABSENT)]) and self.is_biconnected():
                continue
            self.rollback(cp)
            backtracks += 1

            recovered = False
            while stack:
                prev_eid, alt_state, prev_cp = stack.pop()
                self.rollback(prev_cp)
                backtracks += 1
                if self.propagate([(prev_eid, alt_state)]) and self.is_biconnected():
                    recovered = True
                    break
                self.rollback(prev_cp)
            assert recovered

        return branches, backtracks


def reconstruct_board(
    grid: list[str],
    cell_id: dict[tuple[int, int], int],
    cell_edges: list[dict[str, int]],
    edge_state: list[int],
) -> list[str]:
    repaired_rows: list[str] = []
    for r, row in enumerate(grid):
        chars = list(row)
        for c, ch in enumerate(row):
            if ch != DAMAGED:
                continue
            u = cell_id[(r, c)]
            if any(edge_state[eid] == UNKNOWN for eid in cell_edges[u].values()):
                continue
            dirs = frozenset(
                direction
                for direction, eid in cell_edges[u].items()
                if edge_state[eid] == PRESENT
            )
            assert len(dirs) == 2
            chars[c] = DIRS_TO_TILE[dirs]
        repaired_rows.append("".join(chars))
    return repaired_rows


def verify_single_closed_loop(original_grid: list[str], repaired_grid: list[str]) -> int:
    height = len(original_grid)
    width = len(original_grid[0]) if height else 0
    assert len(repaired_grid) == height

    trace_cells: list[tuple[int, int]] = []
    for r, (orig_row, rep_row) in enumerate(zip(original_grid, repaired_grid)):
        assert len(rep_row) == width
        for c, (orig_ch, rep_ch) in enumerate(zip(orig_row, rep_row)):
            if orig_ch == OBSTRUCTION:
                assert rep_ch == OBSTRUCTION
            else:
                assert rep_ch in TILE_SPECS
                if orig_ch != DAMAGED:
                    assert rep_ch == orig_ch
                trace_cells.append((r, c))

    for r, c in trace_cells:
        dirs = TILE_SPECS[repaired_grid[r][c]][2]
        for direction in dirs:
            dr, dc = DIR_DELTAS[direction]
            nr, nc = r + dr, c + dc
            assert 0 <= nr < height and 0 <= nc < width
            neighbor_ch = repaired_grid[nr][nc]
            assert neighbor_ch in TILE_SPECS
            assert OPPOSITE_DIR[direction] in TILE_SPECS[neighbor_ch][2]

    start = trace_cells[0]
    first_dir = next(iter(TILE_SPECS[repaired_grid[start[0]][start[1]]][2]))
    prev = start
    dr, dc = DIR_DELTAS[first_dir]
    curr = (start[0] + dr, start[1] + dc)
    steps = 1

    while curr != start:
        r, c = curr
        next_cell = None
        for direction in TILE_SPECS[repaired_grid[r][c]][2]:
            ndr, ndc = DIR_DELTAS[direction]
            cand = (r + ndr, c + ndc)
            if cand != prev:
                next_cell = cand
                break
        assert next_cell is not None
        prev, curr = curr, next_cell
        steps += 1
        assert steps <= len(trace_cells)

    assert steps == len(trace_cells)
    return steps


def calculate_print_metrics(original_grid: list[str], repaired_grid: list[str]) -> dict:
    undamaged_counts = Counter()
    repaired_counts = Counter()
    shape_times = Counter()
    obstructions = 0
    still_damaged = 0

    for r, (orig_row, rep_row) in enumerate(zip(original_grid, repaired_grid)):
        for c, (orig_ch, rep_ch) in enumerate(zip(orig_row, rep_row)):
            if orig_ch == OBSTRUCTION:
                obstructions += 1
            elif rep_ch == DAMAGED:
                still_damaged += 1
            else:
                if orig_ch == DAMAGED:
                    repaired_counts[rep_ch] += 1
                else:
                    undamaged_counts[rep_ch] += 1
                position_factor = 1 + r + 1000 * c
                shape_times[rep_ch] += TILE_SPECS[rep_ch][1] * position_factor

    undamaged_total = sum(undamaged_counts.values())
    repaired_total = sum(repaired_counts.values())
    initial_damaged = repaired_total + still_damaged

    return {
        "obstructions": obstructions,
        "undamaged_total": undamaged_total,
        "initial_damaged": initial_damaged,
        "repaired_total": repaired_total,
        "still_damaged": still_damaged,
        "undamaged_counts": undamaged_counts,
        "repaired_counts": repaired_counts,
        "shape_times": shape_times,
        "total_print_time": sum(shape_times.values()),
    }


def repair_soft_serve_mainboard(raw_sketch: str) -> dict:
    grid = [line.strip() for line in raw_sketch.strip().splitlines() if line.strip()]
    height = len(grid)
    width = len(grid[0]) if height else 0

    cell_id, cell_coords, cell_edges, edge_endpoints, edge_state = build_board_graph(grid)

    run_local_propagation(cell_edges, edge_endpoints, edge_state)
    local_board = reconstruct_board(grid, cell_id, cell_edges, edge_state)
    local_metrics = calculate_print_metrics(grid, local_board)

    run_global_deduction(cell_coords, cell_edges, edge_endpoints, edge_state)
    part1_board = reconstruct_board(grid, cell_id, cell_edges, edge_state)
    part1_metrics = calculate_print_metrics(grid, part1_board)

    solver = SingleLoopSolver(cell_edges, edge_endpoints)
    initial_known = [
        (eid, state) for eid, state in enumerate(edge_state) if state != UNKNOWN
    ]
    assert solver.propagate(initial_known)

    while solver.remaining_unknown > 0:
        probe_state = list(solver.edge_state)
        run_global_deduction(cell_coords, cell_edges, edge_endpoints, probe_state)
        extra_forced = [
            (eid, probe_state[eid])
            for eid in range(len(probe_state))
            if solver.edge_state[eid] == UNKNOWN and probe_state[eid] != UNKNOWN
        ]
        if not extra_forced:
            break
        assert solver.propagate(extra_forced)

    loop_prop_board = reconstruct_board(grid, cell_id, cell_edges, solver.edge_state)
    loop_prop_metrics = calculate_print_metrics(grid, loop_prop_board)

    branches, backtracks = solver.solve_backtrack()
    part2_board = reconstruct_board(grid, cell_id, cell_edges, solver.edge_state)
    loop_length = verify_single_closed_loop(grid, part2_board)
    part2_metrics = calculate_print_metrics(grid, part2_board)

    return {
        "dimensions": (height, width),
        "local_metrics": local_metrics,
        "part1_metrics": part1_metrics,
        "part1_global_extra": part1_metrics["repaired_total"] - local_metrics["repaired_total"],
        "loop_prop_repaired": loop_prop_metrics["repaired_total"] - part1_metrics["repaired_total"],
        "search_repaired": part2_metrics["repaired_total"] - loop_prop_metrics["repaired_total"],
        "search_branches": branches,
        "search_backtracks": backtracks,
        "loop_length": loop_length,
        "part2_metrics": part2_metrics,
    }


def print_parlor_report(report: dict) -> None:
    height, width = report["dimensions"]
    local = report["local_metrics"]
    p1 = report["part1_metrics"]
    p2 = report["part2_metrics"]
    p1_pct = 100.0 * p1["repaired_total"] / p1["initial_damaged"] if p1["initial_damaged"] else 100.0

    print("=== Peaceful Parlor: Soft-Serve Machine Mainboard PCB Repair ===")
    print(f"Mainboard Footprint:            {height} rows x {width} columns ({height * width} tiles)")
    print(f"Obstructions (#):               {p1['obstructions']}")
    print(f"Undamaged Original Traces:      {p1['undamaged_total']}")
    print(f"Damaged Traces Sketched (.):    {p1['initial_damaged']}\n")

    print("=== Part 1: Single-Side Scan (Partial Mainboard Deduction) ===")
    print(f"  Repaired by Direct Rules:     {local['repaired_total']}")
    print(f"  Repaired by Global Flow/SCC: +{report['part1_global_extra']}")
    print(
        f"  Part 1 Damaged Recovered:     {p1['repaired_total']} / "
        f"{p1['initial_damaged']} ({p1_pct:.2f}%)"
    )
    print(f"  Still-Ambiguous Traces (.):   {p1['still_damaged']}")
    if report["part1_global_extra"] > 0:
        print(f"  Direct-Rules-Only Print Time: {local['total_print_time']:,} microseconds")
    print(f"  Part 1 Mainboard Print Time:  {p1['total_print_time']:,} microseconds\n")

    print("=== Part 2: Full Single-Circuit Repair (Giant Closed Loop) ===")
    print(f"  Unlocked by Subtour Rules:   +{report['loop_prop_repaired']}")
    print(
        f"  Unlocked by Circuit Search:  +{report['search_repaired']} "
        f"(branches: {report['search_branches']}, backtracks: {report['search_backtracks']})"
    )
    print(f"  Total Damaged Recovered:      {p2['repaired_total']} / {p2['initial_damaged']} (100.00%)")
    print(f"  Verified Single-Loop Length:  {report['loop_length']} connected traces\n")

    print("--- Replacement PCB Trace Inventory (Orig / Part 1 / Part 2 Added / Total / Final Time) ---")
    for symbol, (label, base_time, _) in TILE_SPECS.items():
        orig = p2["undamaged_counts"][symbol]
        p1_deduced = p1["repaired_counts"][symbol]
        p2_added = p2["repaired_counts"][symbol] - p1_deduced
        total_tiles = orig + p2["repaired_counts"][symbol]
        subtotal = p2["shape_times"][symbol]
        print(
            f"  '{symbol}' {label:<22} ({base_time:>2} us) | "
            f"Orig: {orig:>4} | P1: {p1_deduced:>5} | P2+: {p2_added:>4} | "
            f"Total: {total_tiles:>5} | Time: {subtotal:>14,} us"
        )

    extra_time = p2["total_print_time"] - p1["total_print_time"]
    print("\n--- Final PCB Printer Estimate ---")
    print(f"Part 1 Partial Print Time:      {p1['total_print_time']:,} microseconds")
    print(f"Additional Circuit Print Time: +{extra_time:,} microseconds")
    print(f"Part 2 Full-Loop Print Time:    {p2['total_print_time']:,} microseconds")


if __name__ == "__main__":
    puzzle_input = Path("day9_input.txt").read_text(encoding="utf-8")
    parlor_report = repair_soft_serve_mainboard(puzzle_input)
    print_parlor_report(parlor_report)
