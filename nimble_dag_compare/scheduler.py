"""DAG-only stream scheduling. Vertex IDs 0..n-1 are in topological order."""
from collections import deque


def reduce_edges(n, edges):
    """Transitive reduction, retaining the original reachability relation."""
    children = [set() for _ in range(n)]
    for u, v in edges:
        if not 0 <= u < v < n:
            raise ValueError("number tasks in topological order")
        children[u].add(v)
    reach = [0] * n
    reduced = []
    for u in reversed(range(n)):
        for v in sorted(children[u]):
            if not reach[u] & (1 << v):
                reduced.append((u, v))
                reach[u] |= (1 << v) | reach[v]
    return sorted(reduced)


def critical_edges(n, edges):
    """Edges on at least one longest path, counting each vertex once."""
    depth, tail = [1] * n, [1] * n
    for u, v in edges:
        depth[v] = max(depth[v], depth[u] + 1)
    for u, v in reversed(edges):
        tail[u] = max(tail[u], tail[v] + 1)
    length = max(depth)
    return {(u, v) for u, v in edges if depth[u] + tail[v] == length}


def matching(n, edges, preferred):
    """Maximize cardinality, then the number of preferred edges.

    Unit capacities. Each augmenting path increases cardinality by one.
    Residual reverse arcs allow a previous choice to be revised.
    """
    source, sink = 2*n, 2*n + 1
    graph = [[] for _ in range(sink + 1)]

    def add(u, v, cost):
        a = [v, cost, 1, len(graph[v])]
        graph[u].append(a)
        graph[v].append([u, -cost, 0, len(graph[u])-1])
        return a

    for i in range(n):
        add(source, i, 0)
        add(i+n, sink, 0)
    arcs = {(u, v): add(u, n+v, -int((u, v) in preferred)) for u, v in edges}
    while True:
        dist = [float("inf")] * len(graph)
        prev = [None] * len(graph)
        dist[source] = 0
        queue, active = deque([source]), {source}
        while queue:
            u = queue.popleft()
            active.remove(u)
            for arc in graph[u]:
                v, cost, cap, _ = arc
                if cap and dist[u] + cost < dist[v]:
                    dist[v] = dist[u] + cost
                    prev[v] = (u, arc)
                    if v not in active:
                        queue.append(v)
                        active.add(v)
        if prev[sink] is None:
            return {e for e, arc in arcs.items() if not arc[2]}
        v = sink
        while v != source:
            u, arc = prev[v]
            arc[2] = 0
            graph[v][arc[3]][2] = 1
            v = u


def schedule(n, edges, prioritize=False):
    """Reimplement Nimble Alg. 1, optionally changing Step 3 only."""
    if n < 1:
        raise ValueError("empty graph")
    reduced = reduce_edges(n, edges)
    selected = matching(n, reduced, critical_edges(n, reduced) if prioritize else set())
    pred = {v: u for u, v in selected}
    stream = []
    count = 0
    for v in range(n):
        if v in pred:
            stream.append(stream[pred[v]])
        else:
            stream.append(count)
            count += 1
    waits = [(u, v) for u, v in reduced if stream[u] != stream[v]]
    return stream, waits


def fork_join(a, b):
    """Two independent chains with a shared source and sink."""
    end = a + b + 1
    edges = []
    for chain in (range(1, a+1), range(a+1, end)):
        path = [0, *chain, end]
        edges.extend(zip(path, path[1:]))
    return end+1, sorted(edges)


def plans():
    # The executor alone knows kernel cost. Branch indices follow the vertex IDs.
    for name, a, b, heavy in [('short_first', 2, 8, 0), ('long_first', 8, 2, 0),
                               ('balanced', 5, 5, 0), ('heavy_short', 2, 8, 1)]:
        n, edges = fork_join(a, b)
        critical = critical_edges(n, edges)
        for mode in ('nimble', 'critical'):
            streams, waits = schedule(n, edges, mode == 'critical')
            # Bind first branch to group 0 regardless of where the fork is placed.
            mapping = [int(s != streams[1]) for s in streams]
            assert len(set(streams)) == 2 and mapping[a+1] == 1
            assert all(x == 0 for x in mapping[1:a+1]) and all(mapping[a+1:-1])
            print(name, a, b, heavy, mode, len(waits), len(critical.intersection(waits)),
                  ''.join(map(str, mapping)))


if __name__ == '__main__':
    plans()
