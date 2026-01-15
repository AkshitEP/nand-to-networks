"""
HDL Parser - Parses Hardware Description Language into AST

The parser converts a token stream into an Abstract Syntax Tree (AST)
representing the chip's structure.

HDL Grammar (simplified):
    chip        -> 'CHIP' IDENTIFIER '{' chip_body '}'
    chip_body   -> input_decl output_decl parts_decl
    input_decl  -> 'IN' pin_list ';'
    output_decl -> 'OUT' pin_list ';'
    pin_list    -> pin (',' pin)*
    pin         -> IDENTIFIER ('[' NUMBER ']')?
    parts_decl  -> 'PARTS:' part_list
    part_list   -> part*
    part        -> IDENTIFIER '(' connection_list ')' ';'
    connection  -> IDENTIFIER '=' IDENTIFIER ('[' index_spec ']')?
    index_spec  -> NUMBER | NUMBER '..' NUMBER
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Any
from .lexer import Token, TokenType, HDLLexer


# ============================================================================
# AST Node Classes
# ============================================================================

@dataclass
class PinDecl:
    """Pin declaration (input or output)."""
    name: str
    width: int = 1  # Default single bit
    
    def __repr__(self) -> str:
        if self.width == 1:
            return f"Pin({self.name})"
        return f"Pin({self.name}[{self.width}])"


@dataclass
class PinRef:
    """Reference to a pin, possibly with indexing."""
    name: str
    start_bit: Optional[int] = None  # For [i] or [i..j]
    end_bit: Optional[int] = None    # For [i..j], None for single bit
    
    def __repr__(self) -> str:
        if self.start_bit is None:
            return self.name
        if self.end_bit is None:
            return f"{self.name}[{self.start_bit}]"
        return f"{self.name}[{self.start_bit}..{self.end_bit}]"


@dataclass
class Connection:
    """A connection between a part's pin and a chip's pin/wire."""
    part_pin: str      # Pin on the part
    chip_pin: PinRef   # Pin/wire on the chip


@dataclass
class PartInstance:
    """Instance of a part (another chip) used in PARTS section."""
    chip_name: str
    connections: List[Connection]
    
    def __repr__(self) -> str:
        conns = ", ".join(f"{c.part_pin}={c.chip_pin}" for c in self.connections)
        return f"{self.chip_name}({conns})"


@dataclass
class ChipDef:
    """Complete chip definition - the root of the AST."""
    name: str
    inputs: List[PinDecl]
    outputs: List[PinDecl]
    parts: List[PartInstance]
    is_builtin: bool = False
    clocked_pins: List[str] = field(default_factory=list)
    
    def __repr__(self) -> str:
        return (
            f"ChipDef({self.name})\n"
            f"  IN:  {self.inputs}\n"
            f"  OUT: {self.outputs}\n"
            f"  PARTS: {len(self.parts)} parts"
        )


# ============================================================================
# Parser
# ============================================================================

class HDLParser:
    """
    Recursive descent parser for HDL.
    
    Converts token stream to AST.
    """
    
    def __init__(self, tokens: List[Token]):
        """Initialize parser with token list."""
        self.tokens = tokens
        self.pos = 0
    
    def peek(self, offset: int = 0) -> Token:
        """Look at token at current position + offset."""
        pos = self.pos + offset
        if pos >= len(self.tokens):
            return self.tokens[-1]  # Return EOF
        return self.tokens[pos]
    
    def current(self) -> Token:
        """Get current token."""
        return self.peek(0)
    
    def advance(self) -> Token:
        """Consume and return current token."""
        token = self.current()
        if token.type != TokenType.EOF:
            self.pos += 1
        return token
    
    def expect(self, token_type: TokenType, message: str = None) -> Token:
        """Expect current token to be of given type, then advance."""
        token = self.current()
        if token.type != token_type:
            if message:
                raise SyntaxError(f"{message} at line {token.line}")
            raise SyntaxError(
                f"Expected {token_type.name} but got {token.type.name} "
                f"at line {token.line}, column {token.column}"
            )
        return self.advance()
    
    def match(self, token_type: TokenType) -> bool:
        """Check if current token matches type, advance if so."""
        if self.current().type == token_type:
            self.advance()
            return True
        return False
    
    def parse(self) -> ChipDef:
        """Parse chip definition - entry point."""
        return self.parse_chip()
    
    def parse_chip(self) -> ChipDef:
        """Parse: 'CHIP' IDENTIFIER '{' chip_body '}'"""
        self.expect(TokenType.CHIP, "Expected 'CHIP' keyword")
        
        name_token = self.expect(TokenType.IDENTIFIER, "Expected chip name")
        chip_name = name_token.value
        
        self.expect(TokenType.LBRACE, "Expected '{' after chip name")
        
        # Parse chip body
        inputs = []
        outputs = []
        parts = []
        is_builtin = False
        clocked = []
        
        while not self.match(TokenType.RBRACE):
            if self.current().type == TokenType.EOF:
                raise SyntaxError("Unexpected end of file in chip definition")
            
            if self.current().type == TokenType.IN:
                inputs = self.parse_in_declaration()
            elif self.current().type == TokenType.OUT:
                outputs = self.parse_out_declaration()
            elif self.current().type == TokenType.PARTS:
                parts = self.parse_parts()
            elif self.current().type == TokenType.BUILTIN:
                self.advance()
                is_builtin = True
                self.expect(TokenType.IDENTIFIER, "Expected builtin chip name")
                self.expect(TokenType.SEMICOLON)
            elif self.current().type == TokenType.CLOCKED:
                clocked = self.parse_clocked()
            else:
                raise SyntaxError(
                    f"Unexpected token {self.current().type.name} in chip body "
                    f"at line {self.current().line}"
                )
        
        return ChipDef(
            name=chip_name,
            inputs=inputs,
            outputs=outputs,
            parts=parts,
            is_builtin=is_builtin,
            clocked_pins=clocked
        )
    
    def parse_in_declaration(self) -> List[PinDecl]:
        """Parse: 'IN' pin_list ';'"""
        self.expect(TokenType.IN)
        pins = self.parse_pin_list()
        self.expect(TokenType.SEMICOLON, "Expected ';' after IN declaration")
        return pins
    
    def parse_out_declaration(self) -> List[PinDecl]:
        """Parse: 'OUT' pin_list ';'"""
        self.expect(TokenType.OUT)
        pins = self.parse_pin_list()
        self.expect(TokenType.SEMICOLON, "Expected ';' after OUT declaration")
        return pins
    
    def parse_clocked(self) -> List[str]:
        """Parse: 'CLOCKED' identifier_list ';'"""
        self.expect(TokenType.CLOCKED)
        pins = []
        
        name = self.expect(TokenType.IDENTIFIER).value
        pins.append(name)
        
        while self.match(TokenType.COMMA):
            name = self.expect(TokenType.IDENTIFIER).value
            pins.append(name)
        
        self.expect(TokenType.SEMICOLON)
        return pins
    
    def parse_pin_list(self) -> List[PinDecl]:
        """Parse: pin (',' pin)*"""
        pins = [self.parse_pin()]
        
        while self.match(TokenType.COMMA):
            pins.append(self.parse_pin())
        
        return pins
    
    def parse_pin(self) -> PinDecl:
        """Parse: IDENTIFIER ('[' NUMBER ']')?"""
        name = self.expect(TokenType.IDENTIFIER, "Expected pin name").value
        width = 1
        
        if self.match(TokenType.LBRACKET):
            width_token = self.expect(TokenType.NUMBER, "Expected bus width")
            width = int(width_token.value)
            self.expect(TokenType.RBRACKET, "Expected ']' after bus width")
        
        return PinDecl(name, width)
    
    def parse_parts(self) -> List[PartInstance]:
        """Parse: 'PARTS:' part*"""
        self.expect(TokenType.PARTS)
        self.expect(TokenType.COLON, "Expected ':' after PARTS")
        
        parts = []
        while (self.current().type == TokenType.IDENTIFIER and 
               self.current().type != TokenType.RBRACE and
               self.current().type != TokenType.EOF):
            parts.append(self.parse_part())
        
        return parts
    
    def parse_part(self) -> PartInstance:
        """Parse: IDENTIFIER '(' connection_list ')' ';'"""
        chip_name = self.expect(TokenType.IDENTIFIER, "Expected part name").value
        
        self.expect(TokenType.LPAREN, "Expected '(' after part name")
        connections = self.parse_connection_list()
        self.expect(TokenType.RPAREN, "Expected ')' after connections")
        self.expect(TokenType.SEMICOLON, "Expected ';' after part")
        
        return PartInstance(chip_name, connections)
    
    def parse_connection_list(self) -> List[Connection]:
        """Parse: connection (',' connection)*"""
        if self.current().type == TokenType.RPAREN:
            return []  # Empty connection list
        
        connections = [self.parse_connection()]
        
        while self.match(TokenType.COMMA):
            connections.append(self.parse_connection())
        
        return connections
    
    def parse_connection(self) -> Connection:
        """Parse: IDENTIFIER '=' pin_ref"""
        part_pin = self.expect(TokenType.IDENTIFIER, "Expected part pin name").value
        self.expect(TokenType.EQUALS, "Expected '=' in connection")
        chip_pin = self.parse_pin_ref()
        
        return Connection(part_pin, chip_pin)
    
    def parse_pin_ref(self) -> PinRef:
        """Parse: IDENTIFIER ('[' index_spec ']')? | 'true' | 'false'"""
        if self.match(TokenType.TRUE):
            return PinRef("true")
        if self.match(TokenType.FALSE):
            return PinRef("false")
        
        name = self.expect(TokenType.IDENTIFIER, "Expected pin name").value
        
        start_bit = None
        end_bit = None
        
        if self.match(TokenType.LBRACKET):
            start_token = self.expect(TokenType.NUMBER, "Expected bit index")
            start_bit = int(start_token.value)
            
            if self.match(TokenType.DOTDOT):
                end_token = self.expect(TokenType.NUMBER, "Expected end bit index")
                end_bit = int(end_token.value)
            
            self.expect(TokenType.RBRACKET, "Expected ']' after index")
        
        return PinRef(name, start_bit, end_bit)


def parse_file(filepath: str) -> ChipDef:
    """Convenience function to parse an HDL file."""
    with open(filepath, 'r') as f:
        source = f.read()
    return parse_string(source)


def parse_string(source: str) -> ChipDef:
    """Convenience function to parse an HDL string."""
    lexer = HDLLexer(source)
    tokens = lexer.tokenize()
    parser = HDLParser(tokens)
    return parser.parse()


# Example usage
if __name__ == "__main__":
    test_source = """
    CHIP And {
        IN a, b;
        OUT out;
        
        PARTS:
        Nand(a=a, b=b, out=nandOut);
        Nand(a=nandOut, b=nandOut, out=out);
    }
    """
    
    chip = parse_string(test_source)
    print(chip)
    print("\nParts:")
    for part in chip.parts:
        print(f"  {part}")
