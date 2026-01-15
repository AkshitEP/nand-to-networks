"""
Sequential Logic / Memory Components

This module implements the memory components from basic registers
up to complete RAM chips. All components use the 16-bit architecture.

Components:
- Bit: 1-bit register (DFF + Mux)
- Register: 16-bit register
- RAM8: 8-word RAM
- RAM64: 64-word RAM
- RAM512: 512-word RAM
- RAM4K: 4K-word RAM
- RAM16K: 16K-word RAM
- PC: Program Counter with inc/load/reset
"""

from typing import List
from ..hdl_simulator.primitives import Chip, BuiltinChip, DFF


class Bit(BuiltinChip):
    """
    1-bit Register - Stores a single bit.
    
    Inputs:
        in   - Input bit
        load - If 1, load input; if 0, maintain current value
    
    Outputs:
        out  - Current stored value
    
    Behavior:
        if load(t-1) then out(t) = in(t-1)
        else out(t) = out(t-1)
    
    Implementation:
        Mux(a=outPrev, b=in, sel=load) -> DFF -> out
    """
    
    def __init__(self):
        super().__init__("Bit")
        self.add_input("in")
        self.add_input("load")
        self.add_output("out")
        
        self._state = 0      # Current stored value
        self._next_state = 0  # Value to store on next tock
    
    def evaluate(self) -> None:
        self.outputs["out"].value = self._state
        self._dirty = False
    
    def tick(self) -> None:
        """Capture input on clock tick."""
        in_val = self.inputs["in"].value
        load = self.inputs["load"].value
        
        # Mux: if load, take input; else keep current
        if load:
            self._next_state = in_val
        else:
            self._next_state = self._state
    
    def tock(self) -> None:
        """Update output on clock tock."""
        self._state = self._next_state
        self.outputs["out"].value = self._state
        self._dirty = False


class Register(BuiltinChip):
    """
    16-bit Register - Stores a 16-bit word.
    
    Inputs:
        in[16] - 16-bit input
        load   - If 1, load input; if 0, maintain current value
    
    Outputs:
        out[16] - Current stored value
    
    Implementation: 16 Bit chips in parallel
    """
    
    def __init__(self):
        super().__init__("Register")
        self.add_input("in", 16)
        self.add_input("load")
        self.add_output("out", 16)
        
        self._state = 0
        self._next_state = 0
    
    def evaluate(self) -> None:
        self.outputs["out"].value = self._state
        self._dirty = False
    
    def tick(self) -> None:
        in_val = self.inputs["in"].value & 0xFFFF
        load = self.inputs["load"].value
        
        if load:
            self._next_state = in_val
        else:
            self._next_state = self._state
    
    def tock(self) -> None:
        self._state = self._next_state
        self.outputs["out"].value = self._state
        self._dirty = False


class RAM8(BuiltinChip):
    """
    8-word RAM - Stores 8 x 16-bit words.
    
    Inputs:
        in[16]    - 16-bit input data
        load      - Write enable
        address[3] - 3-bit address (selects one of 8 registers)
    
    Outputs:
        out[16]   - Data at selected address
    
    Behavior:
        if load then RAM[address] = in
        out = RAM[address]
    
    Implementation:
        Use DMux8Way to route load signal to correct register
        Use Mux8Way16 to select output from correct register
    """
    
    def __init__(self):
        super().__init__("RAM8")
        self.add_input("in", 16)
        self.add_input("load")
        self.add_input("address", 3)
        self.add_output("out", 16)
        
        self._memory = [0] * 8
        self._next_memory = [0] * 8
    
    def evaluate(self) -> None:
        address = self.inputs["address"].value & 0x7
        self.outputs["out"].value = self._memory[address]
        self._dirty = False
    
    def tick(self) -> None:
        in_val = self.inputs["in"].value & 0xFFFF
        load = self.inputs["load"].value
        address = self.inputs["address"].value & 0x7
        
        self._next_memory = self._memory.copy()
        if load:
            self._next_memory[address] = in_val
    
    def tock(self) -> None:
        self._memory = self._next_memory.copy()
        address = self.inputs["address"].value & 0x7
        self.outputs["out"].value = self._memory[address]
        self._dirty = False
    
    def dump(self) -> List[int]:
        """Return copy of all memory contents for debugging."""
        return self._memory.copy()


class RAM64(BuiltinChip):
    """
    64-word RAM - Stores 64 x 16-bit words.
    
    Inputs:
        in[16]    - 16-bit input data
        load      - Write enable
        address[6] - 6-bit address
    
    Implementation: 8 RAM8 chips
        address[5..3] selects which RAM8
        address[2..0] selects word within RAM8
    """
    
    def __init__(self):
        super().__init__("RAM64")
        self.add_input("in", 16)
        self.add_input("load")
        self.add_input("address", 6)
        self.add_output("out", 16)
        
        self._memory = [0] * 64
        self._next_memory = [0] * 64
    
    def evaluate(self) -> None:
        address = self.inputs["address"].value & 0x3F
        self.outputs["out"].value = self._memory[address]
        self._dirty = False
    
    def tick(self) -> None:
        in_val = self.inputs["in"].value & 0xFFFF
        load = self.inputs["load"].value
        address = self.inputs["address"].value & 0x3F
        
        self._next_memory = self._memory.copy()
        if load:
            self._next_memory[address] = in_val
    
    def tock(self) -> None:
        self._memory = self._next_memory.copy()
        address = self.inputs["address"].value & 0x3F
        self.outputs["out"].value = self._memory[address]
        self._dirty = False


class RAM512(BuiltinChip):
    """
    512-word RAM - Stores 512 x 16-bit words.
    
    Inputs:
        in[16]     - 16-bit input data
        load       - Write enable
        address[9] - 9-bit address
    
    Implementation: 8 RAM64 chips
    """
    
    def __init__(self):
        super().__init__("RAM512")
        self.add_input("in", 16)
        self.add_input("load")
        self.add_input("address", 9)
        self.add_output("out", 16)
        
        self._memory = [0] * 512
        self._next_memory = [0] * 512
    
    def evaluate(self) -> None:
        address = self.inputs["address"].value & 0x1FF
        self.outputs["out"].value = self._memory[address]
        self._dirty = False
    
    def tick(self) -> None:
        in_val = self.inputs["in"].value & 0xFFFF
        load = self.inputs["load"].value
        address = self.inputs["address"].value & 0x1FF
        
        self._next_memory = self._memory.copy()
        if load:
            self._next_memory[address] = in_val
    
    def tock(self) -> None:
        self._memory = self._next_memory.copy()
        address = self.inputs["address"].value & 0x1FF
        self.outputs["out"].value = self._memory[address]
        self._dirty = False


class RAM4K(BuiltinChip):
    """
    4K-word RAM - Stores 4096 x 16-bit words.
    
    Inputs:
        in[16]      - 16-bit input data
        load        - Write enable
        address[12] - 12-bit address
    
    Implementation: 8 RAM512 chips
    """
    
    def __init__(self):
        super().__init__("RAM4K")
        self.add_input("in", 16)
        self.add_input("load")
        self.add_input("address", 12)
        self.add_output("out", 16)
        
        self._memory = [0] * 4096
        self._next_memory = [0] * 4096
    
    def evaluate(self) -> None:
        address = self.inputs["address"].value & 0xFFF
        self.outputs["out"].value = self._memory[address]
        self._dirty = False
    
    def tick(self) -> None:
        in_val = self.inputs["in"].value & 0xFFFF
        load = self.inputs["load"].value
        address = self.inputs["address"].value & 0xFFF
        
        self._next_memory = self._memory.copy()
        if load:
            self._next_memory[address] = in_val
    
    def tock(self) -> None:
        self._memory = self._next_memory.copy()
        address = self.inputs["address"].value & 0xFFF
        self.outputs["out"].value = self._memory[address]
        self._dirty = False


class RAM16K(BuiltinChip):
    """
    16K-word RAM - Stores 16384 x 16-bit words.
    
    This is the main data memory for the Hack computer.
    
    Inputs:
        in[16]      - 16-bit input data
        load        - Write enable
        address[14] - 14-bit address
    
    Implementation: 4 RAM4K chips
    """
    
    def __init__(self):
        super().__init__("RAM16K")
        self.add_input("in", 16)
        self.add_input("load")
        self.add_input("address", 14)
        self.add_output("out", 16)
        
        self._memory = [0] * 16384
        self._next_memory = None  # Defer copy for efficiency
    
    def evaluate(self) -> None:
        address = self.inputs["address"].value & 0x3FFF
        self.outputs["out"].value = self._memory[address]
        self._dirty = False
    
    def tick(self) -> None:
        in_val = self.inputs["in"].value & 0xFFFF
        load = self.inputs["load"].value
        address = self.inputs["address"].value & 0x3FFF
        
        # Only copy if we need to write
        if load:
            if self._next_memory is None:
                self._next_memory = self._memory.copy()
            self._next_memory[address] = in_val
    
    def tock(self) -> None:
        if self._next_memory is not None:
            self._memory = self._next_memory
            self._next_memory = None
        address = self.inputs["address"].value & 0x3FFF
        self.outputs["out"].value = self._memory[address]
        self._dirty = False
    
    def load_program(self, program: List[int], start_address: int = 0) -> None:
        """Load a program into memory starting at given address."""
        for i, word in enumerate(program):
            if start_address + i < 16384:
                self._memory[start_address + i] = word & 0xFFFF


class PC(BuiltinChip):
    """
    Program Counter - 16-bit counter with load, increment, and reset.
    
    Inputs:
        in[16] - Value to load
        load   - Load in value
        inc    - Increment current value
        reset  - Reset to 0
    
    Outputs:
        out[16] - Current counter value
    
    Priority (highest to lowest): reset, load, inc
        if reset then out=0
        else if load then out=in
        else if inc then out=out+1
        else out=out
    
    The PC is essential for instruction sequencing:
    - Normal execution: inc=1 (advance to next instruction)
    - Jump: load=1, in=target (jump to address)
    - Reset: reset=1 (start from beginning)
    """
    
    def __init__(self):
        super().__init__("PC")
        self.add_input("in", 16)
        self.add_input("load")
        self.add_input("inc")
        self.add_input("reset")
        self.add_output("out", 16)
        
        self._value = 0
        self._next_value = 0
    
    def evaluate(self) -> None:
        self.outputs["out"].value = self._value
        self._dirty = False
    
    def tick(self) -> None:
        in_val = self.inputs["in"].value & 0xFFFF
        load = self.inputs["load"].value
        inc = self.inputs["inc"].value
        reset = self.inputs["reset"].value
        
        if reset:
            self._next_value = 0
        elif load:
            self._next_value = in_val
        elif inc:
            self._next_value = (self._value + 1) & 0xFFFF
        else:
            self._next_value = self._value
    
    def tock(self) -> None:
        self._value = self._next_value
        self.outputs["out"].value = self._value
        self._dirty = False


# Testing
if __name__ == "__main__":
    print("=" * 60)
    print("Memory Component Tests")
    print("=" * 60)
    
    # Test Bit
    print("\n1. Bit Register Test:")
    bit = Bit()
    
    # Load 1
    bit.set_input("in", 1)
    bit.set_input("load", 1)
    bit.tick()
    bit.tock()
    print(f"   After load 1: {bit.get_output('out')}")
    
    # Keep value (load=0)
    bit.set_input("in", 0)
    bit.set_input("load", 0)
    bit.tick()
    bit.tock()
    print(f"   After no-load with in=0: {bit.get_output('out')}")
    
    # Test Register
    print("\n2. 16-bit Register Test:")
    reg = Register()
    
    reg.set_input("in", 0xABCD)
    reg.set_input("load", 1)
    reg.tick()
    reg.tock()
    print(f"   After load 0xABCD: 0x{reg.get_output('out'):04X}")
    
    # Test RAM8
    print("\n3. RAM8 Test:")
    ram = RAM8()
    
    # Write to addresses 0, 3, 7
    for addr, val in [(0, 100), (3, 200), (7, 300)]:
        ram.set_input("address", addr)
        ram.set_input("in", val)
        ram.set_input("load", 1)
        ram.tick()
        ram.tock()
    
    # Read back
    ram.set_input("load", 0)
    for addr in [0, 3, 7]:
        ram.set_input("address", addr)
        ram.evaluate()
        print(f"   RAM[{addr}] = {ram.get_output('out')}")
    
    # Test PC
    print("\n4. Program Counter Test:")
    pc = PC()
    
    # Reset
    pc.set_input("reset", 1)
    pc.tick()
    pc.tock()
    print(f"   After reset: {pc.get_output('out')}")
    
    # Increment 3 times
    pc.set_input("reset", 0)
    pc.set_input("inc", 1)
    for i in range(3):
        pc.tick()
        pc.tock()
        print(f"   After inc {i+1}: {pc.get_output('out')}")
    
    # Load 100
    pc.set_input("inc", 0)
    pc.set_input("load", 1)
    pc.set_input("in", 100)
    pc.tick()
    pc.tock()
    print(f"   After load 100: {pc.get_output('out')}")
    
    print("\n" + "=" * 60)
