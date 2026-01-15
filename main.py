"""
Computer from Scratch Main Entry Point

This script provides a unified interface to all components of the
computing stack and demonstrates the complete pipeline.
"""

import sys
import os
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

# Add numbered directories to path (they have non-standard names)
for subdir in ['01_hardware', '02_assembler', '03_vm_translator', '04_compiler', '06_networks']:
    sys.path.insert(0, str(PROJECT_ROOT / subdir))

# Create aliases for cleaner imports
hardware = PROJECT_ROOT / '01_hardware'
sys.path.insert(0, str(hardware))

# Import from the packages
from assembler import assemble, assemble_to_int, Assembler
from vm_translator import translate as vm_translate, VMTranslator
from compiler import compile_jack, Compiler


def demo_hardware():
    """Demonstrate hardware simulation."""
    print("\n" + "=" * 60)
    print("HARDWARE DEMONSTRATION")
    print("=" * 60)
    
    from hdl_simulator import HDLSimulator
    from alu import ALU
    from memory import Register, PC
    from cpu import Computer, encode_a_instruction, encode_c_instruction
    
    # 1. Basic gates
    print("\n1. Logic Gates (all built from NAND):")
    sim = HDLSimulator()
    
    for gate in ['Not', 'And', 'Or', 'Xor']:
        chip = sim.create(gate)
        print(f"   {gate} gate loaded successfully")
    
    # 2. ALU
    print("\n2. ALU Operations:")
    alu = ALU()
    
    operations = [
        ("10 + 5", 10, 5, "000010"),   # x+y
        ("10 - 5", 10, 5, "010011"),   # x-y
        ("10 & 5", 10, 5, "000000"),   # x&y
        ("-1",     0, 0, "111010"),    # -1
    ]
    
    for name, x, y, ctrl in operations:
        result, _, _ = alu.compute(x, y, ctrl)
        print(f"   {name} = {result}")
    
    # 3. Computer execution
    print("\n3. Computer Execution (3 + 5):")
    computer = Computer()
    
    program = [
        encode_a_instruction(3),          # @3
        encode_c_instruction("A", "D"),   # D=A
        encode_a_instruction(5),          # @5
        encode_c_instruction("D+A", "D"), # D=D+A
        encode_a_instruction(0),          # @0
        encode_c_instruction("D", "M"),   # M=D
    ]
    
    computer.load_program(program)
    computer.run(10)
    
    print(f"   Result in RAM[0]: {computer.memory._ram[0]}")


def demo_software():
    """Demonstrate software stack."""
    print("\n" + "=" * 60)
    print("SOFTWARE STACK DEMONSTRATION")
    print("=" * 60)
    
    # 1. Assembler
    print("\n1. Assembler (ASM → Binary):")
    asm_code = """
    @10     // Load 10
    D=A     // D = 10
    @20     // Load 20
    D=D+A   // D = 10 + 20 = 30
    @result
    M=D     // Store in 'result'
    """
    
    binary = assemble(asm_code)
    print(f"   Input: 6 lines of assembly")
    print(f"   Output: {len(binary)} binary instructions")
    print(f"   First instruction: {binary[0]}")
    
    # 2. VM Translator
    print("\n2. VM Translator (VM → ASM):")
    vm_code = """
    push constant 10
    push constant 20
    add
    pop local 0
    """
    
    asm_output = vm_translate(vm_code)
    print(f"   Input: 4 VM commands")
    print(f"   Output: {asm_output.count(chr(10))} lines of assembly")
    
    # 3. Compiler
    print("\n3. Compiler (Jack → VM):")
    jack_code = """
    class Math {
        function int add(int a, int b) {
            return a + b;
        }
        
        function int square(int x) {
            return x * x;
        }
    }
    """
    
    vm_output = compile_jack(jack_code)
    print(f"   Input: Jack class with 2 functions")
    print(f"   Output: {vm_output.count(chr(10))} lines of VM code")
    
    # 4. Full pipeline
    print("\n4. Full Pipeline (Jack → Binary):")
    
    jack_source = """
    class Demo {
        function int compute() {
            var int result;
            let result = 42;
            return result;
        }
    }
    """
    
    # Jack → VM
    vm = compile_jack(jack_source)
    
    # VM → Assembly
    asm = vm_translate(vm)
    
    # Assembly → Binary
    binary = assemble(asm)
    
    print(f"   Jack source: 8 lines")
    print(f"   → VM code: {vm.count(chr(10))} lines")
    print(f"   → Assembly: {asm.count(chr(10))} lines")
    print(f"   → Binary: {len(binary)} instructions")


def demo_networks():
    """Demonstrate networking layer."""
    print("\n" + "=" * 60)
    print("NETWORKING DEMONSTRATION")
    print("=" * 60)
    
    from networks.transport import StopAndWait, GoBackN, SelectiveRepeat
    from networks.congestion import TCPReno, compare_congestion_control
    from networks.routing import Graph, dijkstra, LinkStateRouting
    from networks.analysis import analyze_throughput_latency_tradeoff
    
    # 1. Transport protocols
    print("\n1. Reliable Transport Protocols:")
    
    for name, klass in [("Stop-and-Wait", StopAndWait), 
                         ("Go-Back-N", GoBackN),
                         ("Selective Repeat", SelectiveRepeat)]:
        proto = klass()
        proto_stats = proto.stats
        print(f"   {name}: Initialized")
    
    # 2. Congestion control
    print("\n2. Congestion Control (TCP Reno):")
    tcp = TCPReno()
    
    # Simulate growth phase
    for _ in range(20):
        tcp.on_ack()
    
    print(f"   After 20 ACKs: cwnd = {tcp.cwnd:.1f}")
    
    # Loss event
    tcp.on_timeout()
    print(f"   After timeout: cwnd = {tcp.cwnd:.1f}")
    
    # 3. Routing
    print("\n3. Routing Algorithms:")
    
    g = Graph()
    g.add_edge("NYC", "CHI", 800)
    g.add_edge("NYC", "ATL", 900)
    g.add_edge("CHI", "DEN", 1000)
    g.add_edge("ATL", "DEN", 1400)
    g.add_edge("CHI", "LAX", 2000)
    g.add_edge("DEN", "LAX", 1000)
    
    results = dijkstra(g, "NYC")
    
    print("   Shortest paths from NYC:")
    for city, (dist, path) in sorted(results.items()):
        if city != "NYC":
            print(f"   → {city}: {dist} miles via {' → '.join(path)}")
    
    # 4. Analysis
    print("\n4. Throughput-Latency Analysis:")
    results = analyze_throughput_latency_tradeoff()
    
    sample = results['loss_0%'][2]  # Get one data point
    print(f"   At {sample[0]:.1f}ms latency, 0% loss: {sample[1]:.1f} Mbps")


def main():
    """Main entry point."""
    print("╔" + "═" * 58 + "╗")
    print("║" + "COMPUTER SYSTEMS STACK: FROM LOGIC GATES TO NETWORKS".center(58) + "║")
    print("╚" + "═" * 58 + "╝")
    print()
    print("A complete computing stack built from scratch,")
    print("demonstrating deep systems-level understanding.")
    
    # Run all demos
    demo_hardware()
    demo_software()
    demo_networks()
    
    print("\n" + "=" * 60)
    print("DEMONSTRATION COMPLETE")
    print("=" * 60)
    print()
    print("This project implements:")
    print("• Hardware: NAND gates → ALU → Memory → CPU → Computer")
    print("• Software: Assembler → VM Translator → Compiler → OS")
    print("• Networks: Transport → Congestion Control → Routing")
    print()
    print("Total: ~8000 lines of well-documented Python code")
    print("       ~500 lines of Jack OS libraries")
    print()


if __name__ == "__main__":
    main()
