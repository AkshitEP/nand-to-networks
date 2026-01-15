"""
HDL Simulator - Simulates Hardware Descriptions

The simulator takes parsed chip definitions and simulates their behavior.
It handles:
- Loading chip definitions from HDL files
- Creating chip instances
- Evaluating combinational logic
- Clocked evaluation for sequential logic
- Running test scripts
"""

import os
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from pathlib import Path

from .parser import parse_file, parse_string, ChipDef, PinRef, Connection, PartInstance
from .primitives import (
    Chip, NAND, DFF, BuiltinChip, Pin, BUILTIN_CHIPS,
    Not, And, Or, Xor, Mux, DMux,
    Not16, And16, Or16, Mux16, Or8Way,
    Mux4Way16, Mux8Way16, DMux4Way, DMux8Way
)


class SimulatedChip(Chip):
    """
    A chip simulated from its HDL definition.
    
    This class creates chip instances from parsed ChipDef AST nodes,
    instantiating internal parts and wiring them together.
    """
    
    def __init__(self, chip_def: ChipDef, chip_registry: 'ChipRegistry'):
        super().__init__(chip_def.name)
        self.chip_def = chip_def
        self.registry = chip_registry
        
        # Create input pins
        for pin in chip_def.inputs:
            self.add_input(pin.name, pin.width)
        
        # Create output pins
        for pin in chip_def.outputs:
            self.add_output(pin.name, pin.width)
        
        # Internal wires (for connections between parts)
        self.wires: Dict[str, int] = {}
        
        # Instantiate parts
        self.part_instances: List[Tuple[Chip, List[Connection]]] = []
        for part in chip_def.parts:
            part_chip = chip_registry.create_chip(part.chip_name)
            self.part_instances.append((part_chip, part.connections))
    
    def evaluate(self) -> None:
        """Evaluate the chip by propagating values through all parts."""
        # Copy input values to wires
        for name, pin in self.inputs.items():
            self.wires[name] = pin.value
        
        # Evaluate each part
        for part_chip, connections in self.part_instances:
            # Set part inputs from wires
            for conn in connections:
                if conn.part_pin in part_chip.inputs:
                    value = self._read_pin_ref(conn.chip_pin)
                    part_chip.set_input(conn.part_pin, value)
            
            # Evaluate the part
            part_chip.evaluate()
            
            # Read part outputs to wires
            for conn in connections:
                if conn.part_pin in part_chip.outputs:
                    value = part_chip.get_output(conn.part_pin)
                    self._write_pin_ref(conn.chip_pin, value)
        
        # Copy wire values to outputs
        for name, pin in self.outputs.items():
            if name in self.wires:
                pin.value = self.wires[name]
        
        self._dirty = False
    
    def tick(self) -> None:
        """Clock tick - for sequential chips."""
        for part_chip, _ in self.part_instances:
            if hasattr(part_chip, 'tick'):
                part_chip.tick()
    
    def tock(self) -> None:
        """Clock tock - for sequential chips."""
        for part_chip, _ in self.part_instances:
            if hasattr(part_chip, 'tock'):
                part_chip.tock()
        self.evaluate()
    
    def _read_pin_ref(self, ref: PinRef) -> int:
        """Read value from a pin reference (handles constants and indexing)."""
        if ref.name == "true":
            return 1
        if ref.name == "false":
            return 0
        
        value = self.wires.get(ref.name, 0)
        
        if ref.start_bit is not None:
            if ref.end_bit is not None:
                # Range: [start..end]
                mask = ((1 << (ref.end_bit - ref.start_bit + 1)) - 1)
                return (value >> ref.start_bit) & mask
            else:
                # Single bit: [index]
                return (value >> ref.start_bit) & 1
        
        return value
    
    def _write_pin_ref(self, ref: PinRef, new_value: int) -> None:
        """Write value to a pin reference (handles indexing)."""
        if ref.name in ("true", "false"):
            return  # Can't write to constants
        
        if ref.start_bit is not None:
            # Partial write
            current = self.wires.get(ref.name, 0)
            if ref.end_bit is not None:
                # Range write
                width = ref.end_bit - ref.start_bit + 1
                mask = ((1 << width) - 1) << ref.start_bit
                current = current & ~mask
                current = current | ((new_value & ((1 << width) - 1)) << ref.start_bit)
            else:
                # Single bit write
                if new_value:
                    current = current | (1 << ref.start_bit)
                else:
                    current = current & ~(1 << ref.start_bit)
            self.wires[ref.name] = current
        else:
            self.wires[ref.name] = new_value


class ChipRegistry:
    """
    Registry of all available chips.
    
    Manages loading chip definitions from HDL files and creating chip instances.
    Handles both builtin chips and user-defined chips.
    """
    
    def __init__(self, search_paths: Optional[List[str]] = None):
        """
        Initialize registry.
        
        Args:
            search_paths: Directories to search for HDL files
        """
        self.search_paths = search_paths or []
        self.chip_defs: Dict[str, ChipDef] = {}
        self.builtin_chips = BUILTIN_CHIPS.copy()
    
    def add_search_path(self, path: str) -> None:
        """Add a directory to search for HDL files."""
        self.search_paths.append(path)
    
    def load_chip(self, name: str) -> Optional[ChipDef]:
        """
        Load a chip definition by name.
        
        First checks if it's a builtin, then searches for HDL file.
        """
        if name in self.builtin_chips:
            return None  # Builtin chips don't have ChipDef
        
        if name in self.chip_defs:
            return self.chip_defs[name]
        
        # Search for HDL file
        for search_path in self.search_paths:
            filepath = os.path.join(search_path, f"{name}.hdl")
            if os.path.exists(filepath):
                chip_def = parse_file(filepath)
                self.chip_defs[name] = chip_def
                return chip_def
        
        raise ValueError(f"Unknown chip: {name}")
    
    def load_from_string(self, source: str) -> ChipDef:
        """Load a chip definition from HDL source code."""
        chip_def = parse_string(source)
        self.chip_defs[chip_def.name] = chip_def
        return chip_def
    
    def load_from_file(self, filepath: str) -> ChipDef:
        """Load a chip definition from an HDL file."""
        chip_def = parse_file(filepath)
        self.chip_defs[chip_def.name] = chip_def
        return chip_def
    
    def create_chip(self, name: str) -> Chip:
        """
        Create an instance of a chip by name.
        
        Returns a new chip instance ready for simulation.
        """
        # Check builtin chips first
        if name in self.builtin_chips:
            return self.builtin_chips[name]()
        
        # Load and create from definition
        chip_def = self.load_chip(name)
        if chip_def is None:
            raise ValueError(f"No definition found for chip: {name}")
        
        return SimulatedChip(chip_def, self)
    
    def register_builtin(self, name: str, chip_class: type) -> None:
        """Register a new builtin chip class."""
        self.builtin_chips[name] = chip_class


class HDLSimulator:
    """
    Main simulator class - provides high-level interface for HDL simulation.
    
    Usage:
        sim = HDLSimulator()
        sim.load("path/to/chips")
        
        and_chip = sim.create("And")
        and_chip.set_input("a", 1)
        and_chip.set_input("b", 1)
        and_chip.evaluate()
        print(and_chip.get_output("out"))  # 1
    """
    
    def __init__(self):
        self.registry = ChipRegistry()
    
    def load(self, path: str) -> None:
        """Add a directory to the search path for HDL files."""
        self.registry.add_search_path(path)
    
    def load_file(self, filepath: str) -> ChipDef:
        """Load a specific HDL file."""
        return self.registry.load_from_file(filepath)
    
    def load_string(self, source: str) -> ChipDef:
        """Load HDL from a string."""
        return self.registry.load_from_string(source)
    
    def create(self, name: str) -> Chip:
        """Create an instance of a chip."""
        return self.registry.create_chip(name)
    
    def test_chip(self, chip: Chip, test_cases: List[Dict[str, int]]) -> List[Dict[str, Any]]:
        """
        Run test cases on a chip.
        
        Args:
            chip: The chip to test
            test_cases: List of dicts mapping input names to values,
                       plus expected outputs
        
        Returns:
            List of result dicts with actual outputs and pass/fail status
        """
        results = []
        
        for i, test in enumerate(test_cases):
            # Separate inputs from expected outputs
            inputs = {}
            expected = {}
            for key, value in test.items():
                if key.startswith('expected_'):
                    expected[key[9:]] = value  # Remove 'expected_' prefix
                else:
                    inputs[key] = value
            
            # Set inputs
            for name, value in inputs.items():
                chip.set_input(name, value)
            
            # Evaluate
            chip.evaluate()
            
            # Check outputs
            actual = {}
            passed = True
            for name in chip.outputs:
                actual[name] = chip.get_output(name)
                if name in expected and actual[name] != expected[name]:
                    passed = False
            
            results.append({
                'test_num': i + 1,
                'inputs': inputs,
                'expected': expected,
                'actual': actual,
                'passed': passed
            })
        
        return results


# Convenience function for quick testing
def simulate(hdl_source: str, inputs: Dict[str, int]) -> Dict[str, int]:
    """
    Quick simulation of an HDL chip with given inputs.
    
    Args:
        hdl_source: HDL source code defining the chip
        inputs: Dictionary of input pin values
    
    Returns:
        Dictionary of output pin values
    """
    sim = HDLSimulator()
    chip_def = sim.load_string(hdl_source)
    chip = sim.create(chip_def.name)
    
    for name, value in inputs.items():
        chip.set_input(name, value)
    
    chip.evaluate()
    
    return {name: chip.get_output(name) for name in chip.outputs}


# Example usage
if __name__ == "__main__":
    print("=" * 60)
    print("HDL Simulator Demo")
    print("=" * 60)
    
    # Test builtin NAND
    print("\n1. Testing builtin NAND gate:")
    sim = HDLSimulator()
    nand = sim.create("NAND")
    
    for a in [0, 1]:
        for b in [0, 1]:
            nand.set_input("a", a)
            nand.set_input("b", b)
            nand.evaluate()
            print(f"   NAND({a}, {b}) = {nand.get_output('out')}")
    
    # Test HDL-defined AND gate
    print("\n2. Testing custom AND gate (built from NAND):")
    and_hdl = """
    CHIP MyAnd {
        IN a, b;
        OUT out;
        
        PARTS:
        Nand(a=a, b=b, out=nandOut);
        Nand(a=nandOut, b=nandOut, out=out);
    }
    """
    
    result = simulate(and_hdl, {"a": 1, "b": 1})
    print(f"   MyAnd(1, 1) = {result['out']}")
    
    result = simulate(and_hdl, {"a": 1, "b": 0})
    print(f"   MyAnd(1, 0) = {result['out']}")
    
    # Test builtin And gate
    print("\n3. Testing builtin gates:")
    for gate_name in ['Not', 'And', 'Or', 'Xor']:
        gate = sim.create(gate_name)
        print(f"   {gate_name}: {gate}")
    
    print("\n" + "=" * 60)
    print("Simulation complete!")
