"""
CPU (Central Processing Unit) Implementation

The CPU is the heart of the Hack computer. It executes instructions
by fetching them from ROM, decoding them, and executing them using
the ALU, registers, and program counter.

The Hack CPU architecture:
- 16-bit data bus
- Two registers: A (address) and D (data)
- ALU with 6 control bits
- Program counter with inc/load/reset
- Supports A-instructions (load address) and C-instructions (compute)

Instruction formats:
- A-instruction: 0vvv vvvv vvvv vvvv (load 15-bit value into A)
- C-instruction: 111a cccc ccdd djjj (compute and optionally jump)
"""

from typing import Tuple, Optional
from dataclasses import dataclass

from ..hdl_simulator.primitives import BuiltinChip
from ..alu.alu import ALU
from ..memory.memory import Register, RAM16K, PC


@dataclass
class CPUState:
    """Snapshot of CPU state for debugging and testing."""
    pc: int
    a_register: int
    d_register: int
    instruction: int
    out_value: int
    write_mem: bool
    address_out: int


class CPU(BuiltinChip):
    """
    Central Processing Unit - Executes Hack machine instructions.
    
    Inputs:
        inM[16]      - Data from memory (M value, RAM[A])
        instruction[16] - Current instruction to execute
        reset        - Reset signal (restart from ROM[0])
    
    Outputs:
        outM[16]     - Value to write to memory
        writeM       - Write enable for memory
        addressM[15] - Memory address being accessed
        pc[15]       - Next instruction address
    
    The CPU:
    1. Fetches instruction from ROM[pc]
    2. Decodes instruction type (A or C)
    3. For A-instruction: loads value into A register
    4. For C-instruction: uses ALU to compute, updates registers, handles jumps
    5. Updates PC based on jump condition or increment
    """
    
    def __init__(self):
        super().__init__("CPU")
        
        # Inputs
        self.add_input("inM", 16)
        self.add_input("instruction", 16)
        self.add_input("reset")
        
        # Outputs
        self.add_output("outM", 16)
        self.add_output("writeM")
        self.add_output("addressM", 15)
        self.add_output("pc", 15)
        
        # Internal components
        self._a_register = 0
        self._d_register = 0
        self._pc = 0
        self._next_a = 0
        self._next_d = 0
        self._next_pc = 0
        
        # ALU for computation
        self._alu = ALU()
    
    def evaluate(self) -> None:
        """
        Execute one instruction cycle.
        
        This is a combinational evaluation - it computes what the
        outputs should be based on current inputs and register values.
        """
        inM = self.inputs["inM"].value & 0xFFFF
        instruction = self.inputs["instruction"].value & 0xFFFF
        reset = self.inputs["reset"].value
        
        # Decode instruction type
        is_c_instruction = (instruction >> 15) & 1
        
        # === A-instruction: 0vvvvvvvvvvvvvvv ===
        # Load 15-bit value into A register
        
        # === C-instruction: 111accccccdddjjj ===
        # Bits breakdown:
        #   [15:13] = 111 (C-instruction marker)
        #   [12]    = a (use M instead of A for ALU y input)
        #   [11:6]  = cccccc (ALU control bits: zx,nx,zy,ny,f,no)
        #   [5:3]   = ddd (destination: A, D, M)
        #   [2:0]   = jjj (jump condition)
        
        if is_c_instruction:
            # Parse C-instruction fields
            a_bit = (instruction >> 12) & 1
            comp = (instruction >> 6) & 0x3F  # 6 ALU control bits
            dest = (instruction >> 3) & 0x7    # 3 destination bits
            jump = instruction & 0x7           # 3 jump bits
            
            # Determine ALU y input: A register or Memory
            alu_y = inM if a_bit else self._a_register
            
            # Run ALU computation
            alu_control = [
                (comp >> 5) & 1,  # zx
                (comp >> 4) & 1,  # nx
                (comp >> 3) & 1,  # zy
                (comp >> 2) & 1,  # ny
                (comp >> 1) & 1,  # f
                comp & 1,          # no
            ]
            
            self._alu.set_input("x", self._d_register)
            self._alu.set_input("y", alu_y)
            self._alu.set_input("zx", alu_control[0])
            self._alu.set_input("nx", alu_control[1])
            self._alu.set_input("zy", alu_control[2])
            self._alu.set_input("ny", alu_control[3])
            self._alu.set_input("f", alu_control[4])
            self._alu.set_input("no", alu_control[5])
            self._alu.evaluate()
            
            alu_out = self._alu.get_output("out")
            alu_zr = self._alu.get_output("zr")  # Is output zero?
            alu_ng = self._alu.get_output("ng")  # Is output negative?
            
            # Determine destinations
            load_a = (dest >> 2) & 1  # d1: A register
            load_d = (dest >> 1) & 1  # d2: D register
            write_m = dest & 1        # d3: Memory
            
            # Update registers
            self._next_a = alu_out if load_a else self._a_register
            self._next_d = alu_out if load_d else self._d_register
            
            # Determine jump condition
            # jjj: j1=negative, j2=zero, j3=positive
            j1 = (jump >> 2) & 1  # Jump if negative
            j2 = (jump >> 1) & 1  # Jump if zero
            j3 = jump & 1         # Jump if positive
            
            is_negative = alu_ng
            is_zero = alu_zr
            is_positive = not (is_negative or is_zero)
            
            should_jump = (
                (j1 and is_negative) or
                (j2 and is_zero) or
                (j3 and is_positive)
            )
            
            # Outputs
            self.outputs["outM"].value = alu_out
            self.outputs["writeM"].value = write_m
            
            # PC logic
            if reset:
                self._next_pc = 0
            elif should_jump:
                self._next_pc = self._a_register  # Jump to address in A
            else:
                self._next_pc = (self._pc + 1) & 0x7FFF  # Increment
        
        else:
            # A-instruction: load value into A register
            self._next_a = instruction & 0x7FFF
            self._next_d = self._d_register  # D unchanged
            
            # No memory write for A-instruction
            self.outputs["outM"].value = 0
            self.outputs["writeM"].value = 0
            
            # PC increments
            if reset:
                self._next_pc = 0
            else:
                self._next_pc = (self._pc + 1) & 0x7FFF
        
        # Output current address (A register)
        self.outputs["addressM"].value = self._a_register & 0x7FFF
        self.outputs["pc"].value = self._pc & 0x7FFF
        
        self._dirty = False
    
    def tick(self) -> None:
        """Clock tick - capture next state."""
        self.evaluate()
    
    def tock(self) -> None:
        """Clock tock - update registers."""
        self._a_register = self._next_a
        self._d_register = self._next_d
        self._pc = self._next_pc
        self.outputs["pc"].value = self._pc & 0x7FFF
        self.outputs["addressM"].value = self._a_register & 0x7FFF
        self._dirty = False
    
    def get_state(self) -> CPUState:
        """Get current CPU state for debugging."""
        return CPUState(
            pc=self._pc,
            a_register=self._a_register,
            d_register=self._d_register,
            instruction=self.inputs["instruction"].value,
            out_value=self.outputs["outM"].value,
            write_mem=bool(self.outputs["writeM"].value),
            address_out=self.outputs["addressM"].value
        )
    
    def reset_state(self) -> None:
        """Reset CPU to initial state."""
        self._a_register = 0
        self._d_register = 0
        self._pc = 0
        self._next_a = 0
        self._next_d = 0
        self._next_pc = 0


class ROM32K(BuiltinChip):
    """
    32K Read-Only Memory - Stores the program to execute.
    
    Inputs:
        address[15] - 15-bit address
    
    Outputs:
        out[16]     - Instruction at address
    
    The ROM is read-only and loaded before execution begins.
    """
    
    def __init__(self):
        super().__init__("ROM32K")
        self.add_input("address", 15)
        self.add_output("out", 16)
        
        self._memory = [0] * 32768
    
    def evaluate(self) -> None:
        address = self.inputs["address"].value & 0x7FFF
        self.outputs["out"].value = self._memory[address]
        self._dirty = False
    
    def load_program(self, program: list) -> None:
        """Load a program (list of 16-bit instructions) into ROM."""
        for i, instruction in enumerate(program):
            if i < 32768:
                self._memory[i] = instruction & 0xFFFF
    
    def load_from_file(self, filepath: str) -> None:
        """Load a .hack file (binary instructions) into ROM."""
        with open(filepath, 'r') as f:
            program = []
            for line in f:
                line = line.strip()
                if line and not line.startswith('//'):
                    program.append(int(line, 2))
            self.load_program(program)


class Memory(BuiltinChip):
    """
    Memory - Complete data memory including screen and keyboard.
    
    Memory map:
        0x0000-0x3FFF: RAM (16K words)
        0x4000-0x5FFF: Screen (8K words)
        0x6000:        Keyboard (1 word)
    
    Inputs:
        in[16]      - Data to write
        load        - Write enable
        address[15] - 15-bit address
    
    Outputs:
        out[16]     - Data at address
    """
    
    def __init__(self):
        super().__init__("Memory")
        self.add_input("in", 16)
        self.add_input("load")
        self.add_input("address", 15)
        self.add_output("out", 16)
        
        # Memory regions
        self._ram = [0] * 16384      # 0x0000-0x3FFF
        self._screen = [0] * 8192    # 0x4000-0x5FFF
        self._keyboard = 0            # 0x6000
        
        self._next_ram = None
        self._next_screen = None
    
    def evaluate(self) -> None:
        address = self.inputs["address"].value & 0x7FFF
        
        if address < 0x4000:
            # RAM region
            self.outputs["out"].value = self._ram[address]
        elif address < 0x6000:
            # Screen region
            screen_addr = address - 0x4000
            self.outputs["out"].value = self._screen[screen_addr]
        elif address == 0x6000:
            # Keyboard
            self.outputs["out"].value = self._keyboard
        else:
            self.outputs["out"].value = 0
        
        self._dirty = False
    
    def tick(self) -> None:
        in_val = self.inputs["in"].value & 0xFFFF
        load = self.inputs["load"].value
        address = self.inputs["address"].value & 0x7FFF
        
        if load:
            if address < 0x4000:
                if self._next_ram is None:
                    self._next_ram = self._ram.copy()
                self._next_ram[address] = in_val
            elif address < 0x6000:
                screen_addr = address - 0x4000
                if self._next_screen is None:
                    self._next_screen = self._screen.copy()
                self._next_screen[screen_addr] = in_val
    
    def tock(self) -> None:
        if self._next_ram is not None:
            self._ram = self._next_ram
            self._next_ram = None
        if self._next_screen is not None:
            self._screen = self._next_screen
            self._next_screen = None
        
        self.evaluate()
    
    def set_keyboard(self, key_code: int) -> None:
        """Set the keyboard input value (for external input)."""
        self._keyboard = key_code & 0xFFFF
    
    def get_screen(self) -> list:
        """Get screen memory for display."""
        return self._screen.copy()
    
    def get_ram(self) -> list:
        """Get RAM contents for debugging."""
        return self._ram.copy()


class Computer(BuiltinChip):
    """
    The Complete Hack Computer
    
    Integrates:
    - ROM32K: Program memory
    - CPU: Central processing unit
    - Memory: Data memory (RAM + Screen + Keyboard)
    
    Inputs:
        reset - Reset the computer (restart from ROM[0])
    
    The computer runs by repeatedly:
    1. Fetching instruction from ROM[PC]
    2. Executing instruction via CPU
    3. Updating memory if needed
    4. Advancing PC
    """
    
    def __init__(self):
        super().__init__("Computer")
        self.add_input("reset")
        
        # Components
        self.rom = ROM32K()
        self.cpu = CPU()
        self.memory = Memory()
        
        # Cycle count for debugging
        self.cycles = 0
    
    def load_program(self, program: list) -> None:
        """Load a program into ROM."""
        self.rom.load_program(program)
    
    def load_program_from_file(self, filepath: str) -> None:
        """Load a .hack file into ROM."""
        self.rom.load_from_file(filepath)
    
    def evaluate(self) -> None:
        """Evaluate one instruction cycle."""
        reset = self.inputs["reset"].value
        
        # Fetch instruction
        pc = self.cpu.outputs["pc"].value
        self.rom.set_input("address", pc)
        self.rom.evaluate()
        instruction = self.rom.get_output("out")
        
        # Read memory at address specified by CPU
        address_m = self.cpu.outputs["addressM"].value
        self.memory.set_input("address", address_m)
        self.memory.set_input("load", 0)
        self.memory.evaluate()
        in_m = self.memory.get_output("out")
        
        # Execute instruction
        self.cpu.set_input("inM", in_m)
        self.cpu.set_input("instruction", instruction)
        self.cpu.set_input("reset", reset)
        self.cpu.evaluate()
        
        self._dirty = False
    
    def tick(self) -> None:
        """Clock tick."""
        self.evaluate()
        self.cpu.tick()
        self.memory.tick()
    
    def tock(self) -> None:
        """Clock tock."""
        self.cpu.tock()
        
        # Write to memory if needed
        write_m = self.cpu.outputs["writeM"].value
        if write_m:
            out_m = self.cpu.outputs["outM"].value
            address_m = self.cpu.outputs["addressM"].value
            self.memory.set_input("in", out_m)
            self.memory.set_input("address", address_m)
            self.memory.set_input("load", 1)
        else:
            self.memory.set_input("load", 0)
        
        self.memory.tock()
        self.cycles += 1
        self._dirty = False
    
    def step(self) -> None:
        """Execute one complete instruction cycle."""
        self.tick()
        self.tock()
    
    def run(self, cycles: int) -> None:
        """Run for a specified number of cycles."""
        for _ in range(cycles):
            self.step()
    
    def run_until_halt(self, max_cycles: int = 100000) -> int:
        """
        Run until infinite loop detected or max cycles reached.
        Returns number of cycles executed.
        """
        seen_states = set()
        
        for _ in range(max_cycles):
            # Get current state (PC and key registers)
            state = (
                self.cpu._pc,
                self.cpu._a_register,
                self.cpu._d_register
            )
            
            # Check for infinite loop
            if state in seen_states:
                # Might be an infinite loop - check if PC stays same
                old_pc = self.cpu._pc
                self.step()
                if self.cpu._pc == old_pc:
                    return self.cycles
            else:
                seen_states.add(state)
            
            self.step()
        
        return self.cycles
    
    def get_state(self) -> dict:
        """Get current computer state for debugging."""
        return {
            'cycles': self.cycles,
            'cpu': self.cpu.get_state(),
            'pc': self.cpu._pc,
            'a_reg': self.cpu._a_register,
            'd_reg': self.cpu._d_register,
        }
    
    def reset(self) -> None:
        """Reset the computer."""
        self.set_input("reset", 1)
        self.step()
        self.set_input("reset", 0)
        self.cycles = 0


# Instruction encoding helpers
def encode_a_instruction(value: int) -> int:
    """Encode an A-instruction: @value"""
    return value & 0x7FFF


def encode_c_instruction(comp: str, dest: str = "", jump: str = "") -> int:
    """
    Encode a C-instruction.
    
    Args:
        comp: Computation (e.g., "D+A", "M-1", "0")
        dest: Destination (e.g., "D", "MD", "AMD")
        jump: Jump condition (e.g., "JMP", "JEQ", "JGT")
    
    Returns:
        16-bit instruction
    """
    # Computation codes (a-bit and c-bits)
    COMP_CODES = {
        "0":   (0, 0b101010),
        "1":   (0, 0b111111),
        "-1":  (0, 0b111010),
        "D":   (0, 0b001100),
        "A":   (0, 0b110000),
        "M":   (1, 0b110000),
        "!D":  (0, 0b001101),
        "!A":  (0, 0b110001),
        "!M":  (1, 0b110001),
        "-D":  (0, 0b001111),
        "-A":  (0, 0b110011),
        "-M":  (1, 0b110011),
        "D+1": (0, 0b011111),
        "A+1": (0, 0b110111),
        "M+1": (1, 0b110111),
        "D-1": (0, 0b001110),
        "A-1": (0, 0b110010),
        "M-1": (1, 0b110010),
        "D+A": (0, 0b000010),
        "D+M": (1, 0b000010),
        "D-A": (0, 0b010011),
        "D-M": (1, 0b010011),
        "A-D": (0, 0b000111),
        "M-D": (1, 0b000111),
        "D&A": (0, 0b000000),
        "D&M": (1, 0b000000),
        "D|A": (0, 0b010101),
        "D|M": (1, 0b010101),
    }
    
    # Destination codes (3 bits: A, D, M)
    DEST_CODES = {
        "":    0b000,
        "M":   0b001,
        "D":   0b010,
        "MD":  0b011,
        "DM":  0b011,
        "A":   0b100,
        "AM":  0b101,
        "MA":  0b101,
        "AD":  0b110,
        "DA":  0b110,
        "AMD": 0b111,
        "ADM": 0b111,
        "DAM": 0b111,
        "DMA": 0b111,
        "MAD": 0b111,
        "MDA": 0b111,
    }
    
    # Jump codes (3 bits)
    JUMP_CODES = {
        "":    0b000,
        "JGT": 0b001,
        "JEQ": 0b010,
        "JGE": 0b011,
        "JLT": 0b100,
        "JNE": 0b101,
        "JLE": 0b110,
        "JMP": 0b111,
    }
    
    if comp not in COMP_CODES:
        raise ValueError(f"Unknown computation: {comp}")
    if dest not in DEST_CODES:
        raise ValueError(f"Unknown destination: {dest}")
    if jump not in JUMP_CODES:
        raise ValueError(f"Unknown jump: {jump}")
    
    a_bit, c_bits = COMP_CODES[comp]
    d_bits = DEST_CODES[dest]
    j_bits = JUMP_CODES[jump]
    
    # Build instruction: 111a cccc ccdd djjj
    instruction = (
        (0b111 << 13) |      # C-instruction marker
        (a_bit << 12) |      # a-bit
        (c_bits << 6) |      # computation
        (d_bits << 3) |      # destination
        j_bits               # jump
    )
    
    return instruction


# Testing
if __name__ == "__main__":
    print("=" * 60)
    print("CPU and Computer Tests")
    print("=" * 60)
    
    # Test CPU with simple program
    print("\n1. CPU Instruction Execution:")
    cpu = CPU()
    
    # A-instruction: @5 (load 5 into A)
    cpu.set_input("instruction", encode_a_instruction(5))
    cpu.set_input("inM", 0)
    cpu.set_input("reset", 0)
    cpu.tick()
    cpu.tock()
    print(f"   After @5: A={cpu._a_register}, D={cpu._d_register}, PC={cpu._pc}")
    
    # C-instruction: D=A (copy A to D)
    cpu.set_input("instruction", encode_c_instruction("A", "D"))
    cpu.tick()
    cpu.tock()
    print(f"   After D=A: A={cpu._a_register}, D={cpu._d_register}, PC={cpu._pc}")
    
    # Test Computer with simple program
    print("\n2. Complete Computer Test:")
    computer = Computer()
    
    # Program: Put 2+3 in RAM[0]
    # @2
    # D=A
    # @3
    # D=D+A
    # @0
    # M=D
    program = [
        encode_a_instruction(2),         # @2
        encode_c_instruction("A", "D"),  # D=A
        encode_a_instruction(3),         # @3
        encode_c_instruction("D+A", "D"),# D=D+A
        encode_a_instruction(0),         # @0
        encode_c_instruction("D", "M"),  # M=D
        encode_a_instruction(6),         # @6 (infinite loop)
        encode_c_instruction("0", "", "JMP"),  # 0;JMP
    ]
    
    computer.load_program(program)
    computer.run(10)
    
    print(f"   After 10 cycles:")
    print(f"   RAM[0] = {computer.memory._ram[0]}")
    print(f"   PC = {computer.cpu._pc}")
    print(f"   Cycles = {computer.cycles}")
    
    print("\n" + "=" * 60)
