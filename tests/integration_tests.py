"""
Integration Tests

Tests that verify the complete pipeline from Jack source code
through compilation to execution.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from typing import List

# Hardware layer
from hardware.alu import ALU, HalfAdder, FullAdder, Add16
from hardware.memory import Register, RAM8, PC
from hardware.cpu import CPU, Computer, encode_a_instruction, encode_c_instruction

# Assembler
from assembler import assemble, assemble_to_int

# VM Translator
from vm_translator import translate as vm_translate

# Compiler
from compiler import compile_jack


class TestHardwareIntegration:
    """Tests for hardware layer."""
    
    def test_alu_full_operation(self):
        """Test ALU with all operations."""
        alu = ALU()
        
        # Test x + y
        result, _, _ = alu.compute(10, 5, "000010")  # x+y
        assert result == 15
        
        # Test x - y
        result, _, _ = alu.compute(10, 5, "010011")  # x-y
        assert result == 5
        
        # Test x & y
        result, _, _ = alu.compute(0b1100, 0b1010, "000000")  # x&y
        assert result == 0b1000
        
        print("✓ ALU integration test passed")
    
    def test_cpu_execution(self):
        """Test CPU executing simple instructions."""
        cpu = CPU()
        
        # @5 (load 5 into A)
        cpu.set_input("instruction", encode_a_instruction(5))
        cpu.set_input("inM", 0)
        cpu.set_input("reset", 0)
        cpu.tick()
        cpu.tock()
        
        assert cpu._a_register == 5
        
        # D=A
        cpu.set_input("instruction", encode_c_instruction("A", "D"))
        cpu.tick()
        cpu.tock()
        
        assert cpu._d_register == 5
        
        print("✓ CPU integration test passed")
    
    def test_computer_full_program(self):
        """Test complete computer with a program."""
        computer = Computer()
        
        # Program: Compute 3 + 5 and store in RAM[0]
        program = [
            encode_a_instruction(3),         # @3
            encode_c_instruction("A", "D"),  # D=A
            encode_a_instruction(5),         # @5
            encode_c_instruction("D+A", "D"), # D=D+A
            encode_a_instruction(0),         # @0
            encode_c_instruction("D", "M"),  # M=D
        ]
        
        computer.load_program(program)
        computer.run(10)
        
        assert computer.memory._ram[0] == 8
        
        print("✓ Computer integration test passed")


class TestSoftwareStack:
    """Tests for software stack (assembler, VM, compiler)."""
    
    def test_assembler(self):
        """Test assembler with a program."""
        asm_code = """
        @10
        D=A
        @20
        D=D+A
        @0
        M=D
        """
        
        binary = assemble_to_int(asm_code)
        
        assert len(binary) == 6
        assert binary[0] == 10  # @10
        
        print("✓ Assembler test passed")
    
    def test_vm_translator(self):
        """Test VM translator."""
        vm_code = """
        push constant 10
        push constant 20
        add
        pop local 0
        """
        
        asm = vm_translate(vm_code)
        
        assert "push constant 10" in asm
        assert "@10" in asm
        
        print("✓ VM translator test passed")
    
    def test_compiler(self):
        """Test Jack compiler."""
        jack_code = """
        class Main {
            function int add(int a, int b) {
                return a + b;
            }
        }
        """
        
        vm_code = compile_jack(jack_code)
        
        assert "function Main.add" in vm_code
        assert "return" in vm_code
        
        print("✓ Compiler test passed")
    
    def test_full_pipeline(self):
        """Test complete compilation pipeline."""
        # Jack source
        jack_code = """
        class Test {
            function int compute() {
                var int x;
                let x = 5;
                return x + 10;
            }
        }
        """
        
        # Compile to VM
        vm_code = compile_jack(jack_code)
        assert "function Test.compute" in vm_code
        
        # Translate to assembly
        asm_code = vm_translate(vm_code)
        assert "(Test.compute)" in asm_code
        
        # Assemble to binary
        binary = assemble(asm_code)
        assert len(binary) > 0
        
        print("✓ Full pipeline test passed")


class TestNetworking:
    """Tests for networking layer."""
    
    def test_transport_protocols(self):
        """Test transport protocols."""
        from networks.transport import StopAndWait, GoBackN, SelectiveRepeat
        
        # Stop-and-Wait
        saw = StopAndWait()
        saw.send([b"test1", b"test2"])
        
        while not saw.is_finished():
            packet = saw.get_next_packet()
            if packet:
                saw.receive_ack(packet[0])
        
        assert saw.stats.packets_sent == 2
        
        print("✓ Transport protocols test passed")
    
    def test_congestion_control(self):
        """Test congestion control algorithms."""
        from networks.congestion import TCPReno
        
        tcp = TCPReno()
        
        # Simulate ACKs
        for _ in range(10):
            tcp.on_ack()
        
        assert tcp.cwnd > 1
        
        # Simulate loss
        old_cwnd = tcp.cwnd
        tcp.on_timeout()
        
        assert tcp.cwnd < old_cwnd
        
        print("✓ Congestion control test passed")
    
    def test_routing_algorithms(self):
        """Test routing algorithms."""
        from networks.routing import Graph, dijkstra, LinkStateRouting
        
        # Create simple graph
        g = Graph()
        g.add_edge("A", "B", 1)
        g.add_edge("B", "C", 1)
        g.add_edge("A", "C", 3)
        
        # Dijkstra
        results = dijkstra(g, "A")
        
        assert results["C"][0] == 2  # Shortest path A->B->C = 2
        
        # Link-State
        ls = LinkStateRouting(g)
        path = ls.get_path("A", "C")
        
        assert path == ["A", "B", "C"]
        
        print("✓ Routing algorithms test passed")


def run_all_tests():
    """Run all integration tests."""
    print("=" * 60)
    print("Running Integration Tests")
    print("=" * 60)
    
    print("\n--- Hardware Tests ---")
    hw = TestHardwareIntegration()
    hw.test_alu_full_operation()
    hw.test_cpu_execution()
    hw.test_computer_full_program()
    
    print("\n--- Software Stack Tests ---")
    sw = TestSoftwareStack()
    sw.test_assembler()
    sw.test_vm_translator()
    sw.test_compiler()
    sw.test_full_pipeline()
    
    print("\n--- Networking Tests ---")
    net = TestNetworking()
    net.test_transport_protocols()
    net.test_congestion_control()
    net.test_routing_algorithms()
    
    print("\n" + "=" * 60)
    print("All tests passed! ✓")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()
