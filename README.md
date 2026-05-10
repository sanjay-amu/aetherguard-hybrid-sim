# AetherGuard Hybrid FPGA-GPU Simulation

This repository is a reproducible experiment harness for the paper concept:

**A hybrid FPGA-GPU architecture for sub-millisecond fraud detection in real-time payment networks.**

It generates synthetic but citation-safe experimental data using:

- Vitis-HLS-style cycle estimates for the FPGA HIT tier.
- PyTorch benchmark support for GPU NIT inference calibration.
- A discrete-event queueing simulation for 100Gbps traffic, throughput, and P99 latency.
- An optional `ns3/aetherguard_topology.cc` mapping stub for teams that want to port the same assumptions into ns-3.

## Quick Start

```bash
PYTHONPATH=src python3 -m aetherguard_sim --out results
python3 -m unittest discover -s tests
```

Generated files:

- `results/summary.json`
- `results/RESULTS.md`
- `results/component_estimates.csv`
- `results/latency_samples.csv`
- `results/throughput_sweep.csv`
- `results/sensitivity_matrix.csv`
- `results/ablation_study.csv`
- `results/p99_latency_sweep.svg`
- `results/sensitivity_reduction.svg`

## Optional GPU Benchmark

If PyTorch is installed:

```bash
PYTHONPATH=src python3 -m aetherguard_sim.gpu_benchmark --runs 1000 --h100-scale 10
```

Take the reported `projected_h100_us`, multiply by `1000`, and pass it into the simulator:

```bash
PYTHONPATH=src python3 -m aetherguard_sim --gpu-projected-ns 3500 --out results
```

The default system model escalates 2% of packets to four modeled GPU inference lanes. This keeps the GPU tier stable at 100Gbps while ensuring that P99 latency includes the NIT escalation path.

## Research Boundary

This is a hybrid simulation, not a physical FPGA/NIC benchmark. Use wording such as:

> The proposed architecture was evaluated using cycle-level FPGA estimates, empirical/projected GPU inference timing, and discrete-event simulation under a modeled 100Gbps offered load.

Avoid wording such as:

> A laptop demonstrated physical 100Gbps FPGA-GPU throughput.

`ns-3` was not available in the local workspace when these default results were generated, so `results/` comes from the included Python discrete-event simulator.
