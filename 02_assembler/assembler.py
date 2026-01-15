"""
Hack Assembler - Converts assembly language to machine code

This two-pass assembler translates Hack assembly language (.asm)
into Hack machine code (.hack).

Hack Assembly Language:
- A-instructions: @value or @symbol
- C-instructions: dest=comp;jump
- Labels: (LABEL)
- Comments: // comment

Two-pass process:
1. First pass: Build symbol table with labels
2. Second pass: Generate machine code
"""

from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from enum import Enum, auto
import re


class InstructionType(Enum):
    """Types of assembly instructions."""
    A_INSTRUCTION = auto()  # @value
    C_INSTRUCTION = auto()  # dest=comp;jump
    LABEL = auto()          # (LABEL)


@dataclass
class Token:
    """A token from the assembly source."""
    type: str
    value: str
    line: int


@dataclass
class Instruction:
    """Parsed assembly instruction."""
    type: InstructionType
    raw: str
    line: int
    # For A-instruction
    value: Optional[str] = None     # Numeric or symbol
    is_numeric: bool = False
    # For C-instruction
    dest: Optional[str] = None
    comp: Optional[str] = None
    jump: Optional[str] = None
    # For Label
    label: Optional[str] = None


class SymbolTable:
    """
    Symbol table for the assembler.
    
    Maps symbolic names to memory addresses.
    Pre-defined symbols include:
    - SP, LCL, ARG, THIS, THAT (RAM pointers)
    - R0-R15 (virtual registers)
    - SCREEN, KBD (I/O addresses)
    """
    
    # Pre-defined symbols
    PREDEFINED = {
        # Virtual registers
        'SP': 0,
        'LCL': 1,
        'ARG': 2,
        'THIS': 3,
        'THAT': 4,
        # R0-R15
        **{f'R{i}': i for i in range(16)},
        # I/O
        'SCREEN': 0x4000,  # 16384
        'KBD': 0x6000,     # 24576
    }
    
    def __init__(self):
        self.symbols: Dict[str, int] = self.PREDEFINED.copy()
        self.next_variable_address = 16  # Variables start at RAM[16]
    
    def contains(self, symbol: str) -> bool:
        """Check if symbol is defined."""
        return symbol in self.symbols
    
    def add_entry(self, symbol: str, address: int) -> None:
        """Add a symbol with explicit address (for labels)."""
        self.symbols[symbol] = address
    
    def add_variable(self, symbol: str) -> int:
        """Add a variable symbol, auto-assigning address."""
        if symbol not in self.symbols:
            self.symbols[symbol] = self.next_variable_address
            self.next_variable_address += 1
        return self.symbols[symbol]
    
    def get_address(self, symbol: str) -> int:
        """Get address for symbol."""
        if symbol not in self.symbols:
            # Create new variable
            return self.add_variable(symbol)
        return self.symbols[symbol]
    
    def __repr__(self) -> str:
        # Show non-predefined symbols
        user_symbols = {k: v for k, v in self.symbols.items() 
                       if k not in self.PREDEFINED}
        return f"SymbolTable({user_symbols})"


class Parser:
    """
    Parser for Hack assembly language.
    
    Handles:
    - Whitespace and comments
    - A-instructions: @value, @symbol
    - C-instructions: dest=comp;jump
    - Labels: (LABEL_NAME)
    """
    
    # C-instruction computation codes
    COMP_CODES = {
        # a=0 (A register)
        "0":   "0101010",
        "1":   "0111111",
        "-1":  "0111010",
        "D":   "0001100",
        "A":   "0110000",
        "!D":  "0001101",
        "!A":  "0110001",
        "-D":  "0001111",
        "-A":  "0110011",
        "D+1": "0011111",
        "A+1": "0110111",
        "D-1": "0001110",
        "A-1": "0110010",
        "D+A": "0000010",
        "D-A": "0010011",
        "A-D": "0000111",
        "D&A": "0000000",
        "D|A": "0010101",
        # a=1 (M = RAM[A])
        "M":   "1110000",
        "!M":  "1110001",
        "-M":  "1110011",
        "M+1": "1110111",
        "M-1": "1110010",
        "D+M": "1000010",
        "D-M": "1010011",
        "M-D": "1000111",
        "D&M": "1000000",
        "D|M": "1010101",
    }
    
    # Destination codes (3 bits)
    DEST_CODES = {
        "":    "000",
        "M":   "001",
        "D":   "010",
        "MD":  "011",
        "DM":  "011",
        "A":   "100",
        "AM":  "101",
        "MA":  "101",
        "AD":  "110",
        "DA":  "110",
        "AMD": "111",
        "ADM": "111",
        "DAM": "111",
        "DMA": "111",
        "MAD": "111",
        "MDA": "111",
    }
    
    # Jump codes (3 bits)
    JUMP_CODES = {
        "":    "000",
        "JGT": "001",
        "JEQ": "010",
        "JGE": "011",
        "JLT": "100",
        "JNE": "101",
        "JLE": "110",
        "JMP": "111",
    }
    
    def __init__(self, source: str):
        self.source = source
        self.lines = source.split('\n')
        self.instructions: List[Instruction] = []
    
    def clean_line(self, line: str) -> str:
        """Remove whitespace and comments."""
        # Remove inline comments
        if '//' in line:
            line = line[:line.index('//')]
        return line.strip()
    
    def parse(self) -> List[Instruction]:
        """Parse all instructions from source."""
        self.instructions = []
        
        for line_num, line in enumerate(self.lines, 1):
            clean = self.clean_line(line)
            if not clean:
                continue
            
            instruction = self.parse_line(clean, line_num)
            if instruction:
                self.instructions.append(instruction)
        
        return self.instructions
    
    def parse_line(self, line: str, line_num: int) -> Optional[Instruction]:
        """Parse a single line."""
        # Label: (LABEL)
        if line.startswith('(') and line.endswith(')'):
            label = line[1:-1]
            return Instruction(
                type=InstructionType.LABEL,
                raw=line,
                line=line_num,
                label=label
            )
        
        # A-instruction: @value or @symbol
        if line.startswith('@'):
            value = line[1:]
            is_numeric = value.isdigit()
            return Instruction(
                type=InstructionType.A_INSTRUCTION,
                raw=line,
                line=line_num,
                value=value,
                is_numeric=is_numeric
            )
        
        # C-instruction: dest=comp;jump
        return self.parse_c_instruction(line, line_num)
    
    def parse_c_instruction(self, line: str, line_num: int) -> Instruction:
        """Parse a C-instruction."""
        dest = ""
        comp = ""
        jump = ""
        
        # Split destination and rest
        if '=' in line:
            dest, line = line.split('=', 1)
        
        # Split computation and jump
        if ';' in line:
            comp, jump = line.split(';', 1)
        else:
            comp = line
        
        return Instruction(
            type=InstructionType.C_INSTRUCTION,
            raw=line,
            line=line_num,
            dest=dest.strip(),
            comp=comp.strip(),
            jump=jump.strip()
        )


class CodeGenerator:
    """
    Generates binary machine code from parsed instructions.
    """
    
    def __init__(self):
        self.comp_codes = Parser.COMP_CODES
        self.dest_codes = Parser.DEST_CODES
        self.jump_codes = Parser.JUMP_CODES
    
    def generate_a_instruction(self, value: int) -> str:
        """Generate binary for A-instruction."""
        # A-instruction: 0vvvvvvvvvvvvvvv (15-bit value)
        binary = format(value & 0x7FFF, '015b')
        return '0' + binary
    
    def generate_c_instruction(self, dest: str, comp: str, jump: str) -> str:
        """Generate binary for C-instruction."""
        # C-instruction: 111accccccdddjjj
        
        if comp not in self.comp_codes:
            raise ValueError(f"Unknown computation: {comp}")
        if dest not in self.dest_codes:
            raise ValueError(f"Unknown destination: {dest}")
        if jump not in self.jump_codes:
            raise ValueError(f"Unknown jump: {jump}")
        
        comp_bits = self.comp_codes[comp]  # 7 bits (a + cccccc)
        dest_bits = self.dest_codes[dest]  # 3 bits
        jump_bits = self.jump_codes[jump]  # 3 bits
        
        return '111' + comp_bits + dest_bits + jump_bits


class Assembler:
    """
    Two-pass assembler for Hack assembly language.
    
    Pass 1: Scan for labels and build symbol table
    Pass 2: Generate binary code, resolving all symbols
    """
    
    def __init__(self):
        self.parser = None
        self.symbol_table = SymbolTable()
        self.code_generator = CodeGenerator()
    
    def assemble(self, source: str) -> List[str]:
        """
        Assemble source code to binary.
        
        Returns list of 16-bit binary strings.
        """
        # Parse source
        self.parser = Parser(source)
        instructions = self.parser.parse()
        
        # Pass 1: Build symbol table with labels
        self._first_pass(instructions)
        
        # Pass 2: Generate code
        return self._second_pass(instructions)
    
    def assemble_file(self, input_path: str, output_path: str = None) -> str:
        """
        Assemble a .asm file to .hack file.
        
        Args:
            input_path: Path to .asm file
            output_path: Optional path for .hack file
        
        Returns:
            Path to output file
        """
        with open(input_path, 'r') as f:
            source = f.read()
        
        binary = self.assemble(source)
        
        if output_path is None:
            output_path = input_path.rsplit('.', 1)[0] + '.hack'
        
        with open(output_path, 'w') as f:
            f.write('\n'.join(binary))
        
        return output_path
    
    def _first_pass(self, instructions: List[Instruction]) -> None:
        """
        First pass: scan for labels and add to symbol table.
        
        Labels don't generate code, so we track the ROM address
        of each instruction separately.
        """
        rom_address = 0
        
        for inst in instructions:
            if inst.type == InstructionType.LABEL:
                # Label points to next instruction's address
                self.symbol_table.add_entry(inst.label, rom_address)
            else:
                # A and C instructions take one ROM word
                rom_address += 1
    
    def _second_pass(self, instructions: List[Instruction]) -> List[str]:
        """
        Second pass: generate binary code, resolving symbols.
        """
        output = []
        
        for inst in instructions:
            if inst.type == InstructionType.LABEL:
                # Labels don't generate code
                continue
            
            elif inst.type == InstructionType.A_INSTRUCTION:
                if inst.is_numeric:
                    value = int(inst.value)
                else:
                    # Resolve symbol
                    value = self.symbol_table.get_address(inst.value)
                binary = self.code_generator.generate_a_instruction(value)
                output.append(binary)
            
            elif inst.type == InstructionType.C_INSTRUCTION:
                binary = self.code_generator.generate_c_instruction(
                    inst.dest, inst.comp, inst.jump
                )
                output.append(binary)
        
        return output
    
    def get_symbol_table(self) -> SymbolTable:
        """Get the symbol table after assembly."""
        return self.symbol_table


def assemble(source: str) -> List[str]:
    """Convenience function to assemble source code."""
    assembler = Assembler()
    return assembler.assemble(source)


def assemble_to_int(source: str) -> List[int]:
    """Assemble source code and return as list of integers."""
    binary = assemble(source)
    return [int(b, 2) for b in binary]


# Testing
if __name__ == "__main__":
    print("=" * 60)
    print("Hack Assembler Tests")
    print("=" * 60)
    
    # Test 1: Simple A-instruction
    print("\n1. A-instruction test:")
    result = assemble("@42")
    print(f"   @42 -> {result[0]}")
    print(f"   Decimal: {int(result[0], 2)}")
    
    # Test 2: C-instruction
    print("\n2. C-instruction test:")
    result = assemble("D=M+1")
    print(f"   D=M+1 -> {result[0]}")
    
    # Test 3: Jump instruction
    print("\n3. Jump test:")
    result = assemble("0;JMP")
    print(f"   0;JMP -> {result[0]}")
    
    # Test 4: Full program with labels
    print("\n4. Program with labels:")
    program = """
    // Adds 1+...+100
    @i
    M=1         // i=1
    @sum
    M=0         // sum=0
(LOOP)
    @i
    D=M         // D=i
    @100
    D=D-A       // D=i-100
    @END
    D;JGT       // if i>100 goto END
    @i
    D=M         // D=i
    @sum
    M=D+M       // sum+=i
    @i
    M=M+1       // i++
    @LOOP
    0;JMP       // goto LOOP
(END)
    @END
    0;JMP       // infinite loop
    """
    
    assembler = Assembler()
    result = assembler.assemble(program)
    
    print(f"   Generated {len(result)} instructions")
    print("   First 10 instructions:")
    for i, inst in enumerate(result[:10]):
        print(f"      {i:3d}: {inst}")
    
    print("\n   Symbol table:", assembler.get_symbol_table())
    
    # Test 5: Add program (2+3)
    print("\n5. Add program (2+3):")
    add_program = """
    @2
    D=A
    @3
    D=D+A
    @0
    M=D
    """
    result = assemble_to_int(add_program)
    print(f"   Instructions: {result}")
    
    print("\n" + "=" * 60)
