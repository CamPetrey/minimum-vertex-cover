"""Polynomial-time lower bound for Minimum Vertex Cover."""

# STUDENT IMPLEMENTATION FILE — Checkpoint 2

from collections import deque

from course.common.graph import Graph


# Edmonds' blossom algorithm for maximum matching.
def lower_bound(graph: Graph) -> int:
    """Return a valid polynomial-time lower bound on the optimum cover size."""

    num_vertices = graph.num_vertices

    # Each edge goes in both neighbor lists because the graph is undirected.
    neighbors = [[] for _ in range(num_vertices)]
    for u, v in graph.edges:
        neighbors[u].append(v)
        neighbors[v].append(u)

    # matched_to[v] is v's partner. -1 means v is free.
    matched_to = [-1] * num_vertices

    def find_and_flip_path(start):
        # Start a fresh search from one free vertex.
        path_parent = [-1] * num_vertices
        group_base = list(range(num_vertices))
        can_expand = [False] * num_vertices
        can_expand[start] = True
        queue = deque([start])

        def find_shared_base(first, second):
            # Save the group bases on the first route back to start.
            first_route = set()
            while True:
                first = group_base[first]
                first_route.add(first)
                if matched_to[first] == -1:
                    break
                first = path_parent[matched_to[first]]

            # Walk the second route until it meets the first.
            while group_base[second] not in first_route:
                second = path_parent[matched_to[group_base[second]]]
            return group_base[second]

        def mark_blossom_side(vertex, next_on_path, shared_base, cycle_bases):
            # Walk one side of the odd cycle back to its shared base.
            while group_base[vertex] != shared_base:
                partner = matched_to[vertex]
                cycle_bases.add(group_base[vertex])
                cycle_bases.add(group_base[partner])

                # Record the route the flip can take through this cycle.
                path_parent[vertex] = next_on_path
                next_on_path = partner
                vertex = path_parent[partner]

        while queue:
            current = queue.popleft()
            for neighbor in neighbors[current]:
                # Skip edges inside a contracted group and the current pair.
                if group_base[current] == group_base[neighbor]:
                    continue
                if matched_to[current] == neighbor:
                    continue

                if can_expand[neighbor]:
                    # This edge closes a blossom in the search tree.
                    shared_base = find_shared_base(current, neighbor)
                    cycle_bases = set()
                    mark_blossom_side(current, neighbor, shared_base, cycle_bases)
                    mark_blossom_side(neighbor, current, shared_base, cycle_bases)

                    # Give the cycle one base and queue any newly usable vertices.
                    for vertex in range(num_vertices):
                        if group_base[vertex] in cycle_bases:
                            group_base[vertex] = shared_base
                            if not can_expand[vertex]:
                                can_expand[vertex] = True
                                queue.append(vertex)
                    continue

                # Skip a neighbor that already has a route back to start.
                if path_parent[neighbor] != -1:
                    continue

                path_parent[neighbor] = current
                partner = matched_to[neighbor]
                if partner != -1:
                    # Follow the matched edge before looking for another edge.
                    can_expand[partner] = True
                    queue.append(partner)
                    continue

                # We reached a free vertex. Replace pairs back toward start.
                endpoint = neighbor
                while endpoint != -1:
                    new_partner = path_parent[endpoint]
                    old_partner = matched_to[new_partner]
                    matched_to[new_partner] = endpoint
                    matched_to[endpoint] = new_partner
                    endpoint = old_partner

                return True

        # This search found no path that adds a pair.
        return False

    matching_size = 0
    for vertex in range(num_vertices):
        if matched_to[vertex] == -1 and find_and_flip_path(vertex):
            matching_size += 1

    # Each matched edge needs a different vertex in any cover.
    return matching_size
