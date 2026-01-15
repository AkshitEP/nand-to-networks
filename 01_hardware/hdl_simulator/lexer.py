"""
HDL Lexer - Tokenizes Hardware Description Language Files

This lexer converts HDL source code into a stream of tokens for parsing.

HDL Syntax Elements:
- Keywords: CHIP, IN, OUT, PARTS, BUILTIN, CLOCKED
- Identifiers: chip names, pin names
- Symbols: {, }, (, ), ;, =, ,, [, ], ..
- Numbers: for bus indices
- Comments: // single line, /* multi-line */
"""

import re
from enum import Enum, auto
from dataclasses import dataclass
from typing import List, Iterator, Optional


class TokenType(Enum):
    """Token types for HDL."""
    # Keywords
    CHIP = auto()
    IN = auto()
    OUT = auto()
    PARTS = auto()
    BUILTIN = auto()
    CLOCKED = auto()
    
    # Literals
    IDENTIFIER = auto()
    NUMBER = auto()
    
    # Symbols
    LBRACE = auto()      # {
    RBRACE = auto()      # }
    LPAREN = auto()      # (
    RPAREN = auto()      # )
    LBRACKET = auto()    # [
    RBRACKET = auto()    # ]
    SEMICOLON = auto()   # ;
    COLON = auto()       # :
    COMMA = auto()       # ,
    EQUALS = auto()      # =
    DOTDOT = auto()      # ..
    
    # Special
    TRUE = auto()
    FALSE = auto()
    EOF = auto()
    

@dataclass
class Token:
    """A single token from the HDL source."""
    type: TokenType
    value: str
    line: int
    column: int
    
    def __repr__(self) -> str:
        return f"Token({self.type.name}, {self.value!r}, line={self.line})"


class HDLLexer:
    """
    Lexical analyzer for HDL files.
    
    Converts source code text into a stream of tokens.
    """
    
    # Keyword mapping
    KEYWORDS = {
        'CHIP': TokenType.CHIP,
        'IN': TokenType.IN,
        'OUT': TokenType.OUT,
        'PARTS': TokenType.PARTS,
        'BUILTIN': TokenType.BUILTIN,
        'CLOCKED': TokenType.CLOCKED,
        'true': TokenType.TRUE,
        'false': TokenType.FALSE,
    }
    
    # Single-character symbols
    SYMBOLS = {
        '{': TokenType.LBRACE,
        '}': TokenType.RBRACE,
        '(': TokenType.LPAREN,
        ')': TokenType.RPAREN,
        '[': TokenType.LBRACKET,
        ']': TokenType.RBRACKET,
        ';': TokenType.SEMICOLON,
        ':': TokenType.COLON,
        ',': TokenType.COMMA,
        '=': TokenType.EQUALS,
    }
    
    def __init__(self, source: str):
        """Initialize lexer with source code."""
        self.source = source
        self.pos = 0
        self.line = 1
        self.column = 1
        self.tokens: List[Token] = []
    
    def peek(self, offset: int = 0) -> Optional[str]:
        """Look at character at current position + offset."""
        pos = self.pos + offset
        if pos >= len(self.source):
            return None
        return self.source[pos]
    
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
    
    def skip_whitespace(self) -> None:
        """Skip whitespace characters."""
        while self.peek() and self.peek().isspace():
            self.advance()
    
    def skip_comment(self) -> bool:
        """Skip comment if present. Returns True if comment was skipped."""
        if self.peek() == '/' and self.peek(1) == '/':
            # Single-line comment
            while self.peek() and self.peek() != '\n':
                self.advance()
            return True
        
        if self.peek() == '/' and self.peek(1) == '*':
            # Multi-line comment
            self.advance()  # /
            self.advance()  # *
            while True:
                if self.peek() is None:
                    raise SyntaxError(f"Unterminated comment at line {self.line}")
                if self.peek() == '*' and self.peek(1) == '/':
                    self.advance()  # *
                    self.advance()  # /
                    break
                self.advance()
            return True
        
        return False
    
    def read_identifier(self) -> Token:
        """Read an identifier or keyword."""
        start_line = self.line
        start_col = self.column
        chars = []
        
        while self.peek() and (self.peek().isalnum() or self.peek() == '_'):
            chars.append(self.advance())
        
        value = ''.join(chars)
        token_type = self.KEYWORDS.get(value, TokenType.IDENTIFIER)
        
        return Token(token_type, value, start_line, start_col)
    
    def read_number(self) -> Token:
        """Read a numeric literal."""
        start_line = self.line
        start_col = self.column
        chars = []
        
        while self.peek() and self.peek().isdigit():
            chars.append(self.advance())
        
        return Token(TokenType.NUMBER, ''.join(chars), start_line, start_col)
    
    def tokenize(self) -> List[Token]:
        """Tokenize the entire source and return list of tokens."""
        self.tokens = []
        
        while True:
            # Skip whitespace and comments
            self.skip_whitespace()
            while self.skip_comment():
                self.skip_whitespace()
            
            # Check for end of source
            if self.peek() is None:
                self.tokens.append(Token(TokenType.EOF, '', self.line, self.column))
                break
            
            start_line = self.line
            start_col = self.column
            char = self.peek()
            
            # Check for .. (dot-dot for ranges)
            if char == '.' and self.peek(1) == '.':
                self.advance()
                self.advance()
                self.tokens.append(Token(TokenType.DOTDOT, '..', start_line, start_col))
            
            # Single-character symbols
            elif char in self.SYMBOLS:
                self.advance()
                self.tokens.append(Token(self.SYMBOLS[char], char, start_line, start_col))
            
            # Identifiers and keywords
            elif char.isalpha() or char == '_':
                self.tokens.append(self.read_identifier())
            
            # Numbers
            elif char.isdigit():
                self.tokens.append(self.read_number())
            
            else:
                raise SyntaxError(f"Unexpected character '{char}' at line {self.line}, column {self.column}")
        
        return self.tokens
    
    def __iter__(self) -> Iterator[Token]:
        """Allow iteration over tokens."""
        if not self.tokens:
            self.tokenize()
        return iter(self.tokens)


def tokenize_file(filepath: str) -> List[Token]:
    """Convenience function to tokenize an HDL file."""
    with open(filepath, 'r') as f:
        source = f.read()
    lexer = HDLLexer(source)
    return lexer.tokenize()


def tokenize_string(source: str) -> List[Token]:
    """Convenience function to tokenize an HDL string."""
    lexer = HDLLexer(source)
    return lexer.tokenize()


# Example usage and testing
if __name__ == "__main__":
    # Test HDL source
    test_source = """
    // This is a comment
    CHIP And {
        IN a, b;
        OUT out;
        
        PARTS:
        /* Multi-line
           comment */
        Nand(a=a, b=b, out=nandOut);
        Nand(a=nandOut, b=nandOut, out=out);
    }
    """
    
    lexer = HDLLexer(test_source)
    tokens = lexer.tokenize()
    
    print("Tokens:")
    for token in tokens:
        print(f"  {token}")
