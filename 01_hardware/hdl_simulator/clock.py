"""
Clock - Simulates clock signal for sequential logic

The clock provides timing for sequential chips like DFF and registers.
It alternates between two states:
- Tick: Rising edge (0→1)
- Tock: Falling edge (1→0)

Sequential chips capture input on tick and update output on tock.
"""

from typing import List, Callable
from dataclasses import dataclass, field


@dataclass
class Clock:
    """
    Global clock for sequential logic simulation.
    
    The clock maintains a cycle count and provides tick/tock
    methods to advance time.
    """
    
    cycle: int = 0
    phase: int = 0  # 0 = low, 1 = high
    _listeners: List[Callable] = field(default_factory=list)
    
    def add_listener(self, callback: Callable) -> None:
        """Add a callback to be called on each clock edge."""
        self._listeners.append(callback)
    
    def remove_listener(self, callback: Callable) -> None:
        """Remove a clock edge callback."""
        self._listeners.remove(callback)
    
    def tick(self) -> None:
        """
        Rising edge of clock.
        
        Sequential elements capture their inputs at this point.
        """
        self.phase = 1
        for listener in self._listeners:
            listener('tick')
    
    def tock(self) -> None:
        """
        Falling edge of clock.
        
        Sequential elements update their outputs after this point.
        """
        self.phase = 0
        self.cycle += 1
        for listener in self._listeners:
            listener('tock')
    
    def step(self) -> None:
        """Execute one complete clock cycle (tick then tock)."""
        self.tick()
        self.tock()
    
    def run(self, cycles: int) -> None:
        """Run the clock for a specified number of cycles."""
        for _ in range(cycles):
            self.step()
    
    def reset(self) -> None:
        """Reset the clock to initial state."""
        self.cycle = 0
        self.phase = 0
    
    def __repr__(self) -> str:
        phase_str = "HIGH" if self.phase else "LOW"
        return f"Clock(cycle={self.cycle}, phase={phase_str})"


class ClockedSimulator:
    """
    Simulator wrapper that handles clocked simulation.
    
    This class coordinates clock signals with chip evaluation,
    ensuring proper timing for sequential logic.
    """
    
    def __init__(self):
        self.clock = Clock()
        self.chips = []
    
    def register_chip(self, chip) -> None:
        """Register a chip to receive clock signals."""
        self.chips.append(chip)
    
    def tick(self) -> None:
        """Propagate tick to all registered chips."""
        self.clock.tick()
        for chip in self.chips:
            if hasattr(chip, 'tick'):
                chip.tick()
    
    def tock(self) -> None:
        """Propagate tock to all registered chips and evaluate."""
        self.clock.tock()
        for chip in self.chips:
            if hasattr(chip, 'tock'):
                chip.tock()
            chip.evaluate()
    
    def step(self) -> None:
        """Execute one complete clock cycle."""
        self.tick()
        self.tock()
    
    def run(self, cycles: int) -> None:
        """Run simulation for specified number of cycles."""
        for _ in range(cycles):
            self.step()


# Global clock instance for convenience
_global_clock = Clock()


def get_clock() -> Clock:
    """Get the global clock instance."""
    return _global_clock


def reset_clock() -> None:
    """Reset the global clock."""
    _global_clock.reset()


if __name__ == "__main__":
    # Demo clock operation
    clock = Clock()
    
    def clock_callback(edge):
        print(f"  Clock edge: {edge}, {clock}")
    
    clock.add_listener(clock_callback)
    
    print("Clock Demo:")
    print("Running 3 cycles...")
    clock.run(3)
    print(f"Final state: {clock}")
