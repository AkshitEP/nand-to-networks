"""
HDL Primitives - NAND and DFF

These are the only two primitive gates in our system. All other gates
and components are built from these primitives.

NAND (Not-AND) is the universal gate for combinational logic.
DFF (D Flip-Flop) is the primitive for sequential logic.
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field


@dataclass
class Pin:
    """Represents a single pin (input or output) on a chip."""
    name: str
    width: int = 1  # 1 for single bit, 16 for bus
    value: int = 0
    
    def get_bit(self, index: int = 0) -> int:
        """Get a specific bit from the pin value."""
        if index >= self.width:
            raise IndexError(f"Bit index {index} out of range for width {self.width}")
        return (self.value >> index) & 1
    
    def set_bit(self, index: int, bit: int) -> None:
        """Set a specific bit in the pin value."""
        if index >= self.width:
            raise IndexError(f"Bit index {index} out of range for width {self.width}")
        if bit:
            self.value |= (1 << index)
        else:
            self.value &= ~(1 << index)
    
    def __repr__(self) -> str:
        if self.width == 1:
            return f"Pin({self.name}={self.value})"
        return f"Pin({self.name}[{self.width}]={bin(self.value)})"


class Chip(ABC):
    """
    Abstract base class for all chips.
    
    A chip has:
    - Input pins
    - Output pins
    - Internal parts (other chips)
    - Logic to compute outputs from inputs
    """
    
    def __init__(self, name: str):
        self.name = name
        self.inputs: Dict[str, Pin] = {}
        self.outputs: Dict[str, Pin] = {}
        self.parts: List['Chip'] = []
        self._dirty = True  # Needs recalculation
    
    def add_input(self, name: str, width: int = 1) -> Pin:
        """Add an input pin to the chip."""
        pin = Pin(name, width)
        self.inputs[name] = pin
        return pin
    
    def add_output(self, name: str, width: int = 1) -> Pin:
        """Add an output pin to the chip."""
        pin = Pin(name, width)
        self.outputs[name] = pin
        return pin
    
    def set_input(self, name: str, value: int) -> None:
        """Set the value of an input pin."""
        if name not in self.inputs:
            raise KeyError(f"Unknown input pin: {name}")
        self.inputs[name].value = value
        self._dirty = True
    
    def get_output(self, name: str) -> int:
        """Get the value of an output pin."""
        if self._dirty:
            self.evaluate()
        if name not in self.outputs:
            raise KeyError(f"Unknown output pin: {name}")
        return self.outputs[name].value
    
    @abstractmethod
    def evaluate(self) -> None:
        """Compute output values from input values."""
        pass
    
    def __repr__(self) -> str:
        inputs = ", ".join(f"{k}={v.value}" for k, v in self.inputs.items())
        outputs = ", ".join(f"{k}={v.value}" for k, v in self.outputs.items())
        return f"{self.name}({inputs}) -> ({outputs})"


class NAND(Chip):
    """
    NAND Gate - The Universal Gate
    
    Truth Table:
    | a | b | out |
    |---|---|-----|
    | 0 | 0 |  1  |
    | 0 | 1 |  1  |
    | 1 | 0 |  1  |
    | 1 | 1 |  0  |
    
    NAND can be used to build any other combinational logic gate.
    This is a primitive - it's not built from other gates.
    """
    
    def __init__(self):
        super().__init__("NAND")
        self.add_input("a")
        self.add_input("b")
        self.add_output("out")
    
    def evaluate(self) -> None:
        """Compute NAND: out = NOT(a AND b)"""
        a = self.inputs["a"].value
        b = self.inputs["b"].value
        # NAND operation: output is 0 only when both inputs are 1
        self.outputs["out"].value = 0 if (a and b) else 1
        self._dirty = False


class DFF(Chip):
    """
    D Flip-Flop - Sequential Logic Primitive
    
    A clocked memory element that captures input on clock edge.
    
    On each clock tick:
    - out(t) = in(t-1)
    
    The DFF "remembers" its input from the previous clock cycle.
    This is the primitive for all sequential (stateful) logic.
    """
    
    def __init__(self):
        super().__init__("DFF")
        self.add_input("in")
        self.add_output("out")
        self._state = 0  # Current stored value
        self._next_state = 0  # Value to store on next tick
    
    def evaluate(self) -> None:
        """Update next state from input."""
        self._next_state = self.inputs["in"].value
        self.outputs["out"].value = self._state
        self._dirty = False
    
    def tick(self) -> None:
        """
        Called on clock tick - captures current input.
        This represents the rising edge of the clock.
        """
        self._next_state = self.inputs["in"].value
    
    def tock(self) -> None:
        """
        Called on clock tock - updates output to captured value.
        This represents the falling edge of the clock.
        """
        self._state = self._next_state
        self.outputs["out"].value = self._state
        self._dirty = False


class BuiltinChip(Chip):
    """
    Base class for chips that are built from other chips (parts).
    This represents chips defined in HDL files.
    """
    
    def __init__(self, name: str):
        super().__init__(name)
        self.connections: List[Dict[str, Any]] = []
    
    def add_part(self, chip: Chip, connections: Dict[str, str]) -> None:
        """
        Add an internal part with its connections.
        
        Args:
            chip: The chip instance to add as a part
            connections: Mapping of part pins to chip pins
                        e.g., {"a": "in", "out": "out"} means
                        part.a connects to chip.in, part.out connects to chip.out
        """
        self.parts.append(chip)
        self.connections.append(connections)
    
    def evaluate(self) -> None:
        """
        Evaluate all internal parts in topological order.
        For combinational logic, one pass through parts is sufficient
        if parts are ordered correctly.
        """
        # Create a map of internal wire values
        wires: Dict[str, int] = {}
        
        # Initialize wires from input pins
        for name, pin in self.inputs.items():
            wires[name] = pin.value
        
        # Evaluate each part
        for part, conn in zip(self.parts, self.connections):
            # Set part inputs from wires
            for part_pin, wire_name in conn.items():
                if part_pin in part.inputs:
                    # Handle bus indexing [i] and slicing [i..j]
                    wire_name, value = self._resolve_wire(wire_name, wires)
                    part.set_input(part_pin, value)
            
            # Evaluate the part
            part.evaluate()
            
            # Read part outputs to wires
            for part_pin, wire_name in conn.items():
                if part_pin in part.outputs:
                    # Remove any indexing from wire name for storage
                    base_name = wire_name.split('[')[0]
                    wires[base_name] = part.get_output(part_pin)
        
        # Set output pins from wires
        for name, pin in self.outputs.items():
            if name in wires:
                pin.value = wires[name]
        
        self._dirty = False
    
    def _resolve_wire(self, wire_spec: str, wires: Dict[str, int]) -> tuple:
        """
        Resolve a wire specification that may include indexing.
        
        Examples:
            "a" -> ("a", wires["a"])
            "a[0]" -> ("a", bit 0 of wires["a"])
            "a[0..7]" -> ("a", bits 0-7 of wires["a"])
            "true" -> ("true", 1)
            "false" -> ("false", 0)
        """
        # Handle constants
        if wire_spec == "true":
            return ("true", 1)
        if wire_spec == "false":
            return ("false", 0)
        
        # Handle indexing
        if '[' in wire_spec:
            base_name = wire_spec.split('[')[0]
            index_part = wire_spec.split('[')[1].rstrip(']')
            
            if '..' in index_part:
                # Range indexing [i..j]
                start, end = map(int, index_part.split('..'))
                value = wires.get(base_name, 0)
                mask = ((1 << (end - start + 1)) - 1) << start
                return (wire_spec, (value & mask) >> start)
            else:
                # Single bit indexing [i]
                index = int(index_part)
                value = wires.get(base_name, 0)
                return (wire_spec, (value >> index) & 1)
        
        return (wire_spec, wires.get(wire_spec, 0))


# ============================================================================
# Basic Gates Built from NAND
# ============================================================================

class Not(BuiltinChip):
    """
    NOT Gate (Inverter)
    
    Implementation: NAND(a, a)
    
    | in | out |
    |----|-----|
    | 0  |  1  |
    | 1  |  0  |
    """
    
    def __init__(self):
        super().__init__("Not")
        self.add_input("in")
        self.add_output("out")
    
    def evaluate(self) -> None:
        a = self.inputs["in"].value
        # NOT using NAND: NAND(a, a) = NOT(a AND a) = NOT(a)
        self.outputs["out"].value = 0 if a else 1
        self._dirty = False


class And(BuiltinChip):
    """
    AND Gate
    
    Implementation: NOT(NAND(a, b))
    
    | a | b | out |
    |---|---|-----|
    | 0 | 0 |  0  |
    | 0 | 1 |  0  |
    | 1 | 0 |  0  |
    | 1 | 1 |  1  |
    """
    
    def __init__(self):
        super().__init__("And")
        self.add_input("a")
        self.add_input("b")
        self.add_output("out")
    
    def evaluate(self) -> None:
        a = self.inputs["a"].value
        b = self.inputs["b"].value
        self.outputs["out"].value = 1 if (a and b) else 0
        self._dirty = False


class Or(BuiltinChip):
    """
    OR Gate
    
    Implementation: NAND(NOT(a), NOT(b))
    
    | a | b | out |
    |---|---|-----|
    | 0 | 0 |  0  |
    | 0 | 1 |  1  |
    | 1 | 0 |  1  |
    | 1 | 1 |  1  |
    """
    
    def __init__(self):
        super().__init__("Or")
        self.add_input("a")
        self.add_input("b")
        self.add_output("out")
    
    def evaluate(self) -> None:
        a = self.inputs["a"].value
        b = self.inputs["b"].value
        self.outputs["out"].value = 1 if (a or b) else 0
        self._dirty = False


class Xor(BuiltinChip):
    """
    XOR Gate (Exclusive OR)
    
    Implementation: OR(AND(a, NOT(b)), AND(NOT(a), b))
    
    | a | b | out |
    |---|---|-----|
    | 0 | 0 |  0  |
    | 0 | 1 |  1  |
    | 1 | 0 |  1  |
    | 1 | 1 |  0  |
    """
    
    def __init__(self):
        super().__init__("Xor")
        self.add_input("a")
        self.add_input("b")
        self.add_output("out")
    
    def evaluate(self) -> None:
        a = self.inputs["a"].value
        b = self.inputs["b"].value
        self.outputs["out"].value = 1 if (a != b) else 0
        self._dirty = False


class Mux(BuiltinChip):
    """
    Multiplexor (2-to-1)
    
    Selects between two inputs based on selector bit.
    If sel=0, output a; if sel=1, output b.
    
    Implementation: OR(AND(a, NOT(sel)), AND(b, sel))
    
    | a | b | sel | out |
    |---|---|-----|-----|
    | 0 | 0 |  0  |  0  |
    | 0 | 1 |  0  |  0  |
    | 1 | 0 |  0  |  1  |
    | 1 | 1 |  0  |  1  |
    | 0 | 0 |  1  |  0  |
    | 0 | 1 |  1  |  1  |
    | 1 | 0 |  1  |  0  |
    | 1 | 1 |  1  |  1  |
    """
    
    def __init__(self):
        super().__init__("Mux")
        self.add_input("a")
        self.add_input("b")
        self.add_input("sel")
        self.add_output("out")
    
    def evaluate(self) -> None:
        a = self.inputs["a"].value
        b = self.inputs["b"].value
        sel = self.inputs["sel"].value
        self.outputs["out"].value = b if sel else a
        self._dirty = False


class DMux(BuiltinChip):
    """
    Demultiplexor (1-to-2)
    
    Routes input to one of two outputs based on selector.
    If sel=0, {a=in, b=0}; if sel=1, {a=0, b=in}.
    
    | in | sel | a | b |
    |----|-----|---|---|
    |  0 |  0  | 0 | 0 |
    |  0 |  1  | 0 | 0 |
    |  1 |  0  | 1 | 0 |
    |  1 |  1  | 0 | 1 |
    """
    
    def __init__(self):
        super().__init__("DMux")
        self.add_input("in")
        self.add_input("sel")
        self.add_output("a")
        self.add_output("b")
    
    def evaluate(self) -> None:
        in_val = self.inputs["in"].value
        sel = self.inputs["sel"].value
        if sel:
            self.outputs["a"].value = 0
            self.outputs["b"].value = in_val
        else:
            self.outputs["a"].value = in_val
            self.outputs["b"].value = 0
        self._dirty = False


# ============================================================================
# Multi-bit Variants (16-bit buses)
# ============================================================================

class Not16(BuiltinChip):
    """16-bit NOT gate - applies NOT to each bit."""
    
    def __init__(self):
        super().__init__("Not16")
        self.add_input("in", 16)
        self.add_output("out", 16)
    
    def evaluate(self) -> None:
        in_val = self.inputs["in"].value & 0xFFFF
        self.outputs["out"].value = (~in_val) & 0xFFFF
        self._dirty = False


class And16(BuiltinChip):
    """16-bit AND gate - applies AND to each pair of bits."""
    
    def __init__(self):
        super().__init__("And16")
        self.add_input("a", 16)
        self.add_input("b", 16)
        self.add_output("out", 16)
    
    def evaluate(self) -> None:
        a = self.inputs["a"].value & 0xFFFF
        b = self.inputs["b"].value & 0xFFFF
        self.outputs["out"].value = a & b
        self._dirty = False


class Or16(BuiltinChip):
    """16-bit OR gate - applies OR to each pair of bits."""
    
    def __init__(self):
        super().__init__("Or16")
        self.add_input("a", 16)
        self.add_input("b", 16)
        self.add_output("out", 16)
    
    def evaluate(self) -> None:
        a = self.inputs["a"].value & 0xFFFF
        b = self.inputs["b"].value & 0xFFFF
        self.outputs["out"].value = a | b
        self._dirty = False


class Mux16(BuiltinChip):
    """16-bit multiplexor - selects between two 16-bit inputs."""
    
    def __init__(self):
        super().__init__("Mux16")
        self.add_input("a", 16)
        self.add_input("b", 16)
        self.add_input("sel")
        self.add_output("out", 16)
    
    def evaluate(self) -> None:
        a = self.inputs["a"].value & 0xFFFF
        b = self.inputs["b"].value & 0xFFFF
        sel = self.inputs["sel"].value
        self.outputs["out"].value = b if sel else a
        self._dirty = False


class Or8Way(BuiltinChip):
    """8-way OR - outputs 1 if any of 8 input bits is 1."""
    
    def __init__(self):
        super().__init__("Or8Way")
        self.add_input("in", 8)
        self.add_output("out")
    
    def evaluate(self) -> None:
        in_val = self.inputs["in"].value & 0xFF
        self.outputs["out"].value = 1 if in_val else 0
        self._dirty = False


class Mux4Way16(BuiltinChip):
    """4-way 16-bit multiplexor - selects one of 4 16-bit inputs."""
    
    def __init__(self):
        super().__init__("Mux4Way16")
        self.add_input("a", 16)
        self.add_input("b", 16)
        self.add_input("c", 16)
        self.add_input("d", 16)
        self.add_input("sel", 2)
        self.add_output("out", 16)
    
    def evaluate(self) -> None:
        inputs = [
            self.inputs["a"].value & 0xFFFF,
            self.inputs["b"].value & 0xFFFF,
            self.inputs["c"].value & 0xFFFF,
            self.inputs["d"].value & 0xFFFF,
        ]
        sel = self.inputs["sel"].value & 0x3
        self.outputs["out"].value = inputs[sel]
        self._dirty = False


class Mux8Way16(BuiltinChip):
    """8-way 16-bit multiplexor - selects one of 8 16-bit inputs."""
    
    def __init__(self):
        super().__init__("Mux8Way16")
        self.add_input("a", 16)
        self.add_input("b", 16)
        self.add_input("c", 16)
        self.add_input("d", 16)
        self.add_input("e", 16)
        self.add_input("f", 16)
        self.add_input("g", 16)
        self.add_input("h", 16)
        self.add_input("sel", 3)
        self.add_output("out", 16)
    
    def evaluate(self) -> None:
        inputs = [
            self.inputs["a"].value & 0xFFFF,
            self.inputs["b"].value & 0xFFFF,
            self.inputs["c"].value & 0xFFFF,
            self.inputs["d"].value & 0xFFFF,
            self.inputs["e"].value & 0xFFFF,
            self.inputs["f"].value & 0xFFFF,
            self.inputs["g"].value & 0xFFFF,
            self.inputs["h"].value & 0xFFFF,
        ]
        sel = self.inputs["sel"].value & 0x7
        self.outputs["out"].value = inputs[sel]
        self._dirty = False


class DMux4Way(BuiltinChip):
    """4-way demultiplexor - routes input to one of 4 outputs."""
    
    def __init__(self):
        super().__init__("DMux4Way")
        self.add_input("in")
        self.add_input("sel", 2)
        self.add_output("a")
        self.add_output("b")
        self.add_output("c")
        self.add_output("d")
    
    def evaluate(self) -> None:
        in_val = self.inputs["in"].value
        sel = self.inputs["sel"].value & 0x3
        outputs = [0, 0, 0, 0]
        outputs[sel] = in_val
        self.outputs["a"].value = outputs[0]
        self.outputs["b"].value = outputs[1]
        self.outputs["c"].value = outputs[2]
        self.outputs["d"].value = outputs[3]
        self._dirty = False


class DMux8Way(BuiltinChip):
    """8-way demultiplexor - routes input to one of 8 outputs."""
    
    def __init__(self):
        super().__init__("DMux8Way")
        self.add_input("in")
        self.add_input("sel", 3)
        self.add_output("a")
        self.add_output("b")
        self.add_output("c")
        self.add_output("d")
        self.add_output("e")
        self.add_output("f")
        self.add_output("g")
        self.add_output("h")
    
    def evaluate(self) -> None:
        in_val = self.inputs["in"].value
        sel = self.inputs["sel"].value & 0x7
        outputs = [0, 0, 0, 0, 0, 0, 0, 0]
        outputs[sel] = in_val
        self.outputs["a"].value = outputs[0]
        self.outputs["b"].value = outputs[1]
        self.outputs["c"].value = outputs[2]
        self.outputs["d"].value = outputs[3]
        self.outputs["e"].value = outputs[4]
        self.outputs["f"].value = outputs[5]
        self.outputs["g"].value = outputs[6]
        self.outputs["h"].value = outputs[7]
        self._dirty = False


# Export all gate classes
BUILTIN_CHIPS = {
    'NAND': NAND,
    'DFF': DFF,
    'Not': Not,
    'And': And,
    'Or': Or,
    'Xor': Xor,
    'Mux': Mux,
    'DMux': DMux,
    'Not16': Not16,
    'And16': And16,
    'Or16': Or16,
    'Mux16': Mux16,
    'Or8Way': Or8Way,
    'Mux4Way16': Mux4Way16,
    'Mux8Way16': Mux8Way16,
    'DMux4Way': DMux4Way,
    'DMux8Way': DMux8Way,
}
