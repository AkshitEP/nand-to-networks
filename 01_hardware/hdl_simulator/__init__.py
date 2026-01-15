"""
HDL Simulator Package

A custom Hardware Description Language parser and simulation engine.
Simulates digital circuits from NAND gates up to complete CPU.
"""

from .primitives import NAND, DFF
from .simulator import HDLSimulator
from .parser import HDLParser
from .lexer import HDLLexer

__all__ = ['NAND', 'DFF', 'HDLSimulator', 'HDLParser', 'HDLLexer']
__version__ = '1.0.0'
