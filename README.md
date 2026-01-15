# Computer Systems Stack: From Logic Gates to Networks

> *"The best way to understand something is to build it from scratch."*

## 👋 About This Project

I genuinely love building things from the ground up. There's something incredibly satisfying about understanding how everything works at the most fundamental level, not just using abstractions, but actually constructing them yourself. 

This project is a reflection of that philosophy. Instead of treating computers and networks as black boxes, I wanted to build the entire stack from scratch: starting with a simple NAND gate and ending with networking protocols. Every layer you see here was implemented by hand, with the goal of truly understanding how modern computing systems work under the hood.

If you're someone who enjoys going deep, questioning how things actually work, and getting your hands dirty with low-level implementation — I hope this project resonates with you. 🚀

---

## 🎯 Project Overview

This project implements the complete Nand2Tetris curriculum plus computer networking fundamentals,
creating a working computer and software stack from first principles.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        COMPLETE COMPUTING STACK                          │
├─────────────────────────────────────────────────────────────────────────┤
│  Layer 7: Demo Applications    │ Pong, Snake, Calculator               │
├────────────────────────────────┼────────────────────────────────────────┤
│  Layer 6: Operating System     │ Math, Memory, Screen, Keyboard, I/O   │
├────────────────────────────────┼────────────────────────────────────────┤
│  Layer 5: Compiler             │ Jack Language → VM Code               │
├────────────────────────────────┼────────────────────────────────────────┤
│  Layer 4: Virtual Machine      │ Stack-based VM → Assembly             │
├────────────────────────────────┼────────────────────────────────────────┤
│  Layer 3: Assembler            │ Assembly → Machine Code               │
├────────────────────────────────┼────────────────────────────────────────┤
│  Layer 2: Computer/CPU         │ Instruction Execution, Control Unit   │
├────────────────────────────────┼────────────────────────────────────────┤
│  Layer 1: ALU & Memory         │ Arithmetic, Registers, RAM            │
├────────────────────────────────┼────────────────────────────────────────┤
│  Layer 0: Logic Gates          │ NAND → AND, OR, NOT, XOR, MUX, DMUX   │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                       NETWORKING PROTOCOLS                               │
├─────────────────────────────────────────────────────────────────────────┤
│  Routing         │ Dijkstra, Bellman-Ford, Link-State, BGP             │
├──────────────────┼──────────────────────────────────────────────────────┤
│  Congestion      │ AIMD, TCP Tahoe, TCP Reno, TCP CUBIC                │
├──────────────────┼──────────────────────────────────────────────────────┤
│  Transport       │ Stop-and-Wait, Go-Back-N, Selective Repeat          │
├──────────────────┼──────────────────────────────────────────────────────┤
│  Network Sim     │ Packet Structure, Link Simulation, Topology         │
└─────────────────────────────────────────────────────────────────────────┘
```

## 🏗️ Project Structure

```
computer-from-scratch/
├── 01_hardware/          # HDL simulator & hardware components
│   ├── hdl_simulator/    # Custom HDL parser & simulation engine
│   ├── gates/            # Logic gate implementations
│   ├── alu/              # Arithmetic Logic Unit
│   ├── memory/           # Sequential logic & RAM
│   └── cpu/              # CPU & computer architecture
├── 02_assembler/         # Hack assembly → machine code
├── 03_vm_translator/     # VM code → assembly
├── 04_compiler/          # Jack → VM code
├── 05_os/                # Operating system libraries
├── 06_networks/          # Network protocol simulations
│   ├── simulator/        # Network simulation engine
│   ├── transport/        # Reliable transport protocols
│   ├── congestion/       # Congestion control algorithms
│   ├── routing/          # Routing algorithms
│   └── analysis/         # Performance analysis
├── 07_demos/             # Demo programs
└── docs/                 # Documentation
```

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- matplotlib (for network analysis visualization)
- pytest (for running tests)

### Installation
```bash
git clone https://github.com/AkshitEP/computer-from-scratch.git
cd computer-from-scratch
pip install -r requirements.txt
```

### Running the Hardware Simulator
```bash
# Simulate a gate
python -m 01_hardware.hdl_simulator.simulator 01_hardware/gates/basic/And.hdl

# Run all hardware tests
pytest 01_hardware/tests/ -v
```

### Compiling and Running a Program
```bash
# Full pipeline: Jack → VM → Assembly → Binary
python compile.py 07_demos/programs/hello_world/

# Assemble a .asm file
python -m 02_assembler.assembler program.asm

# Translate VM code
python -m 03_vm_translator.vm_translator program.vm
```

### Network Simulations
```bash
# Run TCP congestion control simulation
python -m 06_networks.congestion.tcp_reno

# Analyze routing algorithms
python -m 06_networks.routing.dijkstra

# Generate throughput-latency analysis
python -m 06_networks.analysis.throughput
```

## 📚 Documentation

| Document | Description |
|----------|-------------|
| [Architecture Overview](docs/architecture.md) | System design and component interactions |
| [HDL Specification](docs/hdl_spec.md) | Hardware Description Language syntax |
| [Assembly Specification](docs/assembly_spec.md) | Hack assembly language reference |
| [VM Specification](docs/vm_spec.md) | Virtual machine instruction set |
| [Jack Language](docs/jack_spec.md) | High-level language specification |
| [Network Protocols](docs/network_protocols.md) | Transport, congestion, routing details |

## 🧪 Testing

```bash
# Run all tests
pytest

# Run specific layer tests
pytest 01_hardware/tests/ -v  # Hardware tests
pytest 02_assembler/tests/ -v # Assembler tests
pytest 03_vm_translator/tests/ -v # VM tests
pytest 04_compiler/tests/ -v  # Compiler tests
pytest 06_networks/tests/ -v  # Network tests

# Integration tests
pytest tests/integration/ -v
```

## 🎮 Demo Programs

| Program | Description | Demonstrates |
|---------|-------------|--------------|
| Hello World | Basic text output | Full compilation pipeline |
| Calculator | Expression evaluation | Compiler & VM |
| Pong | Classic Pong game | OS graphics, keyboard input |
| Snake | Snake game | Game logic, collision detection |

## 📊 Network Analysis

The networking module includes comprehensive analysis tools:

- **Throughput vs Latency** tradeoff graphs
- **Congestion window** evolution over time
- **Fairness metrics** (Jain's fairness index)
- **Routing convergence** analysis

## 🏛️ Architecture Decisions

1. **Python Implementation**: Chosen for clarity and educational value
2. **Custom HDL Simulator**: Demonstrates deep understanding of hardware simulation
3. **Modular Design**: Each layer is self-contained with clear interfaces
4. **Test-Driven**: Comprehensive tests at every layer
5. **Rich Documentation**: Every design decision is documented

## 🎓 Learning Outcomes

Building this project demonstrates understanding of:

- **Digital Logic**: Gate-level circuit design
- **Computer Architecture**: CPU design, instruction encoding, control flow
- **Language Implementation**: Lexing, parsing, code generation
- **Operating Systems**: Memory management, I/O, system calls
- **Networking**: Protocols, congestion control, routing algorithms
- **Systems Thinking**: How all layers interact and depend on each other

## 📈 Performance Benchmarks

| Component | Metric | Value |
|-----------|--------|-------|
| HDL Simulator | Gates/second | 1M+ |
| Assembler | Lines/second | 50K+ |
| VM Translator | Commands/second | 30K+ |
| Compiler | Lines/second | 10K+ |
| Network Sim | Packets/second | 100K+ |

## 🤝 Contributing

Contributions are welcome! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

## 🙏 Acknowledgments

- [Nand2Tetris](https://www.nand2tetris.org/) - The foundational course that inspired this project
- [Computer Networks: A Systems Approach](https://book.systemsapproach.org/) - Networking concepts

---

*Built with ❤️ to demonstrate deep systems-level thinking*
