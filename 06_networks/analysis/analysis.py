"""
Network Analysis Tools

Provides tools for analyzing network performance:
- Throughput analysis
- Latency measurements
- Throughput-latency tradeoff analysis
- Fairness metrics (Jain's fairness index)
- Visualization utilities
"""

from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
import math


@dataclass
class FlowMetrics:
    """Metrics for a single network flow."""
    flow_id: str
    bytes_sent: int = 0
    bytes_received: int = 0
    packets_sent: int = 0
    packets_received: int = 0
    latencies: List[float] = field(default_factory=list)
    start_time: float = 0.0
    end_time: float = 0.0
    
    @property
    def throughput(self) -> float:
        """Calculate throughput in bits per second."""
        duration = self.end_time - self.start_time
        if duration <= 0:
            return 0
        return (self.bytes_received * 8) / duration
    
    @property
    def goodput(self) -> float:
        """Calculate goodput (useful throughput)."""
        duration = self.end_time - self.start_time
        if duration <= 0:
            return 0
        return (self.bytes_received * 8) / duration
    
    @property
    def avg_latency(self) -> float:
        """Calculate average latency."""
        if not self.latencies:
            return 0
        return sum(self.latencies) / len(self.latencies)
    
    @property
    def min_latency(self) -> float:
        """Get minimum latency."""
        return min(self.latencies) if self.latencies else 0
    
    @property
    def max_latency(self) -> float:
        """Get maximum latency."""
        return max(self.latencies) if self.latencies else 0
    
    @property
    def jitter(self) -> float:
        """Calculate jitter (latency variance)."""
        if len(self.latencies) < 2:
            return 0
        avg = self.avg_latency
        variance = sum((x - avg) ** 2 for x in self.latencies) / len(self.latencies)
        return math.sqrt(variance)
    
    @property
    def loss_rate(self) -> float:
        """Calculate packet loss rate."""
        if self.packets_sent == 0:
            return 0
        return 1 - (self.packets_received / self.packets_sent)


@dataclass
class NetworkMetrics:
    """Aggregate metrics for the entire network."""
    flows: Dict[str, FlowMetrics] = field(default_factory=dict)
    simulation_time: float = 0.0
    
    def add_flow(self, flow_id: str) -> FlowMetrics:
        """Add a new flow."""
        self.flows[flow_id] = FlowMetrics(flow_id)
        return self.flows[flow_id]
    
    @property
    def total_throughput(self) -> float:
        """Calculate total network throughput."""
        return sum(f.throughput for f in self.flows.values())
    
    @property
    def avg_latency(self) -> float:
        """Calculate average latency across all flows."""
        all_latencies = []
        for flow in self.flows.values():
            all_latencies.extend(flow.latencies)
        if not all_latencies:
            return 0
        return sum(all_latencies) / len(all_latencies)
    
    @property
    def fairness_index(self) -> float:
        """
        Calculate Jain's Fairness Index.
        
        J(x) = (sum(x_i))^2 / (n * sum(x_i^2))
        
        Returns value between 0 and 1.
        J = 1 means perfectly fair (all flows get equal share)
        J = 1/n means maximally unfair (one flow gets everything)
        """
        throughputs = [f.throughput for f in self.flows.values() if f.throughput > 0]
        n = len(throughputs)
        
        if n == 0:
            return 0
        
        sum_x = sum(throughputs)
        sum_x2 = sum(x ** 2 for x in throughputs)
        
        if sum_x2 == 0:
            return 0
        
        return (sum_x ** 2) / (n * sum_x2)


def analyze_throughput_latency_tradeoff(
    bandwidth: float = 10_000_000,  # 10 Mbps
    rtt_range: List[float] = None,
    packet_size: int = 1000,
    loss_rates: List[float] = None
) -> Dict[str, List[Tuple[float, float]]]:
    """
    Analyze throughput-latency tradeoff under different conditions.
    
    Returns dict mapping condition to list of (latency, throughput) points.
    """
    if rtt_range is None:
        rtt_range = [0.001, 0.01, 0.05, 0.1, 0.2, 0.5]  # 1ms to 500ms
    
    if loss_rates is None:
        loss_rates = [0.0, 0.01, 0.05, 0.1]
    
    results = {}
    
    for loss_rate in loss_rates:
        points = []
        
        for rtt in rtt_range:
            # Theoretical throughput with loss
            # Using simplified TCP throughput model:
            # T ≈ (MSS / RTT) * (1 / sqrt(p))
            # where MSS = Maximum Segment Size, p = loss probability
            
            if loss_rate > 0:
                # Mathis formula approximation
                c = 1.22  # Constant for TCP Reno
                throughput = (packet_size * 8) / (rtt * math.sqrt(loss_rate))
                throughput = min(throughput, bandwidth)
            else:
                # No loss: bandwidth-delay product limited
                bdp = bandwidth * rtt  # bits
                window_packets = bdp / (packet_size * 8)
                throughput = min(bandwidth, window_packets * packet_size * 8 / rtt)
            
            latency = rtt / 2  # One-way delay
            points.append((latency * 1000, throughput / 1_000_000))  # ms, Mbps
        
        results[f"loss_{loss_rate:.0%}"] = points
    
    return results


def print_throughput_latency_analysis():
    """Print a text-based throughput-latency analysis."""
    results = analyze_throughput_latency_tradeoff()
    
    print("\nThroughput vs Latency Analysis")
    print("=" * 60)
    print(f"{'Latency (ms)':>12} | ", end="")
    for condition in results.keys():
        print(f"{condition:>12} | ", end="")
    print()
    print("-" * 60)
    
    # Get all latency values
    latencies = [p[0] for p in results[list(results.keys())[0]]]
    
    for i, lat in enumerate(latencies):
        print(f"{lat:>12.1f} | ", end="")
        for condition in results.keys():
            throughput = results[condition][i][1]
            print(f"{throughput:>10.2f} Mbps", end=" | ")
        print()


def simulate_queue_delay(
    arrival_rate: float,  # packets per second
    service_rate: float,  # packets per second
    duration: float = 10.0
) -> Tuple[float, float, float]:
    """
    Simulate M/M/1 queue to analyze queuing delay.
    
    Returns (avg_delay, max_delay, utilization)
    """
    import random
    
    # Theoretical values for M/M/1 queue
    rho = arrival_rate / service_rate  # Utilization
    
    if rho >= 1:
        return float('inf'), float('inf'), 1.0
    
    # E[T] = 1 / (μ - λ) for M/M/1
    theoretical_delay = 1 / (service_rate - arrival_rate)
    
    # Simulate
    current_time = 0
    queue = []
    delays = []
    
    # Generate arrivals
    arrivals = []
    t = 0
    while t < duration:
        inter_arrival = random.expovariate(arrival_rate)
        t += inter_arrival
        if t < duration:
            arrivals.append(t)
    
    server_free_at = 0
    
    for arrival_time in arrivals:
        # Wait time
        if arrival_time >= server_free_at:
            # Server is free
            wait = 0
            server_free_at = arrival_time + random.expovariate(service_rate)
        else:
            # Wait in queue
            wait = server_free_at - arrival_time
            service_time = random.expovariate(service_rate)
            server_free_at += service_time
        
        delays.append(wait + 1/service_rate)  # Wait + service
    
    if delays:
        return (
            sum(delays) / len(delays),
            max(delays),
            rho
        )
    return 0, 0, rho


@dataclass
class BufferAnalysis:
    """Analysis of buffer sizing tradeoffs."""
    buffer_sizes: List[int]
    throughputs: List[float]
    delays: List[float]
    loss_rates: List[float]
    
    def optimal_buffer_size(self) -> int:
        """Find optimal buffer size (max throughput with acceptable delay)."""
        # Rule of thumb: BDP (bandwidth-delay product)
        # Modern: BDP / sqrt(N) for N flows
        best_idx = 0
        best_score = 0
        
        for i, (buf, tput, delay, loss) in enumerate(
            zip(self.buffer_sizes, self.throughputs, self.delays, self.loss_rates)
        ):
            # Score: high throughput, low delay, low loss
            if loss > 0.05:  # Max 5% loss
                continue
            
            score = tput / (1 + delay)  # Favor throughput, penalize delay
            if score > best_score:
                best_score = score
                best_idx = i
        
        return self.buffer_sizes[best_idx]


def analyze_buffer_sizing(
    bandwidth: float = 100_000_000,  # 100 Mbps
    rtt: float = 0.1,  # 100ms
    n_flows: int = 1
) -> BufferAnalysis:
    """Analyze buffer sizing tradeoffs."""
    bdp = int((bandwidth * rtt) / 8)  # Bandwidth-delay product in bytes
    
    # Buffer sizes from very small to very large
    sizes = [
        bdp // 100,
        bdp // 10,
        bdp // 4,
        bdp // 2,
        bdp,
        bdp * 2,
        bdp * 4
    ]
    
    throughputs = []
    delays = []
    loss_rates = []
    
    for buf_size in sizes:
        # Small buffer: more loss, less delay
        # Large buffer: less loss, more delay (bufferbloat)
        
        # Simplified model
        relative_size = buf_size / bdp
        
        if relative_size < 0.1:
            loss = 0.1 * (1 - relative_size * 10)
            delay = rtt * 1.1
            tput = bandwidth * (1 - loss) * 0.9
        elif relative_size < 1:
            loss = 0.01 * (1 - relative_size)
            delay = rtt * (1 + relative_size * 0.5)
            tput = bandwidth * 0.95
        else:
            loss = 0.001
            delay = rtt * (1 + relative_size)  # Bufferbloat!
            tput = bandwidth * 0.98
        
        throughputs.append(tput / 1_000_000)  # Mbps
        delays.append(delay * 1000)  # ms
        loss_rates.append(loss)
    
    return BufferAnalysis(sizes, throughputs, delays, loss_rates)


# Testing
if __name__ == "__main__":
    print("=" * 60)
    print("Network Analysis Tests")
    print("=" * 60)
    
    # Test 1: Flow metrics
    print("\n1. Flow metrics test:")
    flow = FlowMetrics("flow_1")
    flow.bytes_sent = 1000000
    flow.bytes_received = 980000
    flow.packets_sent = 1000
    flow.packets_received = 980
    flow.latencies = [0.01, 0.012, 0.015, 0.011, 0.009]
    flow.start_time = 0
    flow.end_time = 10
    
    print(f"   Throughput: {flow.throughput / 1000:.2f} Kbps")
    print(f"   Avg latency: {flow.avg_latency * 1000:.2f} ms")
    print(f"   Jitter: {flow.jitter * 1000:.2f} ms")
    print(f"   Loss rate: {flow.loss_rate:.2%}")
    
    # Test 2: Fairness index
    print("\n2. Fairness index test:")
    metrics = NetworkMetrics()
    
    # Equal flows - should be fair
    for i in range(4):
        f = metrics.add_flow(f"flow_{i}")
        f.bytes_received = 100000
        f.start_time = 0
        f.end_time = 1
    
    print(f"   Equal flows fairness: {metrics.fairness_index:.4f}")
    
    # Unequal flows
    metrics2 = NetworkMetrics()
    f1 = metrics2.add_flow("fast")
    f1.bytes_received = 900000
    f1.start_time = 0
    f1.end_time = 1
    
    f2 = metrics2.add_flow("slow")
    f2.bytes_received = 100000
    f2.start_time = 0
    f2.end_time = 1
    
    print(f"   Unequal flows (90/10) fairness: {metrics2.fairness_index:.4f}")
    
    # Test 3: Throughput-latency tradeoff
    print("\n3. Throughput-latency tradeoff:")
    print_throughput_latency_analysis()
    
    # Test 4: Queuing analysis
    print("\n4. M/M/1 queue simulation:")
    for util in [0.5, 0.7, 0.9]:
        arrival = 100 * util
        service = 100
        avg_delay, max_delay, rho = simulate_queue_delay(arrival, service)
        print(f"   Utilization {util:.0%}: avg_delay={avg_delay*1000:.1f}ms, "
              f"max_delay={max_delay*1000:.1f}ms")
    
    # Test 5: Buffer sizing
    print("\n5. Buffer sizing analysis:")
    analysis = analyze_buffer_sizing()
    print(f"   Buffer Size | Throughput | Delay   | Loss")
    print(f"   {'-'*50}")
    for buf, tput, delay, loss in zip(
        analysis.buffer_sizes, analysis.throughputs,
        analysis.delays, analysis.loss_rates
    ):
        print(f"   {buf:>10} B | {tput:>7.1f} Mbps | {delay:>5.1f} ms | {loss:>5.2%}")
    
    optimal = analysis.optimal_buffer_size()
    print(f"\n   Optimal buffer size: {optimal} bytes")
    
    print("\n" + "=" * 60)
