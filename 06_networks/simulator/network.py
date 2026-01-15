"""
Network Simulator Core

This module provides the foundation for simulating computer networks,
including packet structures, links, and network topologies.

The simulator uses discrete event simulation to model packet transmission,
propagation delay, and packet loss.
"""

import heapq
from typing import List, Dict, Optional, Callable, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum, auto
import random
from collections import defaultdict


class EventType(Enum):
    """Types of network events."""
    PACKET_SENT = auto()
    PACKET_ARRIVED = auto()
    PACKET_DROPPED = auto()
    TIMEOUT = auto()
    ACK_RECEIVED = auto()


@dataclass(order=True)
class Event:
    """A discrete event in the simulation."""
    time: float
    event_type: EventType = field(compare=False)
    data: Any = field(compare=False, default=None)
    callback: Optional[Callable] = field(compare=False, default=None)


@dataclass
class Packet:
    """
    Network packet structure.
    
    Modeled after TCP/IP packet headers with simplified fields.
    """
    seq_num: int                    # Sequence number
    ack_num: int = 0               # Acknowledgment number
    src: str = ""                   # Source address
    dst: str = ""                   # Destination address
    payload_size: int = 1000        # Payload size in bytes
    is_ack: bool = False           # Is this an ACK packet?
    timestamp: float = 0.0         # Time packet was created
    flags: Dict[str, bool] = field(default_factory=dict)  # SYN, FIN, etc.
    
    def __repr__(self) -> str:
        ptype = "ACK" if self.is_ack else "DATA"
        return f"Packet({ptype}, seq={self.seq_num}, ack={self.ack_num})"


@dataclass
class Link:
    """
    Network link between two nodes.
    
    Models:
    - Bandwidth (transmission rate)
    - Propagation delay (signal travel time)
    - Packet loss probability
    - Queue (buffer) for packets
    """
    src: str
    dst: str
    bandwidth: float = 10_000_000    # 10 Mbps default
    propagation_delay: float = 0.01  # 10ms default
    loss_probability: float = 0.0    # No loss default
    buffer_size: int = 100           # Max packets in queue
    
    queue: List[Packet] = field(default_factory=list)
    bytes_transmitted: int = 0
    packets_sent: int = 0
    packets_dropped: int = 0
    
    def transmission_delay(self, packet: Packet) -> float:
        """Calculate transmission delay for a packet."""
        packet_bits = (packet.payload_size + 40) * 8  # +40 for headers
        return packet_bits / self.bandwidth
    
    def total_delay(self, packet: Packet) -> float:
        """Total delay = transmission + propagation."""
        return self.transmission_delay(packet) + self.propagation_delay
    
    def should_drop(self) -> bool:
        """Determine if packet should be dropped."""
        if len(self.queue) >= self.buffer_size:
            return True  # Buffer overflow
        return random.random() < self.loss_probability


@dataclass
class Node:
    """
    Network node (host or router).
    
    Can send and receive packets, maintains routing table.
    """
    name: str
    links: Dict[str, Link] = field(default_factory=dict)
    routing_table: Dict[str, str] = field(default_factory=dict)
    
    # Statistics
    packets_sent: int = 0
    packets_received: int = 0
    bytes_sent: int = 0
    bytes_received: int = 0
    
    def add_link(self, link: Link) -> None:
        """Add an outgoing link."""
        self.links[link.dst] = link
    
    def get_next_hop(self, destination: str) -> Optional[str]:
        """Get next hop for destination using routing table."""
        if destination in self.links:
            return destination
        return self.routing_table.get(destination)


class Network:
    """
    Network topology and simulation environment.
    
    Manages nodes, links, and discrete event simulation.
    """
    
    def __init__(self, seed: int = None):
        self.nodes: Dict[str, Node] = {}
        self.links: List[Link] = []
        self.event_queue: List[Event] = []
        self.current_time: float = 0.0
        
        if seed is not None:
            random.seed(seed)
        
        # Statistics
        self.total_packets_sent: int = 0
        self.total_packets_delivered: int = 0
        self.total_packets_dropped: int = 0
        self.latencies: List[float] = []
    
    def add_node(self, name: str) -> Node:
        """Add a node to the network."""
        node = Node(name)
        self.nodes[name] = node
        return node
    
    def add_link(self, src: str, dst: str, 
                 bandwidth: float = 10_000_000,
                 delay: float = 0.01,
                 loss: float = 0.0,
                 bidirectional: bool = True) -> Link:
        """Add a link between nodes."""
        link = Link(src, dst, bandwidth, delay, loss)
        self.nodes[src].add_link(link)
        self.links.append(link)
        
        if bidirectional:
            reverse_link = Link(dst, src, bandwidth, delay, loss)
            self.nodes[dst].add_link(reverse_link)
            self.links.append(reverse_link)
        
        return link
    
    def schedule_event(self, delay: float, event_type: EventType,
                       data: Any = None, callback: Callable = None) -> None:
        """Schedule an event to occur after delay."""
        event = Event(
            time=self.current_time + delay,
            event_type=event_type,
            data=data,
            callback=callback
        )
        heapq.heappush(self.event_queue, event)
    
    def send_packet(self, packet: Packet, next_hop: str) -> None:
        """Send a packet to the next hop."""
        src_node = self.nodes[packet.src]
        
        if next_hop not in src_node.links:
            return  # No route
        
        link = src_node.links[next_hop]
        
        if link.should_drop():
            link.packets_dropped += 1
            self.total_packets_dropped += 1
            self.schedule_event(0, EventType.PACKET_DROPPED, packet)
            return
        
        # Schedule arrival at destination
        delay = link.total_delay(packet)
        link.packets_sent += 1
        link.bytes_transmitted += packet.payload_size
        
        self.schedule_event(
            delay,
            EventType.PACKET_ARRIVED,
            data={'packet': packet, 'link': link}
        )
        
        self.total_packets_sent += 1
    
    def run_until(self, end_time: float) -> None:
        """Run simulation until end_time."""
        while self.event_queue and self.current_time < end_time:
            event = heapq.heappop(self.event_queue)
            self.current_time = event.time
            
            if event.callback:
                event.callback(event)
    
    def run_events(self, max_events: int = 10000) -> None:
        """Run simulation for max_events events."""
        count = 0
        while self.event_queue and count < max_events:
            event = heapq.heappop(self.event_queue)
            self.current_time = event.time
            count += 1
            
            if event.callback:
                event.callback(event)
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get network statistics."""
        avg_latency = (
            sum(self.latencies) / len(self.latencies) 
            if self.latencies else 0
        )
        
        delivery_rate = (
            self.total_packets_delivered / self.total_packets_sent
            if self.total_packets_sent > 0 else 0
        )
        
        return {
            'total_packets_sent': self.total_packets_sent,
            'total_packets_delivered': self.total_packets_delivered,
            'total_packets_dropped': self.total_packets_dropped,
            'delivery_rate': delivery_rate,
            'average_latency': avg_latency,
            'simulation_time': self.current_time
        }


def create_simple_topology(n_nodes: int = 5) -> Network:
    """Create a simple linear topology."""
    network = Network()
    
    # Create nodes
    for i in range(n_nodes):
        network.add_node(f"N{i}")
    
    # Create links
    for i in range(n_nodes - 1):
        network.add_link(f"N{i}", f"N{i+1}")
    
    return network


def create_star_topology(center: str, n_leaves: int = 4) -> Network:
    """Create a star topology with center and leaves."""
    network = Network()
    
    network.add_node(center)
    for i in range(n_leaves):
        leaf = f"L{i}"
        network.add_node(leaf)
        network.add_link(center, leaf)
    
    return network


def create_mesh_topology(n_nodes: int = 4) -> Network:
    """Create a fully connected mesh topology."""
    network = Network()
    
    # Create nodes
    for i in range(n_nodes):
        network.add_node(f"M{i}")
    
    # Create links (fully connected)
    for i in range(n_nodes):
        for j in range(i + 1, n_nodes):
            network.add_link(f"M{i}", f"M{j}")
    
    return network


# Testing
if __name__ == "__main__":
    print("=" * 60)
    print("Network Simulator Core Tests")
    print("=" * 60)
    
    # Test 1: Simple topology
    print("\n1. Linear topology test:")
    network = create_simple_topology(5)
    print(f"   Created network with {len(network.nodes)} nodes")
    print(f"   Links: {len(network.links)}")
    
    # Test 2: Send packets
    print("\n2. Packet transmission test:")
    packet = Packet(seq_num=1, src="N0", dst="N4")
    network.send_packet(packet, "N1")
    network.run_events(100)
    
    stats = network.get_statistics()
    print(f"   Packets sent: {stats['total_packets_sent']}")
    print(f"   Time elapsed: {stats['simulation_time']:.4f}s")
    
    # Test 3: Mesh topology
    print("\n3. Mesh topology test:")
    mesh = create_mesh_topology(4)
    print(f"   Created mesh with {len(mesh.nodes)} nodes")
    print(f"   Links: {len(mesh.links)} (fully connected)")
    
    print("\n" + "=" * 60)
