import itertools
import unittest
from scheduler import critical_edges, reduce_edges, schedule


def closure(n, edges):
    paths = set(edges)
    for v in range(n):
        paths |= {(u, w) for u, x in paths for y, w in paths if x == v == y}
    return paths


class TestScheduler(unittest.TestCase):
    def test_all_ordered_graphs(self):
        n = 5
        pairs = list(itertools.combinations(range(n), 2))
        for mask in range(1 << len(pairs)):
            edges = [e for i, e in enumerate(pairs) if mask & (1 << i)]
            reduced = reduce_edges(n, edges)
            paths = closure(n, edges)
            self.assertEqual(closure(n, reduced), paths)
            self.assertEqual(set(reduced), {(u,v) for u,v in edges if not any(
                (u,w) in paths and (w,v) in paths for w in range(n))})
            crit = critical_edges(n, reduced)
            # Independent exhaustive search over valid subsets of matched edges.
            options = []
            for k in range(n):
                for subset in itertools.combinations(reduced, k):
                    if len({u for u,v in subset}) == len({v for u,v in subset}) == k:
                        options.append((k, len(crit.intersection(subset))))
            target = max(options)
            for flag in (False, True):
                streams, waits = schedule(n, edges, flag)
                self.assertTrue(all(streams[u] != streams[v] or (u,v) in paths for u,v in pairs))
                self.assertEqual(len(reduced)-len(waits), target[0])
                if flag:
                    self.assertEqual(len(crit.difference(waits)), target[1])


if __name__ == '__main__':
    unittest.main()
