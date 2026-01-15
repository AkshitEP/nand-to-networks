"""
VM Translator - Translates VM code to Hack assembly

The Hack VM is a stack-based virtual machine that serves as an
intermediate target between high-level languages and assembly.

VM Architecture:
- Stack-based computation
- 8 memory segments: local, argument, this, that, constant, static, pointer, temp
- Arithmetic/logical commands: add, sub, neg, eq, gt, lt, and, or, not
- Memory commands: push, pop
- Branching: label, goto, if-goto
- Function: function, call, return

This translator converts VM commands to Hack assembly code.
"""

from typing import List, Dict, Optional
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path


class CommandType(Enum):
    """Types of VM commands."""
    C_ARITHMETIC = auto()
    C_PUSH = auto()
    C_POP = auto()
    C_LABEL = auto()
    C_GOTO = auto()
    C_IF = auto()
    C_FUNCTION = auto()
    C_RETURN = auto()
    C_CALL = auto()


@dataclass
class VMCommand:
    """Parsed VM command."""
    type: CommandType
    raw: str
    line: int
    arg1: Optional[str] = None  # segment or label
    arg2: Optional[int] = None  # index


class Parser:
    """
    Parser for VM commands.
    
    Parses VM source code into structured commands.
    """
    
    ARITHMETIC_COMMANDS = {'add', 'sub', 'neg', 'eq', 'gt', 'lt', 'and', 'or', 'not'}
    
    def __init__(self, source: str):
        self.source = source
        self.lines = source.split('\n')
        self.commands: List[VMCommand] = []
    
    def parse(self) -> List[VMCommand]:
        """Parse all commands from source."""
        self.commands = []
        
        for line_num, line in enumerate(self.lines, 1):
            # Remove comments and whitespace
            if '//' in line:
                line = line[:line.index('//')]
            line = line.strip()
            
            if not line:
                continue
            
            command = self.parse_command(line, line_num)
            if command:
                self.commands.append(command)
        
        return self.commands
    
    def parse_command(self, line: str, line_num: int) -> Optional[VMCommand]:
        """Parse a single VM command."""
        parts = line.split()
        cmd = parts[0].lower()
        
        # Arithmetic/logical commands
        if cmd in self.ARITHMETIC_COMMANDS:
            return VMCommand(
                type=CommandType.C_ARITHMETIC,
                raw=line,
                line=line_num,
                arg1=cmd
            )
        
        # Push/pop commands
        if cmd == 'push':
            return VMCommand(
                type=CommandType.C_PUSH,
                raw=line,
                line=line_num,
                arg1=parts[1],
                arg2=int(parts[2])
            )
        
        if cmd == 'pop':
            return VMCommand(
                type=CommandType.C_POP,
                raw=line,
                line=line_num,
                arg1=parts[1],
                arg2=int(parts[2])
            )
        
        # Branching commands
        if cmd == 'label':
            return VMCommand(
                type=CommandType.C_LABEL,
                raw=line,
                line=line_num,
                arg1=parts[1]
            )
        
        if cmd == 'goto':
            return VMCommand(
                type=CommandType.C_GOTO,
                raw=line,
                line=line_num,
                arg1=parts[1]
            )
        
        if cmd == 'if-goto':
            return VMCommand(
                type=CommandType.C_IF,
                raw=line,
                line=line_num,
                arg1=parts[1]
            )
        
        # Function commands
        if cmd == 'function':
            return VMCommand(
                type=CommandType.C_FUNCTION,
                raw=line,
                line=line_num,
                arg1=parts[1],
                arg2=int(parts[2])
            )
        
        if cmd == 'call':
            return VMCommand(
                type=CommandType.C_CALL,
                raw=line,
                line=line_num,
                arg1=parts[1],
                arg2=int(parts[2])
            )
        
        if cmd == 'return':
            return VMCommand(
                type=CommandType.C_RETURN,
                raw=line,
                line=line_num
            )
        
        raise ValueError(f"Unknown command: {cmd} at line {line_num}")


class CodeWriter:
    """
    Generates Hack assembly code from VM commands.
    
    Handles:
    - Stack operations (push/pop)
    - Arithmetic/logical operations
    - Memory segment mapping
    - Branching
    - Function calling convention
    """
    
    # Memory segment base addresses
    SEGMENT_POINTERS = {
        'local': 'LCL',     # RAM[1]
        'argument': 'ARG',  # RAM[2]
        'this': 'THIS',     # RAM[3]
        'that': 'THAT',     # RAM[4]
    }
    
    # Fixed segment base addresses
    TEMP_BASE = 5      # RAM[5-12]
    POINTER_BASE = 3   # RAM[3-4] (THIS/THAT)
    
    def __init__(self, filename: str = "Main"):
        self.filename = filename
        self.output: List[str] = []
        self.label_counter = 0
        self.current_function = ""
    
    def set_filename(self, filename: str) -> None:
        """Set the current VM file being translated (for static variables)."""
        self.filename = filename
    
    def write_init(self) -> None:
        """Write bootstrap code (initialize SP and call Sys.init)."""
        self.output.append("// Bootstrap code")
        self.output.append("@256")
        self.output.append("D=A")
        self.output.append("@SP")
        self.output.append("M=D")
        self.write_call("Sys.init", 0)
    
    def write_arithmetic(self, command: str) -> None:
        """Generate assembly for arithmetic/logical commands."""
        self.output.append(f"// {command}")
        
        if command == 'add':
            self._write_binary_op('D+M')
        elif command == 'sub':
            self._write_binary_op('M-D')
        elif command == 'and':
            self._write_binary_op('D&M')
        elif command == 'or':
            self._write_binary_op('D|M')
        elif command == 'neg':
            self._write_unary_op('-M')
        elif command == 'not':
            self._write_unary_op('!M')
        elif command in ('eq', 'gt', 'lt'):
            self._write_comparison(command)
    
    def _write_binary_op(self, operation: str) -> None:
        """Pop two values, apply operation, push result."""
        # Pop y into D
        self.output.extend([
            "@SP",
            "AM=M-1",  # SP-- and A=SP
            "D=M",     # D = y
            "A=A-1",   # A = SP-1 (points to x)
            f"M={operation}"  # x = x op y
        ])
    
    def _write_unary_op(self, operation: str) -> None:
        """Apply unary operation to top of stack."""
        self.output.extend([
            "@SP",
            "A=M-1",        # A = SP-1 (top of stack)
            f"M={operation}"  # apply operation in place
        ])
    
    def _write_comparison(self, command: str) -> None:
        """Generate assembly for comparison (eq, gt, lt)."""
        label_true = f"TRUE_{self.label_counter}"
        label_end = f"END_{self.label_counter}"
        self.label_counter += 1
        
        jump_cmd = {'eq': 'JEQ', 'gt': 'JGT', 'lt': 'JLT'}[command]
        
        self.output.extend([
            # Pop y into D
            "@SP",
            "AM=M-1",
            "D=M",
            # x - y
            "A=A-1",
            "D=M-D",
            # Jump if condition true
            f"@{label_true}",
            f"D;{jump_cmd}",
            # False case: push 0
            "@SP",
            "A=M-1",
            "M=0",
            f"@{label_end}",
            "0;JMP",
            # True case: push -1 (all 1s)
            f"({label_true})",
            "@SP",
            "A=M-1",
            "M=-1",
            f"({label_end})"
        ])
    
    def write_push_pop(self, command_type: CommandType, segment: str, index: int) -> None:
        """Generate assembly for push/pop commands."""
        if command_type == CommandType.C_PUSH:
            self.output.append(f"// push {segment} {index}")
            self._write_push(segment, index)
        else:
            self.output.append(f"// pop {segment} {index}")
            self._write_pop(segment, index)
    
    def _write_push(self, segment: str, index: int) -> None:
        """Generate assembly for push command."""
        if segment == 'constant':
            self.output.extend([
                f"@{index}",
                "D=A",
            ])
        elif segment in self.SEGMENT_POINTERS:
            # local, argument, this, that
            pointer = self.SEGMENT_POINTERS[segment]
            self.output.extend([
                f"@{pointer}",
                "D=M",
                f"@{index}",
                "A=D+A",
                "D=M",
            ])
        elif segment == 'temp':
            addr = self.TEMP_BASE + index
            self.output.extend([
                f"@{addr}",
                "D=M",
            ])
        elif segment == 'pointer':
            addr = 'THIS' if index == 0 else 'THAT'
            self.output.extend([
                f"@{addr}",
                "D=M",
            ])
        elif segment == 'static':
            self.output.extend([
                f"@{self.filename}.{index}",
                "D=M",
            ])
        
        # Push D onto stack
        self.output.extend([
            "@SP",
            "A=M",
            "M=D",
            "@SP",
            "M=M+1"
        ])
    
    def _write_pop(self, segment: str, index: int) -> None:
        """Generate assembly for pop command."""
        if segment in self.SEGMENT_POINTERS:
            pointer = self.SEGMENT_POINTERS[segment]
            self.output.extend([
                # Calculate target address
                f"@{pointer}",
                "D=M",
                f"@{index}",
                "D=D+A",
                "@R13",
                "M=D",  # Store target address in R13
                # Pop value
                "@SP",
                "AM=M-1",
                "D=M",
                # Store at target
                "@R13",
                "A=M",
                "M=D"
            ])
        elif segment == 'temp':
            addr = self.TEMP_BASE + index
            self.output.extend([
                "@SP",
                "AM=M-1",
                "D=M",
                f"@{addr}",
                "M=D"
            ])
        elif segment == 'pointer':
            addr = 'THIS' if index == 0 else 'THAT'
            self.output.extend([
                "@SP",
                "AM=M-1",
                "D=M",
                f"@{addr}",
                "M=D"
            ])
        elif segment == 'static':
            self.output.extend([
                "@SP",
                "AM=M-1",
                "D=M",
                f"@{self.filename}.{index}",
                "M=D"
            ])
    
    def write_label(self, label: str) -> None:
        """Generate assembly for label command."""
        full_label = f"{self.current_function}${label}"
        self.output.append(f"// label {label}")
        self.output.append(f"({full_label})")
    
    def write_goto(self, label: str) -> None:
        """Generate assembly for goto command."""
        full_label = f"{self.current_function}${label}"
        self.output.append(f"// goto {label}")
        self.output.extend([
            f"@{full_label}",
            "0;JMP"
        ])
    
    def write_if(self, label: str) -> None:
        """Generate assembly for if-goto command."""
        full_label = f"{self.current_function}${label}"
        self.output.append(f"// if-goto {label}")
        self.output.extend([
            "@SP",
            "AM=M-1",
            "D=M",
            f"@{full_label}",
            "D;JNE"
        ])
    
    def write_function(self, name: str, n_locals: int) -> None:
        """Generate assembly for function declaration."""
        self.current_function = name
        self.output.append(f"// function {name} {n_locals}")
        self.output.append(f"({name})")
        
        # Initialize local variables to 0
        for _ in range(n_locals):
            self.output.extend([
                "@SP",
                "A=M",
                "M=0",
                "@SP",
                "M=M+1"
            ])
    
    def write_call(self, name: str, n_args: int) -> None:
        """Generate assembly for function call."""
        return_label = f"{self.current_function}$ret.{self.label_counter}"
        self.label_counter += 1
        
        self.output.append(f"// call {name} {n_args}")
        
        # Push return address
        self.output.extend([
            f"@{return_label}",
            "D=A",
            "@SP",
            "A=M",
            "M=D",
            "@SP",
            "M=M+1"
        ])
        
        # Push LCL, ARG, THIS, THAT
        for segment in ['LCL', 'ARG', 'THIS', 'THAT']:
            self.output.extend([
                f"@{segment}",
                "D=M",
                "@SP",
                "A=M",
                "M=D",
                "@SP",
                "M=M+1"
            ])
        
        # ARG = SP - n_args - 5
        self.output.extend([
            "@SP",
            "D=M",
            f"@{n_args + 5}",
            "D=D-A",
            "@ARG",
            "M=D"
        ])
        
        # LCL = SP
        self.output.extend([
            "@SP",
            "D=M",
            "@LCL",
            "M=D"
        ])
        
        # Jump to function
        self.output.extend([
            f"@{name}",
            "0;JMP"
        ])
        
        # Return label
        self.output.append(f"({return_label})")
    
    def write_return(self) -> None:
        """Generate assembly for return command."""
        self.output.append("// return")
        
        # FRAME = LCL  (R13)
        self.output.extend([
            "@LCL",
            "D=M",
            "@R13",
            "M=D"
        ])
        
        # RET = *(FRAME-5)  (R14)
        self.output.extend([
            "@5",
            "A=D-A",
            "D=M",
            "@R14",
            "M=D"
        ])
        
        # *ARG = pop()
        self.output.extend([
            "@SP",
            "AM=M-1",
            "D=M",
            "@ARG",
            "A=M",
            "M=D"
        ])
        
        # SP = ARG + 1
        self.output.extend([
            "@ARG",
            "D=M+1",
            "@SP",
            "M=D"
        ])
        
        # Restore THAT, THIS, ARG, LCL
        for i, segment in enumerate(['THAT', 'THIS', 'ARG', 'LCL'], 1):
            self.output.extend([
                "@R13",
                "D=M",
                f"@{i}",
                "A=D-A",
                "D=M",
                f"@{segment}",
                "M=D"
            ])
        
        # Jump to return address
        self.output.extend([
            "@R14",
            "A=M",
            "0;JMP"
        ])
    
    def get_output(self) -> str:
        """Get the generated assembly code."""
        return '\n'.join(self.output)


class VMTranslator:
    """
    Main VM translator class.
    
    Translates VM code to Hack assembly, handling:
    - Single files
    - Directories (multiple files)
    - Bootstrap code
    """
    
    def __init__(self):
        self.parser = None
        self.code_writer = None
    
    def translate(self, source: str, filename: str = "Main", 
                  include_bootstrap: bool = False) -> str:
        """
        Translate VM source code to assembly.
        
        Args:
            source: VM source code
            filename: Filename for static variables
            include_bootstrap: Include bootstrap code
        
        Returns:
            Hack assembly code
        """
        self.code_writer = CodeWriter(filename)
        
        if include_bootstrap:
            self.code_writer.write_init()
        
        self.parser = Parser(source)
        commands = self.parser.parse()
        
        for cmd in commands:
            self._translate_command(cmd)
        
        return self.code_writer.get_output()
    
    def translate_file(self, input_path: str, output_path: str = None,
                       include_bootstrap: bool = False) -> str:
        """
        Translate a .vm file to .asm file.
        
        Returns path to output file.
        """
        input_path = Path(input_path)
        
        with open(input_path, 'r') as f:
            source = f.read()
        
        filename = input_path.stem
        assembly = self.translate(source, filename, include_bootstrap)
        
        if output_path is None:
            output_path = input_path.with_suffix('.asm')
        
        with open(output_path, 'w') as f:
            f.write(assembly)
        
        return str(output_path)
    
    def translate_directory(self, dir_path: str, output_path: str = None) -> str:
        """
        Translate all .vm files in a directory.
        
        Returns path to output file.
        """
        dir_path = Path(dir_path)
        vm_files = list(dir_path.glob('*.vm'))
        
        if not vm_files:
            raise ValueError(f"No .vm files found in {dir_path}")
        
        self.code_writer = CodeWriter(dir_path.name)
        
        # Include bootstrap if Sys.vm exists
        if any(f.stem == 'Sys' for f in vm_files):
            self.code_writer.write_init()
        
        for vm_file in sorted(vm_files):
            with open(vm_file, 'r') as f:
                source = f.read()
            
            self.code_writer.set_filename(vm_file.stem)
            self.parser = Parser(source)
            
            for cmd in self.parser.parse():
                self._translate_command(cmd)
        
        if output_path is None:
            output_path = dir_path / f"{dir_path.name}.asm"
        
        with open(output_path, 'w') as f:
            f.write(self.code_writer.get_output())
        
        return str(output_path)
    
    def _translate_command(self, cmd: VMCommand) -> None:
        """Translate a single VM command."""
        if cmd.type == CommandType.C_ARITHMETIC:
            self.code_writer.write_arithmetic(cmd.arg1)
        
        elif cmd.type in (CommandType.C_PUSH, CommandType.C_POP):
            self.code_writer.write_push_pop(cmd.type, cmd.arg1, cmd.arg2)
        
        elif cmd.type == CommandType.C_LABEL:
            self.code_writer.write_label(cmd.arg1)
        
        elif cmd.type == CommandType.C_GOTO:
            self.code_writer.write_goto(cmd.arg1)
        
        elif cmd.type == CommandType.C_IF:
            self.code_writer.write_if(cmd.arg1)
        
        elif cmd.type == CommandType.C_FUNCTION:
            self.code_writer.write_function(cmd.arg1, cmd.arg2)
        
        elif cmd.type == CommandType.C_CALL:
            self.code_writer.write_call(cmd.arg1, cmd.arg2)
        
        elif cmd.type == CommandType.C_RETURN:
            self.code_writer.write_return()


def translate(source: str, include_bootstrap: bool = False) -> str:
    """Convenience function to translate VM code."""
    translator = VMTranslator()
    return translator.translate(source, include_bootstrap=include_bootstrap)


# Testing
if __name__ == "__main__":
    print("=" * 60)
    print("VM Translator Tests")
    print("=" * 60)
    
    # Test 1: Arithmetic
    print("\n1. Arithmetic test:")
    vm_code = """
    push constant 7
    push constant 8
    add
    """
    asm = translate(vm_code)
    print(f"   VM: push constant 7, push constant 8, add")
    print(f"   Generated {asm.count(chr(10))} lines of assembly")
    
    # Test 2: Comparison
    print("\n2. Comparison test:")
    vm_code = """
    push constant 5
    push constant 3
    gt
    """
    asm = translate(vm_code)
    print(f"   VM: push constant 5, push constant 3, gt")
    print(f"   Generated {asm.count(chr(10))} lines of assembly")
    
    # Test 3: Memory segments
    print("\n3. Memory segment test:")
    vm_code = """
    push constant 10
    pop local 0
    push local 0
    push constant 5
    add
    pop local 1
    """
    asm = translate(vm_code)
    print(f"   VM: Push 10, pop to local[0], push back, add 5, pop to local[1]")
    print(f"   Generated {asm.count(chr(10))} lines of assembly")
    
    # Test 4: Function call
    print("\n4. Function call test:")
    vm_code = """
    function SimpleFunction.test 2
    push local 0
    push local 1
    add
    not
    push argument 0
    add
    push argument 1
    sub
    return
    """
    asm = translate(vm_code)
    print(f"   VM: Function SimpleFunction.test with 2 locals")
    print(f"   Generated {asm.count(chr(10))} lines of assembly")
    
    # Test 5: Full program
    print("\n5. Full program (Fibonacci):")
    vm_code = """
    // Computes first 5 Fibonacci numbers
    function Main.main 3
    push constant 0
    pop local 0
    push constant 1
    pop local 1
    push constant 5
    pop local 2
    label LOOP
    push local 2
    push constant 0
    gt
    if-goto CONTINUE
    goto END
    label CONTINUE
    push local 0
    push local 1
    add
    pop local 0
    push local 1
    pop local 0
    push local 0
    pop local 1
    push local 2
    push constant 1
    sub
    pop local 2
    goto LOOP
    label END
    push local 1
    return
    """
    asm = translate(vm_code)
    print(f"   Generated {asm.count(chr(10))} lines of assembly")
    
    print("\n" + "=" * 60)
