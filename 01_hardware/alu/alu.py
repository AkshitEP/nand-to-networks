"""
ALU (Arithmetic Logic Unit) Components

This module implements the arithmetic components from basic adders
up to the complete ALU. All components use the 16-bit architecture.

Components:
- HalfAdder: Adds two bits, produces sum and carry
- FullAdder: Adds three bits (including carry-in)
- Add16: 16-bit ripple-carry adder
- Inc16: 16-bit incrementer
- ALU: Complete arithmetic logic unit with multiple operations
"""

from typing import Tuple
from ..hdl_simulator.primitives import Chip, BuiltinChip


class HalfAdder(BuiltinChip):
    """
    Half Adder - Adds two single bits.
    
    Inputs: a, b
    Outputs: sum (a XOR b), carry (a AND b)
    
    Truth Table:
    | a | b | sum | carry |
    |---|---|-----|-------|
    | 0 | 0 |  0  |   0   |
    | 0 | 1 |  1  |   0   |
    | 1 | 0 |  1  |   0   |
    | 1 | 1 |  0  |   1   |
    
    Implementation:
        sum = a XOR b (produces 1 if exactly one input is 1)
        carry = a AND b (produces 1 if both inputs are 1)
    """
    
    def __init__(self):
        super().__init__("HalfAdder")
        self.add_input("a")
        self.add_input("b")
        self.add_output("sum")
        self.add_output("carry")
    
    def evaluate(self) -> None:
        a = self.inputs["a"].value
        b = self.inputs["b"].value
        self.outputs["sum"].value = a ^ b      # XOR
        self.outputs["carry"].value = a & b    # AND
        self._dirty = False


class FullAdder(BuiltinChip):
    """
    Full Adder - Adds three single bits (including carry-in).
    
    Inputs: a, b, c (carry-in)
    Outputs: sum, carry
    
    Truth Table:
    | a | b | c | sum | carry |
    |---|---|---|-----|-------|
    | 0 | 0 | 0 |  0  |   0   |
    | 0 | 0 | 1 |  1  |   0   |
    | 0 | 1 | 0 |  1  |   0   |
    | 0 | 1 | 1 |  0  |   1   |
    | 1 | 0 | 0 |  1  |   0   |
    | 1 | 0 | 1 |  0  |   1   |
    | 1 | 1 | 0 |  0  |   1   |
    | 1 | 1 | 1 |  1  |   1   |
    
    Implementation using two half adders:
        HalfAdder(a, b) -> sum1, carry1
        HalfAdder(sum1, c) -> sum, carry2
        carry = carry1 OR carry2
    """
    
    def __init__(self):
        super().__init__("FullAdder")
        self.add_input("a")
        self.add_input("b")
        self.add_input("c")  # carry-in
        self.add_output("sum")
        self.add_output("carry")
    
    def evaluate(self) -> None:
        a = self.inputs["a"].value
        b = self.inputs["b"].value
        c = self.inputs["c"].value
        
        # First half adder: a + b
        sum1 = a ^ b
        carry1 = a & b
        
        # Second half adder: sum1 + c
        self.outputs["sum"].value = sum1 ^ c
        carry2 = sum1 & c
        
        # Final carry: OR of both carries
        self.outputs["carry"].value = carry1 | carry2
        self._dirty = False


class Add16(BuiltinChip):
    """
    16-bit Adder - Adds two 16-bit numbers.
    
    Inputs: a[16], b[16]
    Outputs: out[16]
    
    Uses ripple-carry addition: carry propagates from LSB to MSB.
    Overflow is ignored (wraps around).
    
    Implementation: Chain of 16 full adders
        FullAdder(a[0], b[0], 0) -> out[0], c1
        FullAdder(a[1], b[1], c1) -> out[1], c2
        ...
        FullAdder(a[15], b[15], c15) -> out[15], (carry discarded)
    """
    
    def __init__(self):
        super().__init__("Add16")
        self.add_input("a", 16)
        self.add_input("b", 16)
        self.add_output("out", 16)
    
    def evaluate(self) -> None:
        a = self.inputs["a"].value & 0xFFFF
        b = self.inputs["b"].value & 0xFFFF
        
        result = 0
        carry = 0
        
        for i in range(16):
            bit_a = (a >> i) & 1
            bit_b = (b >> i) & 1
            
            # Full adder logic
            sum_bit = bit_a ^ bit_b ^ carry
            carry = (bit_a & bit_b) | (bit_a & carry) | (bit_b & carry)
            
            result |= (sum_bit << i)
        
        self.outputs["out"].value = result
        self._dirty = False


class Inc16(BuiltinChip):
    """
    16-bit Incrementer - Adds 1 to input.
    
    Inputs: in[16]
    Outputs: out[16] = in + 1
    
    Special case of Add16 where b = 0x0001.
    """
    
    def __init__(self):
        super().__init__("Inc16")
        self.add_input("in", 16)
        self.add_output("out", 16)
    
    def evaluate(self) -> None:
        in_val = self.inputs["in"].value & 0xFFFF
        self.outputs["out"].value = (in_val + 1) & 0xFFFF
        self._dirty = False


class ALU(BuiltinChip):
    """
    Arithmetic Logic Unit - The heart of the CPU.
    
    The ALU computes a function of two 16-bit inputs x and y,
    controlled by 6 input bits (control bits).
    
    Inputs:
        x[16], y[16]  - 16-bit data inputs
        zx            - Zero the x input
        nx            - Negate the x input
        zy            - Zero the y input
        ny            - Negate the y input
        f             - Function: 1=Add, 0=And
        no            - Negate the output
    
    Outputs:
        out[16]       - 16-bit output
        zr            - True if out=0
        ng            - True if out<0 (negative)
    
    Control Bit Combinations (selected operations):
    | zx | nx | zy | ny |  f | no |  out  |
    |----|----|----|----|----|-----|-------|
    |  1 |  0 |  1 |  0 |  1 |  0  |   0   |
    |  1 |  1 |  1 |  1 |  1 |  1  |   1   |
    |  1 |  1 |  1 |  0 |  1 |  0  |  -1   |
    |  0 |  0 |  1 |  1 |  0 |  0  |   x   |
    |  1 |  1 |  0 |  0 |  0 |  0  |   y   |
    |  0 |  0 |  1 |  1 |  0 |  1  |  !x   |
    |  1 |  1 |  0 |  0 |  0 |  1  |  !y   |
    |  0 |  0 |  1 |  1 |  1 |  1  |  -x   |
    |  1 |  1 |  0 |  0 |  1 |  1  |  -y   |
    |  0 |  1 |  1 |  1 |  1 |  1  |  x+1  |
    |  1 |  1 |  0 |  1 |  1 |  1  |  y+1  |
    |  0 |  0 |  1 |  1 |  1 |  0  |  x-1  |
    |  1 |  1 |  0 |  0 |  1 |  0  |  y-1  |
    |  0 |  0 |  0 |  0 |  1 |  0  |  x+y  |
    |  0 |  1 |  0 |  0 |  1 |  1  |  x-y  |
    |  0 |  0 |  0 |  1 |  1 |  1  |  y-x  |
    |  0 |  0 |  0 |  0 |  0 |  0  | x&y   |
    |  0 |  1 |  0 |  1 |  0 |  1  | x|y   |
    
    Implementation:
        1. If zx then x = 0
        2. If nx then x = !x
        3. If zy then y = 0
        4. If ny then y = !y
        5. If f then out = x + y, else out = x & y
        6. If no then out = !out
        7. Set zr = (out == 0)
        8. Set ng = (out < 0) i.e. out[15] == 1
    """
    
    def __init__(self):
        super().__init__("ALU")
        # Data inputs
        self.add_input("x", 16)
        self.add_input("y", 16)
        # Control inputs
        self.add_input("zx")
        self.add_input("nx")
        self.add_input("zy")
        self.add_input("ny")
        self.add_input("f")
        self.add_input("no")
        # Outputs
        self.add_output("out", 16)
        self.add_output("zr")
        self.add_output("ng")
    
    def evaluate(self) -> None:
        # Read inputs
        x = self.inputs["x"].value & 0xFFFF
        y = self.inputs["y"].value & 0xFFFF
        zx = self.inputs["zx"].value
        nx = self.inputs["nx"].value
        zy = self.inputs["zy"].value
        ny = self.inputs["ny"].value
        f = self.inputs["f"].value
        no = self.inputs["no"].value
        
        # Step 1: Zero x
        if zx:
            x = 0
        
        # Step 2: Negate x
        if nx:
            x = (~x) & 0xFFFF
        
        # Step 3: Zero y
        if zy:
            y = 0
        
        # Step 4: Negate y
        if ny:
            y = (~y) & 0xFFFF
        
        # Step 5: Compute function
        if f:
            out = (x + y) & 0xFFFF  # Add
        else:
            out = x & y  # And
        
        # Step 6: Negate output
        if no:
            out = (~out) & 0xFFFF
        
        # Step 7: Zero flag
        zr = 1 if out == 0 else 0
        
        # Step 8: Negative flag (check sign bit)
        ng = 1 if (out & 0x8000) else 0
        
        # Set outputs
        self.outputs["out"].value = out
        self.outputs["zr"].value = zr
        self.outputs["ng"].value = ng
        self._dirty = False
    
    def compute(self, x: int, y: int, control: str) -> Tuple[int, bool, bool]:
        """
        Convenience method to compute ALU operation.
        
        Args:
            x: First operand (16-bit)
            y: Second operand (16-bit)
            control: 6-bit control string, e.g., "010101"
        
        Returns:
            Tuple of (result, is_zero, is_negative)
        """
        if len(control) != 6:
            raise ValueError("Control must be 6 bits")
        
        self.set_input("x", x)
        self.set_input("y", y)
        self.set_input("zx", int(control[0]))
        self.set_input("nx", int(control[1]))
        self.set_input("zy", int(control[2]))
        self.set_input("ny", int(control[3]))
        self.set_input("f", int(control[4]))
        self.set_input("no", int(control[5]))
        
        self.evaluate()
        
        return (
            self.get_output("out"),
            bool(self.get_output("zr")),
            bool(self.get_output("ng"))
        )


# Convenience function to get ALU control bits for common operations
ALU_OPERATIONS = {
    "0":     "101010",  # 0
    "1":     "111111",  # 1
    "-1":    "111010",  # -1
    "x":     "001100",  # x
    "y":     "110000",  # y
    "!x":    "001101",  # NOT x
    "!y":    "110001",  # NOT y
    "-x":    "001111",  # -x
    "-y":    "110011",  # -y
    "x+1":   "011111",  # x + 1
    "y+1":   "110111",  # y + 1
    "x-1":   "001110",  # x - 1
    "y-1":   "110010",  # y - 1
    "x+y":   "000010",  # x + y
    "x-y":   "010011",  # x - y
    "y-x":   "000111",  # y - x
    "x&y":   "000000",  # x AND y
    "x|y":   "010101",  # x OR y
}


def get_alu_control(operation: str) -> str:
    """Get ALU control bits for a named operation."""
    if operation not in ALU_OPERATIONS:
        raise ValueError(f"Unknown ALU operation: {operation}")
    return ALU_OPERATIONS[operation]


# Testing
if __name__ == "__main__":
    print("=" * 60)
    print("ALU Component Tests")
    print("=" * 60)
    
    # Test HalfAdder
    print("\n1. HalfAdder Test:")
    ha = HalfAdder()
    for a in [0, 1]:
        for b in [0, 1]:
            ha.set_input("a", a)
            ha.set_input("b", b)
            ha.evaluate()
            print(f"   HalfAdder({a}, {b}) = sum:{ha.get_output('sum')}, carry:{ha.get_output('carry')}")
    
    # Test FullAdder
    print("\n2. FullAdder Test:")
    fa = FullAdder()
    for a in [0, 1]:
        for b in [0, 1]:
            for c in [0, 1]:
                fa.set_input("a", a)
                fa.set_input("b", b)
                fa.set_input("c", c)
                fa.evaluate()
                print(f"   FullAdder({a}, {b}, {c}) = sum:{fa.get_output('sum')}, carry:{fa.get_output('carry')}")
    
    # Test Add16
    print("\n3. Add16 Test:")
    add = Add16()
    test_cases = [(5, 3), (100, 200), (65535, 1), (32767, 1)]
    for a, b in test_cases:
        add.set_input("a", a)
        add.set_input("b", b)
        add.evaluate()
        result = add.get_output("out")
        print(f"   {a} + {b} = {result}")
    
    # Test ALU
    print("\n4. ALU Test:")
    alu = ALU()
    
    test_ops = [
        ("0", 42, 17),
        ("1", 42, 17),
        ("x", 42, 17),
        ("y", 42, 17),
        ("x+y", 42, 17),
        ("x-y", 42, 17),
        ("x&y", 0b1010, 0b1100),
        ("x|y", 0b1010, 0b1100),
    ]
    
    for op, x, y in test_ops:
        control = get_alu_control(op)
        result, zr, ng = alu.compute(x, y, control)
        print(f"   {op}({x}, {y}) = {result} (zr={zr}, ng={ng})")
    
    print("\n" + "=" * 60)
