"""
Congestion Control Algorithms

Implementation of TCP congestion control mechanisms:
- AIMD (Additive Increase Multiplicative Decrease)
- TCP Tahoe (slow start + congestion avoidance)
- TCP Reno (+ fast retransmit and fast recovery)
- TCP CUBIC (modern congestion control)

These algorithms balance throughput and network fairness by
dynamically adjusting the sending rate based on network feedback.
"""

from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum, auto
import math


class CongestionState(Enum):
    """TCP congestion control states."""
    SLOW_START = auto()
    CONGESTION_AVOIDANCE = auto()
    FAST_RECOVERY = auto()


@dataclass
class CongestionStats:
    """Statistics for congestion control."""
    cwnd_history: List[float] = field(default_factory=list)
    ssthresh_history: List[float] = field(default_factory=list)
    throughput_history: List[float] = field(default_factory=list)
    time_history: List[float] = field(default_factory=list)
    packet_losses: int = 0
    total_acks: int = 0
    
    def add_sample(self, time: float, cwnd: float, ssthresh: float,
                   throughput: float = 0) -> None:
        """Record a sample point."""
        self.time_history.append(time)
        self.cwnd_history.append(cwnd)
        self.ssthresh_history.append(ssthresh)
        self.throughput_history.append(throughput)


class AIMD:
    """
    AIMD - Additive Increase Multiplicative Decrease
    
    The fundamental congestion control algorithm:
    - Increase: cwnd += 1/cwnd per ACK (linear increase)
    - Decrease: cwnd *= 0.5 on loss (multiplicative decrease)
    
    Achieves fairness and stability through the
    "sawtooth" pattern of window evolution.
    """
    
    def __init__(self, initial_cwnd: float = 1.0,
                 increase_factor: float = 1.0,
                 decrease_factor: float = 0.5):
        self.cwnd = initial_cwnd
        self.increase_factor = increase_factor
        self.decrease_factor = decrease_factor
        self.stats = CongestionStats()
        self.time = 0.0
    
    def on_ack(self) -> None:
        """Called when ACK is received (no loss detected)."""
        # Additive increase: cwnd += 1/cwnd
        self.cwnd += self.increase_factor / self.cwnd
        self.stats.total_acks += 1
        self._record_state()
    
    def on_loss(self) -> None:
        """Called when packet loss is detected."""
        # Multiplicative decrease
        self.cwnd = max(1.0, self.cwnd * self.decrease_factor)
        self.stats.packet_losses += 1
        self._record_state()
    
    def get_cwnd(self) -> float:
        """Get current congestion window."""
        return self.cwnd
    
    def _record_state(self) -> None:
        """Record current state for analysis."""
        self.time += 1
        self.stats.add_sample(self.time, self.cwnd, float('inf'))
    
    def simulate(self, n_rounds: int, loss_probability: float = 0.01) -> None:
        """Simulate n rounds with random losses."""
        import random
        
        for _ in range(n_rounds):
            if random.random() < loss_probability:
                self.on_loss()
            else:
                self.on_ack()


class TCPTahoe:
    """
    TCP Tahoe - Original TCP congestion control
    
    Features:
    - Slow Start: Exponential increase until ssthresh
    - Congestion Avoidance: Linear increase after ssthresh
    - On loss: Set ssthresh = cwnd/2, cwnd = 1
    
    Conservative approach - always resets to slow start on loss.
    """
    
    def __init__(self, initial_cwnd: float = 1.0,
                 initial_ssthresh: float = 64.0):
        self.cwnd = initial_cwnd
        self.ssthresh = initial_ssthresh
        self.state = CongestionState.SLOW_START
        self.stats = CongestionStats()
        self.time = 0.0
        self.dup_ack_count = 0
    
    def on_ack(self) -> None:
        """Called when ACK is received."""
        self.dup_ack_count = 0
        
        if self.state == CongestionState.SLOW_START:
            # Exponential increase: cwnd += 1 per ACK
            self.cwnd += 1
            if self.cwnd >= self.ssthresh:
                self.state = CongestionState.CONGESTION_AVOIDANCE
        
        else:  # CONGESTION_AVOIDANCE
            # Linear increase: cwnd += 1/cwnd per ACK
            self.cwnd += 1.0 / self.cwnd
        
        self.stats.total_acks += 1
        self._record_state()
    
    def on_dup_ack(self) -> None:
        """Called when duplicate ACK is received."""
        self.dup_ack_count += 1
        
        # Triple duplicate ACK = loss detection
        if self.dup_ack_count >= 3:
            self.on_loss()
    
    def on_timeout(self) -> None:
        """Called on timeout - most severe loss indication."""
        self.on_loss()
    
    def on_loss(self) -> None:
        """Handle packet loss."""
        self.ssthresh = max(2, self.cwnd / 2)
        self.cwnd = 1  # Reset to 1
        self.state = CongestionState.SLOW_START
        self.dup_ack_count = 0
        self.stats.packet_losses += 1
        self._record_state()
    
    def get_cwnd(self) -> float:
        return self.cwnd
    
    def _record_state(self) -> None:
        self.time += 1
        self.stats.add_sample(self.time, self.cwnd, self.ssthresh)
    
    def simulate(self, n_rounds: int, loss_probability: float = 0.01) -> None:
        """Simulate n rounds with random losses."""
        import random
        
        for _ in range(n_rounds):
            if random.random() < loss_probability:
                self.on_timeout()
            else:
                self.on_ack()


class TCPReno:
    """
    TCP Reno - Improved TCP with fast recovery
    
    Features:
    - Slow Start and Congestion Avoidance (from Tahoe)
    - Fast Retransmit: Retransmit on 3 dup ACKs
    - Fast Recovery: Don't reset to slow start on 3 dup ACKs
    
    More efficient than Tahoe for isolated packet losses.
    """
    
    def __init__(self, initial_cwnd: float = 1.0,
                 initial_ssthresh: float = 64.0):
        self.cwnd = initial_cwnd
        self.ssthresh = initial_ssthresh
        self.state = CongestionState.SLOW_START
        self.stats = CongestionStats()
        self.time = 0.0
        self.dup_ack_count = 0
    
    def on_ack(self) -> None:
        """Called when new ACK is received."""
        if self.state == CongestionState.FAST_RECOVERY:
            # Exit fast recovery
            self.cwnd = self.ssthresh
            self.state = CongestionState.CONGESTION_AVOIDANCE
            self.dup_ack_count = 0
        
        elif self.state == CongestionState.SLOW_START:
            self.cwnd += 1
            if self.cwnd >= self.ssthresh:
                self.state = CongestionState.CONGESTION_AVOIDANCE
        
        else:  # CONGESTION_AVOIDANCE
            self.cwnd += 1.0 / self.cwnd
        
        self.dup_ack_count = 0
        self.stats.total_acks += 1
        self._record_state()
    
    def on_dup_ack(self) -> None:
        """Called when duplicate ACK is received."""
        self.dup_ack_count += 1
        
        if self.state == CongestionState.FAST_RECOVERY:
            # Inflate window
            self.cwnd += 1
        
        elif self.dup_ack_count == 3:
            # Enter fast recovery (fast retransmit)
            self.ssthresh = max(2, self.cwnd / 2)
            self.cwnd = self.ssthresh + 3  # Inflate by 3 dup ACKs
            self.state = CongestionState.FAST_RECOVERY
            self.stats.packet_losses += 1
        
        self._record_state()
    
    def on_timeout(self) -> None:
        """Called on timeout - severe loss, go back to slow start."""
        self.ssthresh = max(2, self.cwnd / 2)
        self.cwnd = 1
        self.state = CongestionState.SLOW_START
        self.dup_ack_count = 0
        self.stats.packet_losses += 1
        self._record_state()
    
    def get_cwnd(self) -> float:
        return self.cwnd
    
    def _record_state(self) -> None:
        self.time += 1
        self.stats.add_sample(self.time, self.cwnd, self.ssthresh)
    
    def simulate(self, n_rounds: int, loss_probability: float = 0.01,
                 dup_ack_probability: float = 0.02) -> None:
        """Simulate with both timeouts and duplicate ACKs."""
        import random
        
        for _ in range(n_rounds):
            r = random.random()
            if r < loss_probability:
                self.on_timeout()
            elif r < loss_probability + dup_ack_probability:
                self.on_dup_ack()
            else:
                self.on_ack()


class TCPCUBIC:
    """
    TCP CUBIC - Modern congestion control
    
    Features:
    - Uses cubic function for window growth
    - Better performance on high-bandwidth, high-delay networks
    - Window growth independent of RTT (more fair)
    
    The window size W(t) = C*(t-K)^3 + W_max
    where K = (W_max * β / C)^(1/3)
    
    Default in Linux since kernel 2.6.19.
    """
    
    # CUBIC parameters
    C = 0.4     # Scaling factor
    BETA = 0.7  # Multiplicative decrease factor
    
    def __init__(self, initial_cwnd: float = 1.0):
        self.cwnd = initial_cwnd
        self.w_max = initial_cwnd
        self.k = 0.0  # Time to reach w_max
        self.epoch_start = 0.0  # Time of last loss
        self.stats = CongestionStats()
        self.time = 0.0
        
        # For slow start
        self.ssthresh = float('inf')
        self.in_slow_start = True
    
    def _cubic_update(self, t: float) -> None:
        """Update cwnd using cubic function."""
        # Time since last loss
        t_since_loss = t - self.epoch_start
        
        # K = time to reach w_max from current point
        self.k = ((self.w_max * (1 - self.BETA)) / self.C) ** (1/3)
        
        # Cubic window: W(t) = C*(t-K)^3 + W_max
        target = self.C * (t_since_loss - self.k) ** 3 + self.w_max
        
        # TCP-friendly region: linear increase like Reno
        w_tcp = self.w_max * self.BETA + 3 * (1 - self.BETA) / (1 + self.BETA) * t_since_loss
        
        # Use max of cubic and TCP-friendly
        self.cwnd = max(target, w_tcp, 1.0)
    
    def on_ack(self) -> None:
        """Called when ACK is received."""
        if self.in_slow_start:
            self.cwnd += 1
            if self.cwnd >= self.ssthresh:
                self.in_slow_start = False
        else:
            self._cubic_update(self.time)
        
        self.stats.total_acks += 1
        self._record_state()
    
    def on_loss(self) -> None:
        """Called when loss is detected."""
        self.epoch_start = self.time
        
        if self.cwnd < self.w_max:
            # Fast convergence
            self.w_max = self.cwnd * (1 + self.BETA) / 2
        else:
            self.w_max = self.cwnd
        
        self.ssthresh = max(self.cwnd * self.BETA, 2)
        self.cwnd = self.ssthresh
        self.in_slow_start = False
        
        self.stats.packet_losses += 1
        self._record_state()
    
    def get_cwnd(self) -> float:
        return self.cwnd
    
    def _record_state(self) -> None:
        self.time += 0.1  # RTT of 100ms
        self.stats.add_sample(self.time, self.cwnd, self.ssthresh)
    
    def simulate(self, n_rounds: int, loss_probability: float = 0.005) -> None:
        """Simulate n rounds."""
        import random
        
        for _ in range(n_rounds):
            if random.random() < loss_probability:
                self.on_loss()
            else:
                self.on_ack()


def compare_congestion_control(n_rounds: int = 500,
                                loss_prob: float = 0.01) -> Dict[str, CongestionStats]:
    """Compare different congestion control algorithms."""
    results = {}
    
    # AIMD
    aimd = AIMD()
    aimd.simulate(n_rounds, loss_prob)
    results['AIMD'] = aimd.stats
    
    # TCP Tahoe
    tahoe = TCPTahoe()
    tahoe.simulate(n_rounds, loss_prob)
    results['TCP_Tahoe'] = tahoe.stats
    
    # TCP Reno
    reno = TCPReno()
    reno.simulate(n_rounds, loss_prob)
    results['TCP_Reno'] = reno.stats
    
    # TCP CUBIC
    cubic = TCPCUBIC()
    cubic.simulate(n_rounds, loss_prob)
    results['TCP_CUBIC'] = cubic.stats
    
    return results


# Testing
if __name__ == "__main__":
    print("=" * 60)
    print("Congestion Control Algorithm Tests")
    print("=" * 60)
    
    # Test 1: AIMD
    print("\n1. AIMD test:")
    aimd = AIMD()
    for i in range(100):
        if i % 20 == 19:  # Loss every 20 packets
            aimd.on_loss()
        else:
            aimd.on_ack()
    
    print(f"   Final cwnd: {aimd.cwnd:.2f}")
    print(f"   Losses: {aimd.stats.packet_losses}")
    print(f"   ACKs: {aimd.stats.total_acks}")
    
    # Test 2: TCP Tahoe
    print("\n2. TCP Tahoe test:")
    tahoe = TCPTahoe()
    tahoe.simulate(200, loss_probability=0.02)
    max_cwnd = max(tahoe.stats.cwnd_history)
    avg_cwnd = sum(tahoe.stats.cwnd_history) / len(tahoe.stats.cwnd_history)
    
    print(f"   Max cwnd: {max_cwnd:.2f}")
    print(f"   Avg cwnd: {avg_cwnd:.2f}")
    print(f"   Losses: {tahoe.stats.packet_losses}")
    
    # Test 3: TCP Reno
    print("\n3. TCP Reno test:")
    reno = TCPReno()
    reno.simulate(200, loss_probability=0.01, dup_ack_probability=0.02)
    max_cwnd = max(reno.stats.cwnd_history)
    avg_cwnd = sum(reno.stats.cwnd_history) / len(reno.stats.cwnd_history)
    
    print(f"   Max cwnd: {max_cwnd:.2f}")
    print(f"   Avg cwnd: {avg_cwnd:.2f}")
    print(f"   Losses: {reno.stats.packet_losses}")
    
    # Test 4: TCP CUBIC
    print("\n4. TCP CUBIC test:")
    cubic = TCPCUBIC()
    cubic.simulate(200, loss_probability=0.01)
    max_cwnd = max(cubic.stats.cwnd_history)
    avg_cwnd = sum(cubic.stats.cwnd_history) / len(cubic.stats.cwnd_history)
    
    print(f"   Max cwnd: {max_cwnd:.2f}")
    print(f"   Avg cwnd: {avg_cwnd:.2f}")
    print(f"   Losses: {cubic.stats.packet_losses}")
    
    # Test 5: Comparison
    print("\n5. Algorithm comparison (500 rounds, 1% loss):")
    results = compare_congestion_control(500, 0.01)
    
    for name, stats in results.items():
        avg_cwnd = sum(stats.cwnd_history) / len(stats.cwnd_history)
        print(f"   {name}: avg_cwnd={avg_cwnd:.1f}, losses={stats.packet_losses}")
    
    print("\n" + "=" * 60)
