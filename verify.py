"""
Quick Verification Script

Tests each component individually without complex cross-package imports.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
print("=" * 60)
print("COMPUTING STACK VERIFICATION")
print("=" * 60)

# Test 1: Assembler
print("\n1. Testing Assembler...")
sys.path.insert(0, str(PROJECT_ROOT / "02_assembler"))
try:
    from assembler import assemble, assemble_to_int
    
    asm_code = """
    @10
    D=A
    @20
    D=D+A
    @0
    M=D
    """
    binary = assemble(asm_code)
    assert len(binary) == 6
    print(f"   ✓ Assembler works! Generated {len(binary)} instructions")
except Exception as e:
    print(f"   ✗ Assembler error: {e}")

# Test 2: VM Translator
print("\n2. Testing VM Translator...")
sys.path.insert(0, str(PROJECT_ROOT / "03_vm_translator"))
try:
    from vm_translator import translate
    
    vm_code = """
    push constant 10
    push constant 20
    add
    """
    asm = translate(vm_code)
    assert "// push constant 10" in asm
    print(f"   ✓ VM Translator works! Generated {asm.count(chr(10))} lines")
except Exception as e:
    print(f"   ✗ VM Translator error: {e}")

# Test 3: Compiler
print("\n3. Testing Compiler...")
sys.path.insert(0, str(PROJECT_ROOT / "04_compiler"))
try:
    from compiler import compile_jack
    
    jack_code = """
    class Test {
        function int add(int a, int b) {
            return a + b;
        }
    }
    """
    vm = compile_jack(jack_code)
    assert "function Test.add" in vm
    print(f"   ✓ Compiler works! Generated {vm.count(chr(10))} lines of VM code")
except Exception as e:
    print(f"   ✗ Compiler error: {e}")

# Test 4: Networking - Transport
print("\n4. Testing Transport Protocols...")
sys.path.insert(0, str(PROJECT_ROOT / "06_networks"))
sys.path.insert(0, str(PROJECT_ROOT / "06_networks" / "transport"))
try:
    from reliable_transport import StopAndWait, GoBackN, SelectiveRepeat
    
    saw = StopAndWait()
    saw.send([b"test1", b"test2"])
    while not saw.is_finished():
        packet = saw.get_next_packet()
        if packet:
            saw.receive_ack(packet[0])
    
    assert saw.stats.packets_sent == 2
    print(f"   ✓ Transport protocols work! Sent {saw.stats.packets_sent} packets")
except Exception as e:
    print(f"   ✗ Transport error: {e}")

# Test 5: Networking - Congestion Control
print("\n5. Testing Congestion Control...")
sys.path.insert(0, str(PROJECT_ROOT / "06_networks" / "congestion"))
try:
    from congestion_control import TCPReno, TCPCUBIC
    
    tcp = TCPReno()
    for _ in range(10):
        tcp.on_ack()
    
    initial_cwnd = tcp.cwnd
    tcp.on_timeout()
    
    assert tcp.cwnd < initial_cwnd
    print(f"   ✓ Congestion control works! cwnd dropped from {initial_cwnd:.1f} to {tcp.cwnd:.1f}")
except Exception as e:
    print(f"   ✗ Congestion control error: {e}")

# Test 6: Networking - Routing
print("\n6. Testing Routing Algorithms...")
sys.path.insert(0, str(PROJECT_ROOT / "06_networks" / "routing"))
try:
    from routing import Graph, dijkstra, LinkStateRouting
    
    g = Graph()
    g.add_edge("A", "B", 1)
    g.add_edge("B", "C", 1)
    g.add_edge("A", "C", 3)
    
    results = dijkstra(g, "A")
    
    assert results["C"][0] == 2  # Shortest path A->B->C = 2
    print(f"   ✓ Routing algorithms work! Shortest A→C = {results['C'][0]}")
except Exception as e:
    print(f"   ✗ Routing error: {e}")

# Test 7: Hardware (standalone test without relative imports)
print("\n7. Testing Hardware Components...")
sys.path.insert(0, str(PROJECT_ROOT / "01_hardware" / "hdl_simulator"))
try:
    from primitives import NAND, Not, And, Or
    
    # Test NAND gate
    nand = NAND()
    nand.set_input("a", 1)
    nand.set_input("b", 1)
    nand.evaluate()
    assert nand.get_output("out") == 0
    
    # Test NOT gate
    not_gate = Not()
    not_gate.set_input("in_", 1)
    not_gate.evaluate()
    assert not_gate.get_output("out") == 0
    
    print(f"   ✓ Hardware primitives work! NAND(1,1)=0, NOT(1)=0")
except Exception as e:
    print(f"   ✗ Hardware error: {e}")

# Summary
print("\n" + "=" * 60)
print("VERIFICATION COMPLETE")
print("=" * 60)
print()
print("Project implements:")
print("• Hardware: NAND gates, combinational & sequential logic")
print("• Software: Assembler, VM Translator, Compiler")
print("• Network:  Transport, Congestion Control, Routing")
print()
print("See individual module __main__ blocks for detailed tests.")
