"""
Jack Compiler - Compiles Jack source code to VM code

The Jack programming language is a simple, Java-like object-based language.
This compiler translates Jack source code to Hack VM code.

Jack Language Features:
- Classes with methods and constructors
- Primitive types: int, char, boolean
- Reference types: objects and arrays
- Standard library: Math, String, Array, Output, Screen, Keyboard, Memory, Sys

Compiler Structure:
1. Tokenizer: Jack source -> tokens
2. Parser: tokens -> AST (recursive descent)
3. Symbol Table: track variables and their types
4. Code Generator: AST -> VM code
"""

from typing import List, Dict, Optional, Tuple, Set
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path
import re


# ============================================================================
# Tokenizer
# ============================================================================

class TokenType(Enum):
    """Jack token types."""
    KEYWORD = auto()
    SYMBOL = auto()
    INT_CONST = auto()
    STRING_CONST = auto()
    IDENTIFIER = auto()


@dataclass
class Token:
    """A Jack language token."""
    type: TokenType
    value: str
    line: int
    column: int


class Tokenizer:
    """
    Tokenizes Jack source code.
    
    Breaks source code into tokens:
    - Keywords: class, constructor, function, method, field, static, var,
                int, char, boolean, void, true, false, null, this,
                let, do, if, else, while, return
    - Symbols: { } ( ) [ ] . , ; + - * / & | < > = ~
    - Integer constants: decimal numbers in 0..32767
    - String constants: "enclosed in double quotes"
    - Identifiers: sequences of letters, digits, underscores
    """
    
    KEYWORDS = {
        'class', 'constructor', 'function', 'method', 'field', 'static',
        'var', 'int', 'char', 'boolean', 'void', 'true', 'false', 'null',
        'this', 'let', 'do', 'if', 'else', 'while', 'return'
    }
    
    SYMBOLS = set('{}()[].,;+-*/&|<>=~')
    
    def __init__(self, source: str):
        self.source = source
        self.pos = 0
        self.line = 1
        self.column = 1
        self.tokens: List[Token] = []
    
    def peek(self, offset: int = 0) -> Optional[str]:
        """Look at character at current position + offset."""
        pos = self.pos + offset
        return self.source[pos] if pos < len(self.source) else None
    
    def advance(self) -> Optional[str]:
        """Consume and return current character."""
        if self.pos >= len(self.source):
            return None
        
        char = self.source[self.pos]
        self.pos += 1
        
        if char == '\n':
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        
        return char
    
    def skip_whitespace_and_comments(self) -> None:
        """Skip whitespace and comments."""
        while True:
            # Skip whitespace
            while self.peek() and self.peek().isspace():
                self.advance()
            
            # Skip single-line comment
            if self.peek() == '/' and self.peek(1) == '/':
                while self.peek() and self.peek() != '\n':
                    self.advance()
                continue
            
            # Skip multi-line comment
            if self.peek() == '/' and self.peek(1) == '*':
                self.advance()
                self.advance()
                while True:
                    if self.peek() is None:
                        raise SyntaxError(f"Unterminated comment at line {self.line}")
                    if self.peek() == '*' and self.peek(1) == '/':
                        self.advance()
                        self.advance()
                        break
                    self.advance()
                continue
            
            break
    
    def read_string(self) -> Token:
        """Read a string constant."""
        start_line = self.line
        start_col = self.column
        self.advance()  # Skip opening quote
        
        chars = []
        while self.peek() and self.peek() != '"':
            if self.peek() == '\n':
                raise SyntaxError(f"Unterminated string at line {start_line}")
            chars.append(self.advance())
        
        if self.peek() != '"':
            raise SyntaxError(f"Unterminated string at line {start_line}")
        self.advance()  # Skip closing quote
        
        return Token(TokenType.STRING_CONST, ''.join(chars), start_line, start_col)
    
    def read_number(self) -> Token:
        """Read an integer constant."""
        start_line = self.line
        start_col = self.column
        chars = []
        
        while self.peek() and self.peek().isdigit():
            chars.append(self.advance())
        
        value = int(''.join(chars))
        if value > 32767:
            raise SyntaxError(f"Integer constant too large at line {start_line}")
        
        return Token(TokenType.INT_CONST, str(value), start_line, start_col)
    
    def read_identifier(self) -> Token:
        """Read an identifier or keyword."""
        start_line = self.line
        start_col = self.column
        chars = []
        
        while self.peek() and (self.peek().isalnum() or self.peek() == '_'):
            chars.append(self.advance())
        
        value = ''.join(chars)
        token_type = TokenType.KEYWORD if value in self.KEYWORDS else TokenType.IDENTIFIER
        
        return Token(token_type, value, start_line, start_col)
    
    def tokenize(self) -> List[Token]:
        """Tokenize the entire source."""
        self.tokens = []
        
        while True:
            self.skip_whitespace_and_comments()
            
            if self.peek() is None:
                break
            
            start_line = self.line
            start_col = self.column
            char = self.peek()
            
            if char == '"':
                self.tokens.append(self.read_string())
            elif char.isdigit():
                self.tokens.append(self.read_number())
            elif char.isalpha() or char == '_':
                self.tokens.append(self.read_identifier())
            elif char in self.SYMBOLS:
                self.advance()
                self.tokens.append(Token(TokenType.SYMBOL, char, start_line, start_col))
            else:
                raise SyntaxError(f"Unexpected character '{char}' at line {start_line}")
        
        return self.tokens


# ============================================================================
# Symbol Table
# ============================================================================

class SymbolKind(Enum):
    """Symbol kinds."""
    STATIC = 'static'
    FIELD = 'field'
    ARG = 'argument'
    VAR = 'local'


@dataclass
class Symbol:
    """A symbol in the symbol table."""
    name: str
    type: str
    kind: SymbolKind
    index: int


class SymbolTable:
    """
    Symbol table with class and subroutine scopes.
    
    Maps identifier names to their type, kind, and index.
    """
    
    def __init__(self):
        self.class_scope: Dict[str, Symbol] = {}
        self.subroutine_scope: Dict[str, Symbol] = {}
        self.indices: Dict[SymbolKind, int] = {kind: 0 for kind in SymbolKind}
    
    def start_subroutine(self) -> None:
        """Start a new subroutine scope."""
        self.subroutine_scope = {}
        self.indices[SymbolKind.ARG] = 0
        self.indices[SymbolKind.VAR] = 0
    
    def define(self, name: str, type_: str, kind: SymbolKind) -> None:
        """Define a new symbol."""
        symbol = Symbol(name, type_, kind, self.indices[kind])
        self.indices[kind] += 1
        
        if kind in (SymbolKind.STATIC, SymbolKind.FIELD):
            self.class_scope[name] = symbol
        else:
            self.subroutine_scope[name] = symbol
    
    def var_count(self, kind: SymbolKind) -> int:
        """Return number of variables of given kind."""
        return self.indices[kind]
    
    def kind_of(self, name: str) -> Optional[SymbolKind]:
        """Return kind of named identifier, or None if not found."""
        if name in self.subroutine_scope:
            return self.subroutine_scope[name].kind
        if name in self.class_scope:
            return self.class_scope[name].kind
        return None
    
    def type_of(self, name: str) -> Optional[str]:
        """Return type of named identifier."""
        if name in self.subroutine_scope:
            return self.subroutine_scope[name].type
        if name in self.class_scope:
            return self.class_scope[name].type
        return None
    
    def index_of(self, name: str) -> Optional[int]:
        """Return index of named identifier."""
        if name in self.subroutine_scope:
            return self.subroutine_scope[name].index
        if name in self.class_scope:
            return self.class_scope[name].index
        return None
    
    def segment_of(self, name: str) -> Optional[str]:
        """Return VM segment for named identifier."""
        kind = self.kind_of(name)
        if kind is None:
            return None
        
        segment_map = {
            SymbolKind.STATIC: 'static',
            SymbolKind.FIELD: 'this',
            SymbolKind.ARG: 'argument',
            SymbolKind.VAR: 'local'
        }
        return segment_map[kind]


# ============================================================================
# VM Writer
# ============================================================================

class VMWriter:
    """
    Generates VM code.
    """
    
    def __init__(self):
        self.output: List[str] = []
    
    def write_push(self, segment: str, index: int) -> None:
        """Write a push command."""
        self.output.append(f"push {segment} {index}")
    
    def write_pop(self, segment: str, index: int) -> None:
        """Write a pop command."""
        self.output.append(f"pop {segment} {index}")
    
    def write_arithmetic(self, command: str) -> None:
        """Write an arithmetic command."""
        self.output.append(command)
    
    def write_label(self, label: str) -> None:
        """Write a label command."""
        self.output.append(f"label {label}")
    
    def write_goto(self, label: str) -> None:
        """Write a goto command."""
        self.output.append(f"goto {label}")
    
    def write_if(self, label: str) -> None:
        """Write an if-goto command."""
        self.output.append(f"if-goto {label}")
    
    def write_call(self, name: str, n_args: int) -> None:
        """Write a call command."""
        self.output.append(f"call {name} {n_args}")
    
    def write_function(self, name: str, n_locals: int) -> None:
        """Write a function command."""
        self.output.append(f"function {name} {n_locals}")
    
    def write_return(self) -> None:
        """Write a return command."""
        self.output.append("return")
    
    def get_output(self) -> str:
        """Get the generated VM code."""
        return '\n'.join(self.output)
    
    def clear(self) -> None:
        """Clear the output."""
        self.output = []


# ============================================================================
# Compiler (Parser + Code Generator)
# ============================================================================

class Compiler:
    """
    Jack compiler - parses and generates VM code.
    
    Uses recursive descent parsing combined with direct code generation.
    """
    
    # Binary operators and their VM commands
    BINARY_OPS = {
        '+': 'add',
        '-': 'sub',
        '*': 'call Math.multiply 2',
        '/': 'call Math.divide 2',
        '&': 'and',
        '|': 'or',
        '<': 'lt',
        '>': 'gt',
        '=': 'eq',
    }
    
    # Unary operators and their VM commands
    UNARY_OPS = {
        '-': 'neg',
        '~': 'not',
    }
    
    def __init__(self):
        self.tokens: List[Token] = []
        self.pos = 0
        self.class_name = ""
        self.symbols = SymbolTable()
        self.writer = VMWriter()
        self.label_counter = 0
    
    def compile(self, source: str) -> str:
        """Compile Jack source code to VM code."""
        tokenizer = Tokenizer(source)
        self.tokens = tokenizer.tokenize()
        self.pos = 0
        self.writer.clear()
        
        self.compile_class()
        
        return self.writer.get_output()
    
    def compile_file(self, input_path: str, output_path: str = None) -> str:
        """Compile a .jack file to .vm file."""
        input_path = Path(input_path)
        
        with open(input_path, 'r') as f:
            source = f.read()
        
        vm_code = self.compile(source)
        
        if output_path is None:
            output_path = input_path.with_suffix('.vm')
        
        with open(output_path, 'w') as f:
            f.write(vm_code)
        
        return str(output_path)
    
    # Token handling
    
    def current(self) -> Token:
        """Get current token."""
        if self.pos >= len(self.tokens):
            raise SyntaxError("Unexpected end of input")
        return self.tokens[self.pos]
    
    def advance(self) -> Token:
        """Consume and return current token."""
        token = self.current()
        self.pos += 1
        return token
    
    def expect(self, type_: TokenType = None, value: str = None) -> Token:
        """Expect token with given type and/or value."""
        token = self.current()
        
        if type_ and token.type != type_:
            raise SyntaxError(f"Expected {type_.name} but got {token.type.name} at line {token.line}")
        
        if value and token.value != value:
            raise SyntaxError(f"Expected '{value}' but got '{token.value}' at line {token.line}")
        
        return self.advance()
    
    def peek_value(self, offset: int = 0) -> str:
        """Peek at token value."""
        pos = self.pos + offset
        if pos >= len(self.tokens):
            return ""
        return self.tokens[pos].value
    
    # Compilation methods
    
    def compile_class(self) -> None:
        """Compile: 'class' className '{' classVarDec* subroutineDec* '}'"""
        self.expect(TokenType.KEYWORD, 'class')
        self.class_name = self.expect(TokenType.IDENTIFIER).value
        self.expect(TokenType.SYMBOL, '{')
        
        # Class variable declarations
        while self.peek_value() in ('static', 'field'):
            self.compile_class_var_dec()
        
        # Subroutine declarations
        while self.peek_value() in ('constructor', 'function', 'method'):
            self.compile_subroutine()
        
        self.expect(TokenType.SYMBOL, '}')
    
    def compile_class_var_dec(self) -> None:
        """Compile: ('static'|'field') type varName (',' varName)* ';'"""
        kind_str = self.advance().value
        kind = SymbolKind.STATIC if kind_str == 'static' else SymbolKind.FIELD
        
        var_type = self.advance().value  # type
        var_name = self.expect(TokenType.IDENTIFIER).value
        self.symbols.define(var_name, var_type, kind)
        
        while self.peek_value() == ',':
            self.advance()  # ,
            var_name = self.expect(TokenType.IDENTIFIER).value
            self.symbols.define(var_name, var_type, kind)
        
        self.expect(TokenType.SYMBOL, ';')
    
    def compile_subroutine(self) -> None:
        """Compile: ('constructor'|'function'|'method') ('void'|type) 
           subroutineName '(' parameterList ')' subroutineBody"""
        self.symbols.start_subroutine()
        self.label_counter = 0
        
        kind = self.advance().value  # constructor/function/method
        return_type = self.advance().value  # return type
        name = self.expect(TokenType.IDENTIFIER).value
        
        # Methods have implicit 'this' as first argument
        if kind == 'method':
            self.symbols.define('this', self.class_name, SymbolKind.ARG)
        
        self.expect(TokenType.SYMBOL, '(')
        self.compile_parameter_list()
        self.expect(TokenType.SYMBOL, ')')
        
        # Subroutine body
        self.expect(TokenType.SYMBOL, '{')
        
        # Variable declarations
        while self.peek_value() == 'var':
            self.compile_var_dec()
        
        # Write function declaration
        func_name = f"{self.class_name}.{name}"
        n_locals = self.symbols.var_count(SymbolKind.VAR)
        self.writer.write_function(func_name, n_locals)
        
        # Constructor: allocate memory and set 'this'
        if kind == 'constructor':
            n_fields = self.symbols.var_count(SymbolKind.FIELD)
            self.writer.write_push('constant', n_fields)
            self.writer.write_call('Memory.alloc', 1)
            self.writer.write_pop('pointer', 0)
        
        # Method: set 'this' from argument 0
        elif kind == 'method':
            self.writer.write_push('argument', 0)
            self.writer.write_pop('pointer', 0)
        
        # Compile statements
        self.compile_statements()
        
        self.expect(TokenType.SYMBOL, '}')
    
    def compile_parameter_list(self) -> None:
        """Compile: ((type varName) (',' type varName)*)?"""
        if self.peek_value() == ')':
            return
        
        var_type = self.advance().value
        var_name = self.expect(TokenType.IDENTIFIER).value
        self.symbols.define(var_name, var_type, SymbolKind.ARG)
        
        while self.peek_value() == ',':
            self.advance()  # ,
            var_type = self.advance().value
            var_name = self.expect(TokenType.IDENTIFIER).value
            self.symbols.define(var_name, var_type, SymbolKind.ARG)
    
    def compile_var_dec(self) -> None:
        """Compile: 'var' type varName (',' varName)* ';'"""
        self.expect(TokenType.KEYWORD, 'var')
        var_type = self.advance().value
        var_name = self.expect(TokenType.IDENTIFIER).value
        self.symbols.define(var_name, var_type, SymbolKind.VAR)
        
        while self.peek_value() == ',':
            self.advance()  # ,
            var_name = self.expect(TokenType.IDENTIFIER).value
            self.symbols.define(var_name, var_type, SymbolKind.VAR)
        
        self.expect(TokenType.SYMBOL, ';')
    
    def compile_statements(self) -> None:
        """Compile: statement*"""
        while self.peek_value() in ('let', 'if', 'while', 'do', 'return'):
            if self.peek_value() == 'let':
                self.compile_let()
            elif self.peek_value() == 'if':
                self.compile_if()
            elif self.peek_value() == 'while':
                self.compile_while()
            elif self.peek_value() == 'do':
                self.compile_do()
            elif self.peek_value() == 'return':
                self.compile_return()
    
    def compile_let(self) -> None:
        """Compile: 'let' varName ('[' expression ']')? '=' expression ';'"""
        self.expect(TokenType.KEYWORD, 'let')
        var_name = self.expect(TokenType.IDENTIFIER).value
        
        is_array = False
        if self.peek_value() == '[':
            is_array = True
            self.advance()  # [
            
            # Push base address
            segment = self.symbols.segment_of(var_name)
            index = self.symbols.index_of(var_name)
            self.writer.write_push(segment, index)
            
            # Compile index expression
            self.compile_expression()
            self.expect(TokenType.SYMBOL, ']')
            
            # Compute address: base + index
            self.writer.write_arithmetic('add')
        
        self.expect(TokenType.SYMBOL, '=')
        self.compile_expression()
        self.expect(TokenType.SYMBOL, ';')
        
        if is_array:
            # Pop value to temp, set THAT, then pop to THAT[0]
            self.writer.write_pop('temp', 0)
            self.writer.write_pop('pointer', 1)
            self.writer.write_push('temp', 0)
            self.writer.write_pop('that', 0)
        else:
            segment = self.symbols.segment_of(var_name)
            index = self.symbols.index_of(var_name)
            self.writer.write_pop(segment, index)
    
    def compile_if(self) -> None:
        """Compile: 'if' '(' expression ')' '{' statements '}' 
           ('else' '{' statements '}')?"""
        label_false = f"IF_FALSE{self.label_counter}"
        label_end = f"IF_END{self.label_counter}"
        self.label_counter += 1
        
        self.expect(TokenType.KEYWORD, 'if')
        self.expect(TokenType.SYMBOL, '(')
        self.compile_expression()
        self.expect(TokenType.SYMBOL, ')')
        
        # If false, jump to else/end
        self.writer.write_arithmetic('not')
        self.writer.write_if(label_false)
        
        self.expect(TokenType.SYMBOL, '{')
        self.compile_statements()
        self.expect(TokenType.SYMBOL, '}')
        
        if self.peek_value() == 'else':
            self.writer.write_goto(label_end)
            self.writer.write_label(label_false)
            
            self.advance()  # else
            self.expect(TokenType.SYMBOL, '{')
            self.compile_statements()
            self.expect(TokenType.SYMBOL, '}')
            
            self.writer.write_label(label_end)
        else:
            self.writer.write_label(label_false)
    
    def compile_while(self) -> None:
        """Compile: 'while' '(' expression ')' '{' statements '}'"""
        label_start = f"WHILE_START{self.label_counter}"
        label_end = f"WHILE_END{self.label_counter}"
        self.label_counter += 1
        
        self.writer.write_label(label_start)
        
        self.expect(TokenType.KEYWORD, 'while')
        self.expect(TokenType.SYMBOL, '(')
        self.compile_expression()
        self.expect(TokenType.SYMBOL, ')')
        
        # If false, exit loop
        self.writer.write_arithmetic('not')
        self.writer.write_if(label_end)
        
        self.expect(TokenType.SYMBOL, '{')
        self.compile_statements()
        self.expect(TokenType.SYMBOL, '}')
        
        self.writer.write_goto(label_start)
        self.writer.write_label(label_end)
    
    def compile_do(self) -> None:
        """Compile: 'do' subroutineCall ';'"""
        self.expect(TokenType.KEYWORD, 'do')
        self.compile_subroutine_call()
        self.expect(TokenType.SYMBOL, ';')
        
        # Discard return value
        self.writer.write_pop('temp', 0)
    
    def compile_return(self) -> None:
        """Compile: 'return' expression? ';'"""
        self.expect(TokenType.KEYWORD, 'return')
        
        if self.peek_value() != ';':
            self.compile_expression()
        else:
            # Void function: return 0
            self.writer.write_push('constant', 0)
        
        self.writer.write_return()
        self.expect(TokenType.SYMBOL, ';')
    
    def compile_expression(self) -> None:
        """Compile: term (op term)*"""
        self.compile_term()
        
        while self.peek_value() in self.BINARY_OPS:
            op = self.advance().value
            self.compile_term()
            
            # Handle multiplication and division as function calls
            cmd = self.BINARY_OPS[op]
            if cmd.startswith('call'):
                self.writer.output.append(cmd)
            else:
                self.writer.write_arithmetic(cmd)
    
    def compile_term(self) -> None:
        """Compile: integerConstant | stringConstant | keywordConstant |
           varName | varName '[' expression ']' | subroutineCall |
           '(' expression ')' | unaryOp term"""
        token = self.current()
        
        # Integer constant
        if token.type == TokenType.INT_CONST:
            self.advance()
            self.writer.write_push('constant', int(token.value))
        
        # String constant
        elif token.type == TokenType.STRING_CONST:
            self.advance()
            self.compile_string_constant(token.value)
        
        # Keyword constant (true, false, null, this)
        elif token.type == TokenType.KEYWORD and token.value in ('true', 'false', 'null', 'this'):
            self.advance()
            if token.value == 'true':
                self.writer.write_push('constant', 0)
                self.writer.write_arithmetic('not')  # -1
            elif token.value in ('false', 'null'):
                self.writer.write_push('constant', 0)
            else:  # this
                self.writer.write_push('pointer', 0)
        
        # Grouped expression
        elif token.type == TokenType.SYMBOL and token.value == '(':
            self.advance()  # (
            self.compile_expression()
            self.expect(TokenType.SYMBOL, ')')
        
        # Unary operator
        elif token.type == TokenType.SYMBOL and token.value in self.UNARY_OPS:
            op = self.advance().value
            self.compile_term()
            self.writer.write_arithmetic(self.UNARY_OPS[op])
        
        # Identifier: variable, array access, or subroutine call
        elif token.type == TokenType.IDENTIFIER:
            next_token = self.peek_value(1)
            
            if next_token == '[':
                # Array access: varName[expression]
                var_name = self.advance().value
                self.advance()  # [
                
                segment = self.symbols.segment_of(var_name)
                index = self.symbols.index_of(var_name)
                self.writer.write_push(segment, index)
                
                self.compile_expression()
                self.expect(TokenType.SYMBOL, ']')
                
                self.writer.write_arithmetic('add')
                self.writer.write_pop('pointer', 1)
                self.writer.write_push('that', 0)
            
            elif next_token in ('(', '.'):
                # Subroutine call
                self.compile_subroutine_call()
            
            else:
                # Simple variable
                var_name = self.advance().value
                segment = self.symbols.segment_of(var_name)
                index = self.symbols.index_of(var_name)
                
                if segment is None:
                    raise SyntaxError(f"Undefined variable: {var_name}")
                
                self.writer.write_push(segment, index)
        
        else:
            raise SyntaxError(f"Unexpected token: {token.value} at line {token.line}")
    
    def compile_subroutine_call(self) -> None:
        """Compile: subroutineName '(' expressionList ')' |
           (className | varName) '.' subroutineName '(' expressionList ')'"""
        name = self.expect(TokenType.IDENTIFIER).value
        n_args = 0
        
        if self.peek_value() == '.':
            self.advance()  # .
            subroutine_name = self.expect(TokenType.IDENTIFIER).value
            
            # Check if name is a variable (method call on object)
            var_type = self.symbols.type_of(name)
            if var_type:
                # Push object reference as first argument
                segment = self.symbols.segment_of(name)
                index = self.symbols.index_of(name)
                self.writer.write_push(segment, index)
                n_args = 1
                name = f"{var_type}.{subroutine_name}"
            else:
                # Static function call
                name = f"{name}.{subroutine_name}"
        
        else:
            # Method call on current object
            self.writer.write_push('pointer', 0)
            n_args = 1
            name = f"{self.class_name}.{name}"
        
        self.expect(TokenType.SYMBOL, '(')
        n_args += self.compile_expression_list()
        self.expect(TokenType.SYMBOL, ')')
        
        self.writer.write_call(name, n_args)
    
    def compile_expression_list(self) -> int:
        """Compile: (expression (',' expression)*)? Returns number of expressions."""
        if self.peek_value() == ')':
            return 0
        
        count = 1
        self.compile_expression()
        
        while self.peek_value() == ',':
            self.advance()  # ,
            self.compile_expression()
            count += 1
        
        return count
    
    def compile_string_constant(self, string: str) -> None:
        """Generate code to create a string constant."""
        # Create string object
        self.writer.write_push('constant', len(string))
        self.writer.write_call('String.new', 1)
        
        # Append each character
        for char in string:
            self.writer.write_push('constant', ord(char))
            self.writer.write_call('String.appendChar', 2)


def compile_jack(source: str) -> str:
    """Compile Jack source code to VM code."""
    compiler = Compiler()
    return compiler.compile(source)


# Testing
if __name__ == "__main__":
    print("=" * 60)
    print("Jack Compiler Tests")
    print("=" * 60)
    
    # Test 1: Simple class
    print("\n1. Simple class test:")
    jack_code = """
    class Main {
        function void main() {
            var int x, y;
            let x = 5;
            let y = x + 3;
            return;
        }
    }
    """
    try:
        vm_code = compile_jack(jack_code)
        print(f"   Generated {vm_code.count(chr(10)) + 1} lines of VM code")
        print("   First 10 lines:")
        for line in vm_code.split('\n')[:10]:
            print(f"      {line}")
    except Exception as e:
        print(f"   Error: {e}")
    
    # Test 2: Arithmetic
    print("\n2. Arithmetic test:")
    jack_code = """
    class Calc {
        function int add(int a, int b) {
            return a + b;
        }
        
        function int compute() {
            var int result;
            let result = Calc.add(2, 3);
            return result * 2;
        }
    }
    """
    try:
        vm_code = compile_jack(jack_code)
        print(f"   Generated {vm_code.count(chr(10)) + 1} lines of VM code")
    except Exception as e:
        print(f"   Error: {e}")
    
    # Test 3: Control flow
    print("\n3. Control flow test:")
    jack_code = """
    class Flow {
        function int max(int a, int b) {
            if (a > b) {
                return a;
            } else {
                return b;
            }
        }
        
        function int sum(int n) {
            var int i, total;
            let i = 1;
            let total = 0;
            while (i < n) {
                let total = total + i;
                let i = i + 1;
            }
            return total;
        }
    }
    """
    try:
        vm_code = compile_jack(jack_code)
        print(f"   Generated {vm_code.count(chr(10)) + 1} lines of VM code")
    except Exception as e:
        print(f"   Error: {e}")
    
    # Test 4: Object-oriented
    print("\n4. Object-oriented test:")
    jack_code = """
    class Point {
        field int x, y;
        
        constructor Point new(int ax, int ay) {
            let x = ax;
            let y = ay;
            return this;
        }
        
        method int getX() {
            return x;
        }
        
        method void setX(int val) {
            let x = val;
            return;
        }
        
        method int distance(Point other) {
            var int dx, dy;
            let dx = x - other.getX();
            let dy = y - other.getX();
            return dx + dy;
        }
    }
    """
    try:
        vm_code = compile_jack(jack_code)
        print(f"   Generated {vm_code.count(chr(10)) + 1} lines of VM code")
    except Exception as e:
        print(f"   Error: {e}")
    
    print("\n" + "=" * 60)
