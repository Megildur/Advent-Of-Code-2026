from array import array
from collections import deque
import math
from pathlib import Path

CRYSTAL = "#"
PATH_TILE = "."
ROBOT = "@"
SHELTER = "S"
UNREACHABLE = 10**12
UNREACHABLE_U16 = 65535
UNREACHABLE_U32 = 0xFFFFFFFF

DIRECTIONS = (
    ("U", -1, 0),
    ("D", 1, 0),
    ("L", 0, -1),
    ("R", 0, 1),
)
DIR_DELTAS = {label: (dr, dc) for label, dr, dc in DIRECTIONS}


def parse_ice_regions(raw_map: str) -> list[list[str]]:
    regions: list[list[str]] = []
    current: list[str] = []
    for line in raw_map.splitlines():
        stripped = line.strip()
        if stripped:
            current.append(stripped)
        elif current:
            regions.append(current)
            current = []
    if current:
        regions.append(current)
    return regions


def bfs_distances(grid: list[str], start: tuple[int, int]) -> dict[tuple[int, int], int]:
    height = len(grid)
    width = len(grid[0])
    distances = {start: 0}
    queue = deque([start])

    while queue:
        r, c = queue.popleft()
        next_dist = distances[(r, c)] + 1
        for nr, nc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            if (
                0 <= nr < height
                and 0 <= nc < width
                and grid[nr][nc] != CRYSTAL
                and (nr, nc) not in distances
            ):
                distances[(nr, nc)] = next_dist
                queue.append((nr, nc))

    return distances


def min_cost_assignment(cost_matrix: list[list[int]]) -> tuple[int, list[int]]:
    n = len(cost_matrix)
    m = len(cost_matrix[0]) if n else 0
    u = [0] * (n + 1)
    v = [0] * (m + 1)
    p = [0] * (m + 1)
    way = [0] * (m + 1)
    inf = 10**18

    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [inf] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = inf
            j1 = 0
            row_cost = cost_matrix[i0 - 1]
            for j in range(1, m + 1):
                if not used[j]:
                    cur = row_cost[j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break

    assignment = [-1] * n
    for j in range(1, m + 1):
        if p[j] != 0:
            assignment[p[j] - 1] = j - 1

    total_cost = sum(cost_matrix[i][assignment[i]] for i in range(n))
    return total_cost, assignment


def verify_evacuation_schedule(
    grid: list[str],
    robots: list[tuple[int, int]],
    shelters: list[tuple[int, int]],
    shelter_dists: list[dict[tuple[int, int], int]],
    assignment: list[int],
    expected_moves: int,
) -> int:
    height = len(grid)
    width = len(grid[0])
    positions = list(robots)
    targets = list(assignment)
    occupant = {pos: idx for idx, pos in enumerate(positions)}
    moves = 0

    while True:
        unsettled = next(
            (i for i, pos in enumerate(positions) if pos != shelters[targets[i]]),
            None,
        )
        if unsettled is None:
            break

        while shelters[targets[unsettled]] in occupant:
            blocker = occupant[shelters[targets[unsettled]]]
            targets[unsettled], targets[blocker] = targets[blocker], targets[unsettled]
            if positions[unsettled] == shelters[targets[unsettled]]:
                break

        if positions[unsettled] == shelters[targets[unsettled]]:
            continue

        goal_idx = targets[unsettled]
        goal_pos = shelters[goal_idx]
        dist_map = shelter_dists[goal_idx]

        path = [positions[unsettled]]
        curr = positions[unsettled]
        while curr != goal_pos:
            r, c = curr
            curr_d = dist_map[curr]
            nxt = next(
                (nr, nc)
                for nr, nc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))
                if 0 <= nr < height
                and 0 <= nc < width
                and grid[nr][nc] != CRYSTAL
                and dist_map.get((nr, nc)) == curr_d - 1
            )
            path.append(nxt)
            curr = nxt

        last_occ_step = max(
            step for step, cell in enumerate(path) if cell in occupant
        )
        mover_pos = path[last_occ_step]
        dest_pos = path[last_occ_step + 1]
        assert dest_pos not in occupant

        mover = occupant.pop(mover_pos)
        positions[mover] = dest_pos
        occupant[dest_pos] = mover
        moves += 1

        if mover != unsettled:
            targets[unsettled], targets[mover] = targets[mover], targets[unsettled]

    shelter_set = set(shelters)
    assert moves == expected_moves
    assert len(set(positions)) == len(robots)
    assert all(pos in shelter_set for pos in positions)
    return moves


def extract_isolated_rooms(
    grid: list[str],
    robots: list[tuple[int, int]],
    shelters: list[tuple[int, int]],
) -> list[dict]:
    height = len(grid)
    width = len(grid[0])
    robot_set = set(robots)
    shelter_set = set(shelters)
    unique_by_sig: dict[tuple, dict] = {}
    unique_rooms: list[dict] = []

    for start in robots:
        cells = [start]
        cell_index = {start: 0}
        queue = deque([start])

        while queue:
            r, c = queue.popleft()
            for _, dr, dc in DIRECTIONS:
                nr, nc = r + dr, c + dc
                if (
                    0 <= nr < height
                    and 0 <= nc < width
                    and grid[nr][nc] != CRYSTAL
                    and (nr, nc) not in cell_index
                ):
                    cell_index[(nr, nc)] = len(cells)
                    cells.append((nr, nc))
                    queue.append((nr, nc))

        room_robots = [pos for pos in cells if pos in robot_set]
        room_shelters = [pos for pos in cells if pos in shelter_set]
        assert len(room_robots) == 1 and len(room_shelters) == 1

        n = len(cells)
        goal = cell_index[room_shelters[0]]
        fwd = [[0, 0, 0, 0] for _ in range(n)]
        rev = [[[] for _ in range(4)] for _ in range(n)]

        for u, (r, c) in enumerate(cells):
            for d, (_, dr, dc) in enumerate(DIRECTIONS):
                nr, nc = r + dr, c + dc
                v = cell_index.get((nr, nc), u)
                fwd[u][d] = v
                rev[v][d].append(u)

        h1 = array("H", [UNREACHABLE_U16]) * n
        h1[goal] = 0
        dist_q = deque([goal])
        while dist_q:
            v = dist_q.popleft()
            nd = h1[v] + 1
            for d in range(4):
                for u in rev[v][d]:
                    if h1[u] == UNREACHABLE_U16:
                        h1[u] = nd
                        dist_q.append(u)

        signature = (n, goal, tuple(tuple(row) for row in fwd))
        if signature in unique_by_sig:
            unique_by_sig[signature]["copies"] += 1
        else:
            room = {
                "n": n,
                "goal": goal,
                "fwd": fwd,
                "rev": rev,
                "h1": h1,
                "copies": 1,
            }
            unique_by_sig[signature] = room
            unique_rooms.append(room)

    return unique_rooms


def build_pdb_2(r0: dict, r1: dict) -> array:
    n0, n1 = r0["n"], r1["n"]
    dist = array("H", [UNREACHABLE_U16]) * (n0 * n1)
    goal = r0["goal"] * n1 + r1["goal"]
    dist[goal] = 0
    queue = deque([goal])
    rev0, rev1 = r0["rev"], r1["rev"]

    while queue:
        state = queue.popleft()
        nd = dist[state] + 1
        v0, v1 = divmod(state, n1)
        r0_v = rev0[v0]
        r1_v = rev1[v1]
        for d in range(4):
            p0 = r0_v[d]
            if not p0:
                continue
            p1 = r1_v[d]
            if not p1:
                continue
            for u0 in p0:
                base = u0 * n1
                for u1 in p1:
                    ns = base + u1
                    if dist[ns] == UNREACHABLE_U16:
                        dist[ns] = nd
                        queue.append(ns)

    return dist


def build_pdb_3(r0: dict, r1: dict, r2: dict) -> array:
    n0, n1, n2 = r0["n"], r1["n"], r2["n"]
    n12 = n1 * n2
    dist = array("H", [UNREACHABLE_U16]) * (n0 * n12)
    goal = (r0["goal"] * n1 + r1["goal"]) * n2 + r2["goal"]
    dist[goal] = 0
    queue = deque([goal])
    rev0, rev1, rev2 = r0["rev"], r1["rev"], r2["rev"]

    while queue:
        state = queue.popleft()
        nd = dist[state] + 1
        v0, rem = divmod(state, n12)
        v1, v2 = divmod(rem, n2)
        r0_v = rev0[v0]
        r1_v = rev1[v1]
        r2_v = rev2[v2]
        for d in range(4):
            p0 = r0_v[d]
            if not p0:
                continue
            p1 = r1_v[d]
            if not p1:
                continue
            p2 = r2_v[d]
            if not p2:
                continue
            for u0 in p0:
                b0 = u0 * n1
                for u1 in p1:
                    b1 = (b0 + u1) * n2
                    for u2 in p2:
                        ns = b1 + u2
                        if dist[ns] == UNREACHABLE_U16:
                            dist[ns] = nd
                            queue.append(ns)

    return dist


def build_pdb_4(r0: dict, r1: dict, r2: dict, r3: dict) -> array:
    n0, n1, n2, n3 = r0["n"], r1["n"], r2["n"], r3["n"]
    n23 = n2 * n3
    n123 = n1 * n23
    dist = array("H", [UNREACHABLE_U16]) * (n0 * n123)
    goal = ((r0["goal"] * n1 + r1["goal"]) * n2 + r2["goal"]) * n3 + r3["goal"]
    dist[goal] = 0
    queue = deque([goal])
    rev0, rev1, rev2, rev3 = r0["rev"], r1["rev"], r2["rev"], r3["rev"]

    while queue:
        state = queue.popleft()
        nd = dist[state] + 1
        v0, rem = divmod(state, n123)
        v1, rem = divmod(rem, n23)
        v2, v3 = divmod(rem, n3)
        r0_v = rev0[v0]
        r1_v = rev1[v1]
        r2_v = rev2[v2]
        r3_v = rev3[v3]
        for d in range(4):
            p0 = r0_v[d]
            if not p0:
                continue
            p1 = r1_v[d]
            if not p1:
                continue
            p2 = r2_v[d]
            if not p2:
                continue
            p3 = r3_v[d]
            if not p3:
                continue
            for u0 in p0:
                b0 = u0 * n1
                for u1 in p1:
                    b1 = (b0 + u1) * n2
                    for u2 in p2:
                        b2 = (b1 + u2) * n3
                        for u3 in p3:
                            ns = b2 + u3
                            if dist[ns] == UNREACHABLE_U16:
                                dist[ns] = nd
                                queue.append(ns)

    return dist


def extract_sequence_from_exact_pdb(
    rooms: list[dict],
    key: tuple[int, ...],
    table: array,
) -> str:
    m = len(key)
    ns = [rooms[i]["n"] for i in key]
    fwds = [rooms[i]["fwd"] for i in range(len(rooms))]
    h1s = [rooms[i]["h1"] for i in range(len(rooms))]
    all_pos = [0] * len(rooms)
    sequence: list[str] = []

    def encode(positions: list[int]) -> int:
        idx = positions[key[0]]
        for t in range(1, m):
            idx = idx * ns[t] + positions[key[t]]
        return idx

    while True:
        cur_d = table[encode(all_pos)]
        assert cur_d < UNREACHABLE_U16
        if cur_d == 0:
            break
        best_d = -1
        best_tie = (UNREACHABLE, UNREACHABLE)
        for d in range(4):
            next_all = [fwds[i][all_pos[i]][d] for i in range(len(rooms))]
            if table[encode(next_all)] == cur_d - 1:
                max_h = 0
                sum_h = 0
                for i in range(len(rooms)):
                    hi = h1s[i][next_all[i]]
                    sum_h += hi
                    if hi > max_h:
                        max_h = hi
                tie = (max_h, sum_h)
                if tie < best_tie:
                    best_tie = tie
                    best_d = d
        assert best_d != -1
        sequence.append(DIRECTIONS[best_d][0])
        all_pos = [fwds[i][all_pos[i]][best_d] for i in range(len(rooms))]

    return "".join(sequence)


def solve_two_rooms_astar(r0: dict, r1: dict) -> tuple[str, int]:
    n0, n1 = r0["n"], r1["n"]
    total = n0 * n1
    fwd0, fwd1 = r0["fwd"], r1["fwd"]
    h1_0, h1_1 = r0["h1"], r1["h1"]
    goal_state = r0["goal"] * n1 + r1["goal"]

    g_arr = array("I", [UNREACHABLE_U32]) * total
    parent_state = array("I", [UNREACHABLE_U32]) * total
    parent_dir = bytearray(total)

    h0 = h1_0[0] if h1_0[0] >= h1_1[0] else h1_1[0]
    g_arr[0] = 0
    buckets: dict[int, list[int]] = {h0: [0]}
    cur_f = h0
    expanded = 0

    while True:
        bucket = buckets.get(cur_f)
        while not bucket:
            cur_f += 1
            bucket = buckets.get(cur_f)
        s = bucket.pop()
        g = g_arr[s]
        if s == goal_state:
            if g == cur_f:
                break
            continue
        u0, u1 = divmod(s, n1)
        hs = h1_0[u0]
        if h1_1[u1] > hs:
            hs = h1_1[u1]
        if g + hs != cur_f:
            continue
        expanded += 1
        ng = g + 1
        f0 = fwd0[u0]
        f1 = fwd1[u1]
        for d in range(4):
            nu0 = f0[d]
            nu1 = f1[d]
            ns = nu0 * n1 + nu1
            if ns == s or ng >= g_arr[ns]:
                continue
            g_arr[ns] = ng
            parent_state[ns] = s
            parent_dir[ns] = d
            nh = h1_0[nu0]
            if h1_1[nu1] > nh:
                nh = h1_1[nu1]
            nf = ng + nh
            target = buckets.get(nf)
            if target is None:
                buckets[nf] = [ns]
            else:
                target.append(ns)

    moves: list[str] = []
    curr = goal_state
    while curr != 0:
        moves.append(DIRECTIONS[parent_dir[curr]][0])
        curr = parent_state[curr]
    moves.reverse()
    return "".join(moves), expanded


def solve_subset_astar(
    rooms: list[dict],
    active: list[int],
    pdb2_specs: list[tuple[int, int, int, array]],
    pdb3_specs: list[tuple[int, int, int, int, int, array]],
    pdb4_specs: list[tuple[int, int, int, int, int, int, int, array]],
) -> tuple[str, int]:
    m = len(active)
    fwds = [rooms[i]["fwd"] for i in active]
    covered_single: set[int] = set()
    for a, b, c, d, *_ in pdb4_specs:
        covered_single.update((a, b, c, d))
    for a, b, c, *_ in pdb3_specs:
        covered_single.update((a, b, c))
    for a, b, *_ in pdb2_specs:
        covered_single.update((a, b))
    pdb1_specs = [
        (idx, rooms[active[idx]]["h1"])
        for idx in range(m)
        if idx not in covered_single
    ]

    start_state = tuple(0 for _ in range(m))
    goal_state = tuple(rooms[i]["goal"] for i in active)

    def eval_h(state: tuple[int, ...]) -> int:
        best = 0
        for a, b, c, d, nb, nc, nd, tbl in pdb4_specs:
            val = tbl[((state[a] * nb + state[b]) * nc + state[c]) * nd + state[d]]
            if val > best:
                best = val
        for a, b, c, nb, nc, tbl in pdb3_specs:
            val = tbl[(state[a] * nb + state[b]) * nc + state[c]]
            if val > best:
                best = val
        for a, b, nb, tbl in pdb2_specs:
            val = tbl[state[a] * nb + state[b]]
            if val > best:
                best = val
        for a, tbl in pdb1_specs:
            val = tbl[state[a]]
            if val > best:
                best = val
        return best

    h0 = eval_h(start_state)
    assert h0 < UNREACHABLE_U16
    g_score: dict[tuple[int, ...], int] = {start_state: 0}
    parent: dict[tuple[int, ...], tuple[tuple[int, ...], int]] = {}
    buckets: dict[int, list[tuple[tuple[int, ...], int]]] = {h0: [(start_state, 0)]}
    cur_f = h0
    expanded = 0

    while True:
        bucket = buckets.get(cur_f)
        while not bucket:
            cur_f += 1
            bucket = buckets.get(cur_f)
        state, g = bucket.pop()
        if g != g_score[state]:
            continue
        if state == goal_state:
            break
        expanded += 1
        ng = g + 1
        for d in range(4):
            next_state = tuple(fwds[i][state[i]][d] for i in range(m))
            if next_state == state:
                continue
            prev_g = g_score.get(next_state)
            if prev_g is not None and ng >= prev_g:
                continue
            nh = eval_h(next_state)
            if nh >= UNREACHABLE_U16:
                continue
            g_score[next_state] = ng
            parent[next_state] = (state, d)
            nf = ng + nh
            target = buckets.get(nf)
            if target is None:
                buckets[nf] = [(next_state, ng)]
            else:
                target.append((next_state, ng))

    moves: list[str] = []
    curr = goal_state
    while curr != start_state:
        prev_state, d = parent[curr]
        moves.append(DIRECTIONS[d][0])
        curr = prev_state
    moves.reverse()
    return "".join(moves), expanded


def simulate_rooms(rooms: list[dict], sequence: str) -> list[int]:
    dir_index = {label: idx for idx, (label, _, _) in enumerate(DIRECTIONS)}
    pos = [0] * len(rooms)
    for ch in sequence:
        d = dir_index[ch]
        for i, room in enumerate(rooms):
            pos[i] = room["fwd"][pos[i]][d]
    return pos


def verify_broadcast_sequence(
    grid: list[str],
    robots: list[tuple[int, int]],
    shelters: list[tuple[int, int]],
    sequence: str,
) -> dict:
    height = len(grid)
    width = len(grid[0])
    shelter_set = set(shelters)
    positions = list(robots)
    entered_early = [pos in shelter_set for pos in positions]
    shelter_exits = 0

    for ch in sequence:
        dr, dc = DIR_DELTAS[ch]
        next_positions: list[tuple[int, int]] = []
        for idx, (r, c) in enumerate(positions):
            nr, nc = r + dr, c + dc
            if 0 <= nr < height and 0 <= nc < width and grid[nr][nc] != CRYSTAL:
                nxt = (nr, nc)
            else:
                nxt = (r, c)
            if (r, c) in shelter_set and nxt != (r, c):
                shelter_exits += 1
            if nxt in shelter_set:
                entered_early[idx] = True
            next_positions.append(nxt)
        assert len(set(next_positions)) == len(robots)
        positions = next_positions

    assert all(pos in shelter_set for pos in positions)
    assert len(set(positions)) == len(robots)
    return {
        "length": len(sequence),
        "shelter_exits": shelter_exits,
    }


def solve_broadcast_region(
    grid: list[str],
    robots: list[tuple[int, int]],
    shelters: list[tuple[int, int]],
) -> dict:
    rooms = extract_isolated_rooms(grid, robots, shelters)
    k = len(rooms)

    if k == 1:
        seq = extract_sequence_from_exact_pdb(rooms, (0,), rooms[0]["h1"])
        verified = verify_broadcast_sequence(grid, robots, shelters, seq)
        return {
            "unique_rooms": 1,
            "active_used": 1,
            "expanded": 0,
            "sequence": seq,
            "min_instructions": verified["length"],
            "shelter_exits": verified["shelter_exits"],
        }

    if k == 2:
        seq, expanded = solve_two_rooms_astar(rooms[0], rooms[1])
        verified = verify_broadcast_sequence(grid, robots, shelters, seq)
        return {
            "unique_rooms": 2,
            "active_used": 2,
            "expanded": expanded,
            "sequence": seq,
            "min_instructions": verified["length"],
            "shelter_exits": verified["shelter_exits"],
        }

    pdb2_cache: dict[tuple[int, int], array] = {}
    for i in range(k):
        for j in range(i + 1, k):
            if rooms[i]["n"] * rooms[j]["n"] <= 50_000:
                pdb2_cache[(i, j)] = build_pdb_2(rooms[i], rooms[j])

    pdb3_cache: dict[tuple[int, int, int], array] = {}
    pdb4_cache: dict[tuple[int, int, int, int], array] = {}

    def get_pair_start_dist(i: int, j: int) -> int:
        key = (i, j) if i < j else (j, i)
        tbl = pdb2_cache.get(key)
        if tbl is not None:
            return tbl[0]
        return max(rooms[i]["h1"][0], rooms[j]["h1"][0])

    hardest_pair = max(
        ((i, j) for i in range(k) for j in range(i + 1, k)),
        key=lambda pair: get_pair_start_dist(pair[0], pair[1]),
    )
    active = [hardest_pair[0], hardest_pair[1]]
    total_expanded = 0

    while True:
        active_sorted = tuple(sorted(active))
        m = len(active_sorted)
        max_n = max(rooms[i]["n"] for i in active_sorted)

        if m == 2 and active_sorted in pdb2_cache:
            seq = extract_sequence_from_exact_pdb(
                rooms,
                active_sorted,
                pdb2_cache[active_sorted],
            )
        elif m == 3 and math.prod(rooms[i]["n"] for i in active_sorted) <= 40_000:
            if active_sorted not in pdb3_cache:
                pdb3_cache[active_sorted] = build_pdb_3(
                    rooms[active_sorted[0]],
                    rooms[active_sorted[1]],
                    rooms[active_sorted[2]],
                )
            seq = extract_sequence_from_exact_pdb(
                rooms,
                active_sorted,
                pdb3_cache[active_sorted],
            )
        elif m == 4 and math.prod(rooms[i]["n"] for i in active_sorted) <= 95_000:
            if active_sorted not in pdb4_cache:
                pdb4_cache[active_sorted] = build_pdb_4(
                    rooms[active_sorted[0]],
                    rooms[active_sorted[1]],
                    rooms[active_sorted[2]],
                    rooms[active_sorted[3]],
                )
            seq = extract_sequence_from_exact_pdb(
                rooms,
                active_sorted,
                pdb4_cache[active_sorted],
            )
        else:
            local_of = {room_idx: pos for pos, room_idx in enumerate(active_sorted)}
            selected_4: list[tuple[int, int, int, int]] = []
            selected_3: list[tuple[int, int, int]] = []

            if m >= 5 and max_n**4 <= 95_000:
                ranked = sorted(
                    active_sorted,
                    key=lambda r: (
                        max(get_pair_start_dist(r, o) for o in active_sorted if o != r),
                        rooms[r]["h1"][0],
                    ),
                    reverse=True,
                )
                cand_4: list[tuple[int, int, int, int]] = []
                for start_i in range(0, m, 4):
                    chunk = list(ranked[start_i : start_i + 4])
                    for filler in ranked:
                        if len(chunk) == 4:
                            break
                        if filler not in chunk:
                            chunk.append(filler)
                    cand_4.append(tuple(sorted(chunk)))

                newest = active[-1]
                newest_partners = sorted(
                    (o for o in active_sorted if o != newest),
                    key=lambda o: get_pair_start_dist(newest, o),
                    reverse=True,
                )
                cand_4.append(tuple(sorted([newest, *newest_partners[:3]])))

                seen_4: set[tuple[int, int, int, int]] = set()
                for key4 in cand_4:
                    if key4 not in seen_4:
                        seen_4.add(key4)
                        if key4 not in pdb4_cache:
                            pdb4_cache[key4] = build_pdb_4(
                                rooms[key4[0]],
                                rooms[key4[1]],
                                rooms[key4[2]],
                                rooms[key4[3]],
                            )
                        selected_4.append(key4)
            elif m >= 4 and max_n**3 <= 40_000:
                all_triples = [
                    (active_sorted[a], active_sorted[b], active_sorted[c])
                    for a in range(m)
                    for b in range(a + 1, m)
                    for c in range(b + 1, m)
                ]
                all_triples.sort(
                    key=lambda tri: max(
                        get_pair_start_dist(tri[0], tri[1]),
                        get_pair_start_dist(tri[0], tri[2]),
                        get_pair_start_dist(tri[1], tri[2]),
                    ),
                    reverse=True,
                )
                for key3 in all_triples[:6]:
                    if key3 not in pdb3_cache:
                        pdb3_cache[key3] = build_pdb_3(
                            rooms[key3[0]],
                            rooms[key3[1]],
                            rooms[key3[2]],
                        )
                    selected_3.append(key3)

            covered_pairs: set[tuple[int, int]] = set()
            for key4 in selected_4:
                for i in range(4):
                    for j in range(i + 1, 4):
                        covered_pairs.add((key4[i], key4[j]))
            for key3 in selected_3:
                for i in range(3):
                    for j in range(i + 1, 3):
                        covered_pairs.add((key3[i], key3[j]))

            pdb4_specs = [
                (
                    local_of[k4[0]],
                    local_of[k4[1]],
                    local_of[k4[2]],
                    local_of[k4[3]],
                    rooms[k4[1]]["n"],
                    rooms[k4[2]]["n"],
                    rooms[k4[3]]["n"],
                    pdb4_cache[k4],
                )
                for k4 in selected_4
            ]
            pdb3_specs = [
                (
                    local_of[k3[0]],
                    local_of[k3[1]],
                    local_of[k3[2]],
                    rooms[k3[1]]["n"],
                    rooms[k3[2]]["n"],
                    pdb3_cache[k3],
                )
                for k3 in selected_3
            ]
            pdb2_specs = [
                (
                    local_of[active_sorted[a]],
                    local_of[active_sorted[b]],
                    rooms[active_sorted[b]]["n"],
                    pdb2_cache[(active_sorted[a], active_sorted[b])],
                )
                for a in range(m)
                for b in range(a + 1, m)
                if (active_sorted[a], active_sorted[b]) in pdb2_cache
                and (active_sorted[a], active_sorted[b]) not in covered_pairs
            ]

            seq, expanded = solve_subset_astar(
                rooms,
                list(active_sorted),
                pdb2_specs,
                pdb3_specs,
                pdb4_specs,
            )
            total_expanded += expanded

        final_positions = simulate_rooms(rooms, seq)
        failed = [
            i for i in range(k) if final_positions[i] != rooms[i]["goal"]
        ]
        if not failed:
            break

        next_room = max(
            failed,
            key=lambda r: (
                rooms[r]["h1"][final_positions[r]],
                max(get_pair_start_dist(r, a) for a in active),
            ),
        )
        active.append(next_room)

    verified = verify_broadcast_sequence(grid, robots, shelters, seq)
    return {
        "unique_rooms": k,
        "active_used": len(active),
        "expanded": total_expanded,
        "sequence": seq,
        "min_instructions": verified["length"],
        "shelter_exits": verified["shelter_exits"],
    }


def evacuate_region(region_id: int, grid: list[str]) -> dict:
    height = len(grid)
    width = len(grid[0])
    robots: list[tuple[int, int]] = []
    shelters: list[tuple[int, int]] = []
    crystals = 0
    paths = 0

    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            if ch == ROBOT:
                robots.append((r, c))
                paths += 1
            elif ch == SHELTER:
                shelters.append((r, c))
            elif ch == CRYSTAL:
                crystals += 1
            elif ch == PATH_TILE:
                paths += 1

    shelter_dists = [bfs_distances(grid, shelter) for shelter in shelters]
    cost_matrix = [
        [shelter_dists[j].get(robot, UNREACHABLE) for j in range(len(shelters))]
        for robot in robots
    ]

    min_instructions, assignment = min_cost_assignment(cost_matrix)
    assert all(
        cost_matrix[i][assignment[i]] < UNREACHABLE for i in range(len(robots))
    )

    verified_moves = verify_evacuation_schedule(
        grid,
        robots,
        shelters,
        shelter_dists,
        assignment,
        min_instructions,
    )

    leg_lengths = [cost_matrix[i][assignment[i]] for i in range(len(robots))]
    broadcast = solve_broadcast_region(grid, robots, shelters)

    return {
        "region_id": region_id,
        "dimensions": (height, width),
        "crystals": crystals,
        "paths": paths,
        "robots": len(robots),
        "shelters": len(shelters),
        "shortest_leg": min(leg_lengths) if leg_lengths else 0,
        "longest_leg": max(leg_lengths) if leg_lengths else 0,
        "individual_instructions": verified_moves,
        "broadcast": broadcast,
    }


def plan_lakebed_evacuation(raw_map: str) -> dict:
    grids = parse_ice_regions(raw_map)
    regions = [
        evacuate_region(idx + 1, grid) for idx, grid in enumerate(grids)
    ]
    return {
        "regions": regions,
        "total_robots": sum(r["robots"] for r in regions),
        "total_shelters": sum(r["shelters"] for r in regions),
        "total_crystals": sum(r["crystals"] for r in regions),
        "sum_individual": sum(r["individual_instructions"] for r in regions),
        "product_individual": math.prod(r["individual_instructions"] for r in regions),
        "sum_broadcast": sum(r["broadcast"]["min_instructions"] for r in regions),
        "product_broadcast": math.prod(
            r["broadcast"]["min_instructions"] for r in regions
        ),
    }


def format_sequence_preview(sequence: str, limit: int = 36) -> str:
    if len(sequence) <= limit:
        return sequence
    return f"{sequence[:20]}...{sequence[-12:]}"


def print_lakebed_evacuation_log(report: dict) -> None:
    print("=== Icy Expanse: Time Crystal Harvesting Robot Evacuation ===")
    print(f"Isolated Lakebed Regions:       {len(report['regions'])}")
    print(f"Harvesting Robots Deployed (@): {report['total_robots']}")
    print(f"Shielded Shelters Ready (S):    {report['total_shelters']}")
    print(f"Time Crystal Tiles Avoided (#): {report['total_crystals']}\n")

    print("=== Part 1: Individual Robot Dispatch (Unicast Commands) ===")
    for region in report["regions"]:
        h, w = region["dimensions"]
        print(
            f"  Region {region['region_id']:>2} ({h:>2}x{w:<2}) | "
            f"Robots: {region['robots']:>2} | Shelters: {region['shelters']:>2} | "
            f"Route Span: {region['shortest_leg']:>3}..{region['longest_leg']:<3} | "
            f"Min Instructions: {region['individual_instructions']:>4}"
        )
    print(f"\n  Combined Unicast Instructions:   {report['sum_individual']:,}")
    print(f"  Part 1 Interference Product:     {report['product_individual']:,}\n")

    print("=== Part 2: Broadcast Mode Dispatch (Group-Wide Commands) ===")
    for region in report["regions"]:
        h, w = region["dimensions"]
        bc = region["broadcast"]
        delta = bc["min_instructions"] - region["individual_instructions"]
        print(
            f"  Region {region['region_id']:>2} ({h:>2}x{w:<2}) | "
            f"Unique Mazes: {bc['unique_rooms']:>2}/{region['robots']:<2} | "
            f"Active Synced: {bc['active_used']:>2} | "
            f"Shelter Exits: {bc['shelter_exits']:>2} | "
            f"Broadcast: {bc['min_instructions']:>4} ({delta:+d})"
        )
        print(f"    Command Stream: {format_sequence_preview(bc['sequence'])}")

    saved = report["sum_individual"] - report["sum_broadcast"]
    print("\n--- Final Signal Interference Comparison ---")
    print(f"Combined Broadcast Instructions:   {report['sum_broadcast']:,} ({-saved:+d} vs Part 1)")
    print(f"Part 1 Unicast Product:            {report['product_individual']:,}")
    print(f"Part 2 Broadcast Product:          {report['product_broadcast']:,}")


if __name__ == "__main__":
    puzzle_input = Path("day10_input.txt").read_text(encoding="utf-8")
    evacuation_report = plan_lakebed_evacuation(puzzle_input)
    print_lakebed_evacuation_log(evacuation_report)
