"""
Reliable Transport Protocols

Implementation of various reliable transport protocols:
- Stop-and-Wait ARQ
- Go-Back-N ARQ
- Selective Repeat ARQ

These protocols ensure reliable delivery over unreliable networks
through acknowledgments, timeouts, and retransmissions.
"""

from typing import List, Dict, Optional, Callable, Tuple
from dataclasses import dataclass, field
from enum import Enum, auto
import time


class TransportState(Enum):
    """Transport connection states."""
    IDLE = auto()
    SENDING = auto()
    WAITING_ACK = auto()
    FINISHED = auto()


@dataclass
class TransportStats:
    """Statistics for transport protocol."""
    packets_sent: int = 0
    packets_retransmitted: int = 0
    acks_received: int = 0
    timeouts: int = 0
    bytes_sent: int = 0
    start_time: float = 0.0
    end_time: float = 0.0
    
    @property
    def throughput(self) -> float:
        """Calculate throughput in bytes/second."""
        duration = self.end_time - self.start_time
        if duration <= 0:
            return 0
        return self.bytes_sent / duration
    
    @property
    def efficiency(self) -> float:
        """Calculate protocol efficiency (unique / total packets)."""
        total = self.packets_sent + self.packets_retransmitted
        if total == 0:
            return 0
        return self.packets_sent / total


class StopAndWait:
    """
    Stop-and-Wait ARQ Protocol
    
    The simplest reliable transport protocol:
    1. Send one packet
    2. Wait for ACK
    3. If timeout, retransmit
    4. On ACK, send next packet
    
    Simple but inefficient for high bandwidth-delay product links.
    """
    
    def __init__(self, timeout: float = 1.0):
        self.timeout = timeout
        self.current_seq = 0
        self.expected_ack = 0
        self.state = TransportState.IDLE
        self.stats = TransportStats()
        
        # Buffers
        self.send_buffer: List[bytes] = []
        self.current_packet: Optional[bytes] = None
        self.timer_start: float = 0
    
    def send(self, data: List[bytes]) -> None:
        """Queue data for sending."""
        self.send_buffer.extend(data)
        self.stats.start_time = time.time()
        self.state = TransportState.SENDING
    
    def get_next_packet(self) -> Optional[Tuple[int, bytes]]:
        """Get the next packet to send (or None if waiting)."""
        if self.state == TransportState.WAITING_ACK:
            # Check timeout
            if time.time() - self.timer_start > self.timeout:
                self.stats.timeouts += 1
                self.stats.packets_retransmitted += 1
                self.timer_start = time.time()
                return (self.current_seq, self.current_packet)
            return None
        
        if not self.send_buffer:
            self.state = TransportState.FINISHED
            self.stats.end_time = time.time()
            return None
        
        # Send next packet
        self.current_packet = self.send_buffer.pop(0)
        self.current_seq = (self.current_seq + 1) % 2  # Alternating bit
        self.expected_ack = self.current_seq
        self.state = TransportState.WAITING_ACK
        self.timer_start = time.time()
        
        self.stats.packets_sent += 1
        self.stats.bytes_sent += len(self.current_packet)
        
        return (self.current_seq, self.current_packet)
    
    def receive_ack(self, ack_num: int) -> bool:
        """Process received ACK. Returns True if valid."""
        if ack_num == self.expected_ack:
            self.stats.acks_received += 1
            self.state = TransportState.SENDING
            return True
        return False
    
    def is_finished(self) -> bool:
        """Check if all data has been acknowledged."""
        return self.state == TransportState.FINISHED


class GoBackN:
    """
    Go-Back-N ARQ Protocol
    
    Sliding window protocol with window size N:
    1. Send up to N packets without waiting for ACKs
    2. Use cumulative ACKs
    3. On timeout, retransmit from oldest unacked packet
    
    Better utilization than Stop-and-Wait but retransmits
    all packets from the lost one onwards.
    
    Window management:
    - send_base: Oldest unacknowledged packet
    - next_seq: Next sequence number to send
    - Window: [send_base, send_base + N)
    """
    
    def __init__(self, window_size: int = 4, timeout: float = 1.0, 
                 max_seq: int = 8):
        self.window_size = window_size
        self.timeout = timeout
        self.max_seq = max_seq  # Sequence numbers: 0 to max_seq-1
        
        self.send_base = 0
        self.next_seq = 0
        self.state = TransportState.IDLE
        self.stats = TransportStats()
        
        # Buffers
        self.send_buffer: List[bytes] = []
        self.window_buffer: Dict[int, bytes] = {}  # seq -> data
        self.timer_start: float = 0
    
    def send(self, data: List[bytes]) -> None:
        """Queue data for sending."""
        self.send_buffer.extend(data)
        self.stats.start_time = time.time()
        self.state = TransportState.SENDING
    
    def get_next_packet(self) -> Optional[Tuple[int, bytes]]:
        """Get the next packet to send."""
        # Check for timeout - retransmit entire window
        if (self.window_buffer and 
            time.time() - self.timer_start > self.timeout):
            self.stats.timeouts += 1
            # Retransmit from send_base
            self.next_seq = self.send_base
            self.timer_start = time.time()
            
            if self.send_base in self.window_buffer:
                self.stats.packets_retransmitted += 1
                return (self.send_base, self.window_buffer[self.send_base])
        
        # Check if window allows sending
        window_used = (self.next_seq - self.send_base) % self.max_seq
        if window_used >= self.window_size:
            return None  # Window full
        
        if not self.send_buffer:
            if not self.window_buffer:
                self.state = TransportState.FINISHED
                self.stats.end_time = time.time()
            return None
        
        # Send next packet
        data = self.send_buffer.pop(0)
        seq = self.next_seq
        self.window_buffer[seq] = data
        self.next_seq = (self.next_seq + 1) % self.max_seq
        
        if seq == self.send_base:
            self.timer_start = time.time()
        
        self.stats.packets_sent += 1
        self.stats.bytes_sent += len(data)
        
        return (seq, data)
    
    def receive_ack(self, ack_num: int) -> bool:
        """
        Process cumulative ACK.
        ACK n means all packets up to n-1 have been received.
        """
        # Check if ACK is in window
        if self._in_window(ack_num):
            # Slide window forward
            while self.send_base != ack_num:
                if self.send_base in self.window_buffer:
                    del self.window_buffer[self.send_base]
                self.send_base = (self.send_base + 1) % self.max_seq
            
            self.stats.acks_received += 1
            self.timer_start = time.time()
            return True
        
        return False
    
    def _in_window(self, seq: int) -> bool:
        """Check if sequence number is in current window."""
        if self.send_base <= self.next_seq:
            return self.send_base <= seq <= self.next_seq
        else:  # Wrapped around
            return seq >= self.send_base or seq <= self.next_seq
    
    def is_finished(self) -> bool:
        return self.state == TransportState.FINISHED


class SelectiveRepeat:
    """
    Selective Repeat ARQ Protocol
    
    Improved sliding window protocol:
    1. Send up to N packets
    2. Use individual ACKs for each packet
    3. Only retransmit specifically lost packets
    4. Receiver buffers out-of-order packets
    
    More efficient than Go-Back-N but requires more buffer space.
    """
    
    def __init__(self, window_size: int = 4, timeout: float = 1.0,
                 max_seq: int = 8):
        self.window_size = window_size
        self.timeout = timeout
        self.max_seq = max_seq
        
        self.send_base = 0
        self.next_seq = 0
        self.state = TransportState.IDLE
        self.stats = TransportStats()
        
        # Sender buffers
        self.send_buffer: List[bytes] = []
        self.window_buffer: Dict[int, Tuple[bytes, float]] = {}  # seq -> (data, timer)
        self.acked: set = set()  # Acknowledged sequence numbers
        
        # Receiver buffers
        self.recv_base = 0
        self.recv_buffer: Dict[int, bytes] = {}
    
    def send(self, data: List[bytes]) -> None:
        """Queue data for sending."""
        self.send_buffer.extend(data)
        self.stats.start_time = time.time()
        self.state = TransportState.SENDING
    
    def get_next_packet(self) -> Optional[Tuple[int, bytes]]:
        """Get the next packet to send (new or retransmit)."""
        current_time = time.time()
        
        # Check for individual timeouts
        for seq, (data, timer) in list(self.window_buffer.items()):
            if seq not in self.acked and current_time - timer > self.timeout:
                self.stats.timeouts += 1
                self.stats.packets_retransmitted += 1
                self.window_buffer[seq] = (data, current_time)
                return (seq, data)
        
        # Check if window allows sending
        window_used = len(self.window_buffer) - len(self.acked)
        if window_used >= self.window_size:
            return None
        
        if not self.send_buffer:
            if len(self.acked) >= len(self.window_buffer) and not self.send_buffer:
                self.state = TransportState.FINISHED
                self.stats.end_time = time.time()
            return None
        
        # Send next packet
        data = self.send_buffer.pop(0)
        seq = self.next_seq
        self.window_buffer[seq] = (data, current_time)
        self.next_seq = (self.next_seq + 1) % self.max_seq
        
        self.stats.packets_sent += 1
        self.stats.bytes_sent += len(data)
        
        return (seq, data)
    
    def receive_ack(self, ack_num: int) -> bool:
        """Process individual ACK for specific packet."""
        if ack_num in self.window_buffer and ack_num not in self.acked:
            self.acked.add(ack_num)
            self.stats.acks_received += 1
            
            # Slide window if base is acked
            while self.send_base in self.acked:
                del self.window_buffer[self.send_base]
                self.acked.remove(self.send_base)
                self.send_base = (self.send_base + 1) % self.max_seq
            
            return True
        
        return False
    
    def receive_data(self, seq: int, data: bytes) -> Optional[int]:
        """
        Receiver side: process incoming data packet.
        Returns ACK number to send, or None if duplicate.
        """
        # Check if in receive window
        if self._in_recv_window(seq):
            self.recv_buffer[seq] = data
            
            # Deliver in-order data
            while self.recv_base in self.recv_buffer:
                # Data at recv_base is ready
                del self.recv_buffer[self.recv_base]
                self.recv_base = (self.recv_base + 1) % self.max_seq
            
            return seq  # ACK the received packet
        
        return None
    
    def _in_recv_window(self, seq: int) -> bool:
        """Check if sequence number is in receive window."""
        window_end = (self.recv_base + self.window_size) % self.max_seq
        if self.recv_base <= window_end:
            return self.recv_base <= seq < window_end
        else:
            return seq >= self.recv_base or seq < window_end
    
    def is_finished(self) -> bool:
        return self.state == TransportState.FINISHED


def compare_protocols(data_size: int = 10, 
                      loss_prob: float = 0.1) -> Dict[str, TransportStats]:
    """
    Compare the three protocols under similar conditions.
    Returns statistics for each protocol.
    """
    import random
    
    # Create test data
    test_data = [f"packet_{i}".encode() for i in range(data_size)]
    results = {}
    
    # Test Stop-and-Wait
    saw = StopAndWait(timeout=0.1)
    saw.send(test_data.copy())
    
    while not saw.is_finished():
        packet = saw.get_next_packet()
        if packet:
            # Simulate transmission with loss
            if random.random() > loss_prob:
                saw.receive_ack(packet[0])
    
    results['stop_and_wait'] = saw.stats
    
    # Test Go-Back-N
    gbn = GoBackN(window_size=4, timeout=0.1)
    gbn.send(test_data.copy())
    
    while not gbn.is_finished():
        packet = gbn.get_next_packet()
        if packet:
            if random.random() > loss_prob:
                gbn.receive_ack((packet[0] + 1) % gbn.max_seq)
    
    results['go_back_n'] = gbn.stats
    
    # Test Selective Repeat
    sr = SelectiveRepeat(window_size=4, timeout=0.1)
    sr.send(test_data.copy())
    
    while not sr.is_finished():
        packet = sr.get_next_packet()
        if packet:
            if random.random() > loss_prob:
                sr.receive_ack(packet[0])
    
    results['selective_repeat'] = sr.stats
    
    return results


# Testing
if __name__ == "__main__":
    print("=" * 60)
    print("Reliable Transport Protocol Tests")
    print("=" * 60)
    
    # Test 1: Stop-and-Wait
    print("\n1. Stop-and-Wait test:")
    saw = StopAndWait(timeout=0.5)
    test_data = [f"packet_{i}".encode() for i in range(5)]
    saw.send(test_data)
    
    packets_transferred = 0
    while not saw.is_finished():
        packet = saw.get_next_packet()
        if packet:
            print(f"   Sent packet seq={packet[0]}")
            saw.receive_ack(packet[0])
            packets_transferred += 1
    
    print(f"   Transferred: {packets_transferred} packets")
    print(f"   Efficiency: {saw.stats.efficiency:.2%}")
    
    # Test 2: Go-Back-N
    print("\n2. Go-Back-N test:")
    gbn = GoBackN(window_size=3, timeout=0.5)
    gbn.send([f"data_{i}".encode() for i in range(8)])
    
    count = 0
    while not gbn.is_finished() and count < 20:
        packet = gbn.get_next_packet()
        if packet:
            print(f"   Sent seq={packet[0]}")
            # Simulate cumulative ACK
            gbn.receive_ack((packet[0] + 1) % gbn.max_seq)
        count += 1
    
    print(f"   Packets sent: {gbn.stats.packets_sent}")
    print(f"   ACKs received: {gbn.stats.acks_received}")
    
    # Test 3: Selective Repeat
    print("\n3. Selective Repeat test:")
    sr = SelectiveRepeat(window_size=4, timeout=0.5)
    sr.send([f"data_{i}".encode() for i in range(8)])
    
    count = 0
    while not sr.is_finished() and count < 20:
        packet = sr.get_next_packet()
        if packet:
            print(f"   Sent seq={packet[0]}")
            sr.receive_ack(packet[0])
        count += 1
    
    print(f"   Packets sent: {sr.stats.packets_sent}")
    print(f"   ACKs received: {sr.stats.acks_received}")
    
    print("\n" + "=" * 60)
