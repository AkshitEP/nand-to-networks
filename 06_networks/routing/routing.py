"""
Routing Algorithms

Implementation of fundamental routing algorithms:
- Dijkstra's Algorithm (link-state routing)
- Bellman-Ford Algorithm (distance-vector routing)
- Link-State Routing Protocol
- Simplified BGP Path Selection

These algorithms determine the best paths for packets
through the network topology.
"""

from typing import List, Dict, Set, Optional, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
import heapq
from enum import Enum, auto


@dataclass
class Edge:
    """A weighted edge in the network graph."""
    src: str
    dst: str
    weight: float = 1.0
    
    def __repr__(self) -> str:
        return f"({self.src} -> {self.dst}, w={self.weight})"


class Graph:
    """
    Network topology represented as a weighted graph.
    
    Supports both directed and undirected edges.
    """
    
    def __init__(self, directed: bool = False):
        self.directed = directed
        self.nodes: Set[str] = set()
        self.edges: Dict[str, List[Edge]] = defaultdict(list)
        self.all_edges: List[Edge] = []
    
    def add_node(self, node: str) -> None:
        """Add a node to the graph."""
        self.nodes.add(node)
    
    def add_edge(self, src: str, dst: str, weight: float = 1.0) -> None:
        """Add an edge to the graph."""
        self.nodes.add(src)
        self.nodes.add(dst)
        
        edge = Edge(src, dst, weight)
        self.edges[src].append(edge)
        self.all_edges.append(edge)
        
        if not self.directed:
            reverse_edge = Edge(dst, src, weight)
            self.edges[dst].append(reverse_edge)
            self.all_edges.append(reverse_edge)
    
    def get_neighbors(self, node: str) -> List[Tuple[str, float]]:
        """Get neighbors and edge weights for a node."""
        return [(e.dst, e.weight) for e in self.edges[node]]
    
    def get_edge_weight(self, src: str, dst: str) -> Optional[float]:
        """Get weight of edge between src and dst."""
        for edge in self.edges[src]:
            if edge.dst == dst:
                return edge.weight
        return None


@dataclass
class RoutingEntry:
    """Entry in a routing table."""
    destination: str
    next_hop: str
    cost: float
    path: List[str] = field(default_factory=list)


class RoutingTable:
    """Routing table for a network node."""
    
    def __init__(self, node_id: str):
        self.node_id = node_id
        self.entries: Dict[str, RoutingEntry] = {}
    
    def add_entry(self, dest: str, next_hop: str, cost: float,
                  path: List[str] = None) -> None:
        """Add or update a routing entry."""
        self.entries[dest] = RoutingEntry(
            destination=dest,
            next_hop=next_hop,
            cost=cost,
            path=path or []
        )
    
    def get_next_hop(self, dest: str) -> Optional[str]:
        """Get next hop for destination."""
        if dest in self.entries:
            return self.entries[dest].next_hop
        return None
    
    def get_cost(self, dest: str) -> float:
        """Get cost to destination."""
        if dest in self.entries:
            return self.entries[dest].cost
        return float('inf')
    
    def __repr__(self) -> str:
        lines = [f"Routing Table for {self.node_id}:"]
        for dest, entry in sorted(self.entries.items()):
            lines.append(f"  {dest}: via {entry.next_hop}, cost={entry.cost}")
        return '\n'.join(lines)


def dijkstra(graph: Graph, source: str) -> Dict[str, Tuple[float, List[str]]]:
    """
    Dijkstra's Shortest Path Algorithm
    
    Finds shortest paths from source to all other nodes.
    
    Time complexity: O((V + E) log V) with binary heap
    
    Args:
        graph: The network graph
        source: Source node
    
    Returns:
        Dict mapping destination to (distance, path)
    """
    # Initialize distances
    distances: Dict[str, float] = {node: float('inf') for node in graph.nodes}
    distances[source] = 0
    
    # Track paths
    predecessors: Dict[str, Optional[str]] = {node: None for node in graph.nodes}
    
    # Priority queue: (distance, node)
    pq = [(0, source)]
    visited: Set[str] = set()
    
    while pq:
        current_dist, current = heapq.heappop(pq)
        
        if current in visited:
            continue
        
        visited.add(current)
        
        # Check all neighbors
        for neighbor, weight in graph.get_neighbors(current):
            if neighbor in visited:
                continue
            
            new_dist = current_dist + weight
            
            if new_dist < distances[neighbor]:
                distances[neighbor] = new_dist
                predecessors[neighbor] = current
                heapq.heappush(pq, (new_dist, neighbor))
    
    # Reconstruct paths
    results = {}
    for node in graph.nodes:
        if node == source:
            results[node] = (0, [source])
            continue
        
        if distances[node] == float('inf'):
            results[node] = (float('inf'), [])
            continue
        
        # Build path
        path = []
        current = node
        while current is not None:
            path.append(current)
            current = predecessors[current]
        path.reverse()
        
        results[node] = (distances[node], path)
    
    return results


def bellman_ford(graph: Graph, source: str) -> Tuple[Dict[str, float], Dict[str, str], bool]:
    """
    Bellman-Ford Algorithm
    
    Finds shortest paths from source, handles negative weights,
    and detects negative cycles.
    
    Time complexity: O(V * E)
    
    Args:
        graph: The network graph
        source: Source node
    
    Returns:
        Tuple of (distances, predecessors, has_negative_cycle)
    """
    # Initialize
    distances = {node: float('inf') for node in graph.nodes}
    distances[source] = 0
    predecessors = {node: None for node in graph.nodes}
    
    # Relax edges V-1 times
    for _ in range(len(graph.nodes) - 1):
        updated = False
        
        for edge in graph.all_edges:
            if distances[edge.src] + edge.weight < distances[edge.dst]:
                distances[edge.dst] = distances[edge.src] + edge.weight
                predecessors[edge.dst] = edge.src
                updated = True
        
        # Early termination if no updates
        if not updated:
            break
    
    # Check for negative cycles
    has_negative_cycle = False
    for edge in graph.all_edges:
        if distances[edge.src] + edge.weight < distances[edge.dst]:
            has_negative_cycle = True
            break
    
    return distances, predecessors, has_negative_cycle


class DistanceVectorRouting:
    """
    Distance Vector Routing Protocol
    
    Based on Bellman-Ford algorithm with distributed computation.
    Each node maintains a distance vector and exchanges with neighbors.
    
    Features:
    - Distributed computation
    - Count-to-infinity problem handling with poison reverse
    - Periodic updates
    """
    
    INFINITY = 16  # Maximum hop count (for RIP compatibility)
    
    def __init__(self, graph: Graph):
        self.graph = graph
        self.tables: Dict[str, Dict[str, Tuple[float, str]]] = {}
        self.initialize()
    
    def initialize(self) -> None:
        """Initialize distance vectors for all nodes."""
        for node in self.graph.nodes:
            self.tables[node] = {}
            
            # Distance to self is 0
            self.tables[node][node] = (0, node)
            
            # Direct neighbors
            for neighbor, weight in self.graph.get_neighbors(node):
                self.tables[node][neighbor] = (weight, neighbor)
    
    def update(self, node: str, neighbor: str, 
               neighbor_vector: Dict[str, float]) -> bool:
        """
        Update node's distance vector based on neighbor's information.
        
        Returns True if any update was made.
        """
        updated = False
        link_cost = self.graph.get_edge_weight(node, neighbor)
        
        if link_cost is None:
            return False
        
        for dest, dist in neighbor_vector.items():
            new_dist = link_cost + dist
            
            # Poison reverse: report infinity if route goes through neighbor
            if dest in self.tables[node]:
                current_dist, current_next = self.tables[node][dest]
                if current_next == neighbor:
                    continue  # Skip to avoid counting-to-infinity
            
            if new_dist < self.INFINITY:
                current = self.tables[node].get(dest, (float('inf'), None))
                if new_dist < current[0]:
                    self.tables[node][dest] = (new_dist, neighbor)
                    updated = True
        
        return updated
    
    def run_until_convergence(self, max_iterations: int = 100) -> int:
        """
        Run the protocol until convergence.
        
        Returns number of iterations taken.
        """
        for iteration in range(max_iterations):
            updated = False
            
            for node in self.graph.nodes:
                # Get distance vector to share
                vector = {dest: dist for dest, (dist, _) 
                         in self.tables[node].items()}
                
                # Share with each neighbor
                for neighbor, _ in self.graph.get_neighbors(node):
                    if self.update(neighbor, node, vector):
                        updated = True
            
            if not updated:
                return iteration + 1
        
        return max_iterations
    
    def get_routing_table(self, node: str) -> RoutingTable:
        """Get routing table for a node."""
        rt = RoutingTable(node)
        
        for dest, (cost, next_hop) in self.tables[node].items():
            rt.add_entry(dest, next_hop, cost)
        
        return rt


class LinkStateRouting:
    """
    Link-State Routing Protocol
    
    Based on Dijkstra's algorithm with flooding of link-state information.
    
    Features:
    - Complete topology knowledge at each node
    - Fast convergence
    - Loop-free routes
    - Used by OSPF, IS-IS
    """
    
    def __init__(self, graph: Graph):
        self.graph = graph
        self.routing_tables: Dict[str, RoutingTable] = {}
        self.compute_all_routes()
    
    def compute_all_routes(self) -> None:
        """Compute routing tables for all nodes."""
        for node in self.graph.nodes:
            results = dijkstra(self.graph, node)
            rt = RoutingTable(node)
            
            for dest, (cost, path) in results.items():
                if dest == node:
                    continue
                
                if len(path) >= 2:
                    next_hop = path[1]
                else:
                    next_hop = dest
                
                rt.add_entry(dest, next_hop, cost, path)
            
            self.routing_tables[node] = rt
    
    def get_routing_table(self, node: str) -> RoutingTable:
        """Get routing table for a node."""
        return self.routing_tables.get(node, RoutingTable(node))
    
    def get_path(self, src: str, dst: str) -> List[str]:
        """Get path from src to dst."""
        if src in self.routing_tables:
            entry = self.routing_tables[src].entries.get(dst)
            if entry:
                return entry.path
        return []


@dataclass
class BGPRoute:
    """A BGP route with path attributes."""
    prefix: str               # Network prefix
    as_path: List[int]       # AS path
    next_hop: str            # Next hop router
    local_pref: int = 100    # Local preference (higher = better)
    med: int = 0             # Multi-exit discriminator (lower = better)
    origin: str = "IGP"      # Origin: IGP, EGP, or INCOMPLETE
    
    def __repr__(self) -> str:
        return f"BGPRoute({self.prefix}, AS_Path={self.as_path})"


class SimpleBGP:
    """
    Simplified BGP Path Selection
    
    Implements the BGP decision process for selecting best paths.
    
    Selection criteria (in order):
    1. Highest local preference
    2. Shortest AS path
    3. Lowest origin type (IGP < EGP < INCOMPLETE)
    4. Lowest MED
    5. Prefer eBGP over iBGP
    6. Lowest router ID (tiebreaker)
    """
    
    ORIGIN_RANK = {'IGP': 0, 'EGP': 1, 'INCOMPLETE': 2}
    
    def __init__(self, as_number: int, router_id: str):
        self.as_number = as_number
        self.router_id = router_id
        self.routes: Dict[str, List[BGPRoute]] = defaultdict(list)
        self.best_routes: Dict[str, BGPRoute] = {}
    
    def add_route(self, route: BGPRoute) -> None:
        """Add a route to the RIB."""
        self.routes[route.prefix].append(route)
        self._select_best(route.prefix)
    
    def _select_best(self, prefix: str) -> None:
        """Select best route for a prefix."""
        if prefix not in self.routes or not self.routes[prefix]:
            return
        
        best = min(self.routes[prefix], key=self._route_key)
        self.best_routes[prefix] = best
    
    def _route_key(self, route: BGPRoute) -> Tuple:
        """Generate comparison key for route selection."""
        return (
            -route.local_pref,           # Higher is better (negate)
            len(route.as_path),          # Shorter is better
            self.ORIGIN_RANK[route.origin],  # Lower rank is better
            route.med,                   # Lower is better
            route.next_hop,              # Tiebreaker
        )
    
    def get_best_route(self, prefix: str) -> Optional[BGPRoute]:
        """Get best route for a prefix."""
        return self.best_routes.get(prefix)
    
    def apply_policy(self, route: BGPRoute, 
                     local_pref: int = None,
                     prepend_as: int = 0) -> BGPRoute:
        """Apply routing policy to a route."""
        new_route = BGPRoute(
            prefix=route.prefix,
            as_path=route.as_path.copy(),
            next_hop=route.next_hop,
            local_pref=local_pref if local_pref else route.local_pref,
            med=route.med,
            origin=route.origin
        )
        
        # AS path prepending
        for _ in range(prepend_as):
            new_route.as_path.insert(0, self.as_number)
        
        return new_route


# Testing
if __name__ == "__main__":
    print("=" * 60)
    print("Routing Algorithm Tests")
    print("=" * 60)
    
    # Create test graph
    graph = Graph()
    graph.add_edge("A", "B", 1)
    graph.add_edge("A", "C", 4)
    graph.add_edge("B", "C", 2)
    graph.add_edge("B", "D", 5)
    graph.add_edge("C", "D", 1)
    
    # Test 1: Dijkstra's algorithm
    print("\n1. Dijkstra's algorithm (from A):")
    results = dijkstra(graph, "A")
    for node, (dist, path) in sorted(results.items()):
        print(f"   {node}: distance={dist}, path={' -> '.join(path)}")
    
    # Test 2: Bellman-Ford
    print("\n2. Bellman-Ford algorithm (from A):")
    distances, predecessors, has_cycle = bellman_ford(graph, "A")
    print(f"   Has negative cycle: {has_cycle}")
    for node, dist in sorted(distances.items()):
        print(f"   {node}: distance={dist}")
    
    # Test 3: Distance Vector Routing
    print("\n3. Distance Vector Routing:")
    dv = DistanceVectorRouting(graph)
    iterations = dv.run_until_convergence()
    print(f"   Converged in {iterations} iterations")
    
    rt = dv.get_routing_table("A")
    print(f"   {rt}")
    
    # Test 4: Link-State Routing
    print("\n4. Link-State Routing:")
    ls = LinkStateRouting(graph)
    
    for node in sorted(graph.nodes):
        rt = ls.get_routing_table(node)
        print(f"   {rt}")
    
    # Test 5: BGP Path Selection
    print("\n5. BGP Path Selection:")
    bgp = SimpleBGP(as_number=100, router_id="10.0.0.1")
    
    routes = [
        BGPRoute("192.168.0.0/24", [200, 300], "10.0.0.2", local_pref=100),
        BGPRoute("192.168.0.0/24", [400], "10.0.0.3", local_pref=100),
        BGPRoute("192.168.0.0/24", [500, 600], "10.0.0.4", local_pref=150),
    ]
    
    for route in routes:
        bgp.add_route(route)
        print(f"   Added: {route}")
    
    best = bgp.get_best_route("192.168.0.0/24")
    print(f"   Best route: {best}")
    
    print("\n" + "=" * 60)
