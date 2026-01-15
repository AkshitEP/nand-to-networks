"""
Networks Package

Complete networking module with:
- Network simulation core
- Transport protocols (reliable delivery)
- Congestion control algorithms
- Routing algorithms
- Performance analysis tools
"""

from .simulator import (
    Network, Node, Link, Packet, Event, EventType,
    create_simple_topology, create_star_topology, create_mesh_topology
)
from .transport import (
    StopAndWait, GoBackN, SelectiveRepeat,
    TransportState, TransportStats
)
from .congestion import (
    AIMD, TCPTahoe, TCPReno, TCPCUBIC,
    CongestionState, CongestionStats
)
from .routing import (
    Graph, Edge, RoutingTable, RoutingEntry,
    dijkstra, bellman_ford,
    DistanceVectorRouting, LinkStateRouting,
    SimpleBGP, BGPRoute
)
from .analysis import (
    FlowMetrics, NetworkMetrics, BufferAnalysis,
    analyze_throughput_latency_tradeoff, analyze_buffer_sizing
)

__all__ = [
    # Simulator
    'Network', 'Node', 'Link', 'Packet', 'Event', 'EventType',
    'create_simple_topology', 'create_star_topology', 'create_mesh_topology',
    # Transport
    'StopAndWait', 'GoBackN', 'SelectiveRepeat',
    'TransportState', 'TransportStats',
    # Congestion
    'AIMD', 'TCPTahoe', 'TCPReno', 'TCPCUBIC',
    'CongestionState', 'CongestionStats',
    # Routing
    'Graph', 'Edge', 'RoutingTable', 'RoutingEntry',
    'dijkstra', 'bellman_ford',
    'DistanceVectorRouting', 'LinkStateRouting',
    'SimpleBGP', 'BGPRoute',
    # Analysis
    'FlowMetrics', 'NetworkMetrics', 'BufferAnalysis',
    'analyze_throughput_latency_tradeoff', 'analyze_buffer_sizing',
]
