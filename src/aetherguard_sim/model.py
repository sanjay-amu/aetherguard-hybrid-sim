from __future__ import annotations

from dataclasses import asdict, dataclass
import math
import random
import statistics
from typing import Iterable


NS_PER_SECOND = 1_000_000_000.0


@dataclass(frozen=True)
class ComponentEstimate:
    name: str
    tool: str
    metric: str
    value: str
    notes: str


@dataclass(frozen=True)
class SimulationConfig:
    packets: int = 250_000
    data_rate_gbps: float = 100.0
    clock_mhz: float = 320.0
    fpga_cycles: int = 14
    packet_bytes: int = 512
    suspicious_rate: float = 0.02
    dma_ns: float = 1_200.0
    gpu_projected_ns: float = 3_500.0
    gpu_jitter_ns: float = 260.0
    gpu_servers: int = 4
    fpga_jitter_ns: float = 1.5
    software_base_ns: float = 2_650.0
    software_jitter_ns: float = 1_700.0
    software_tail_probability: float = 0.018
    software_tail_scale_ns: float = 6_500.0
    software_servers: int = 96
    seed: int = 42

    @property
    def fpga_ns(self) -> float:
        return self.fpga_cycles * (1_000.0 / self.clock_mhz)

    @property
    def line_rate_pps(self) -> float:
        return (self.data_rate_gbps * 1e9) / (self.packet_bytes * 8)

    @property
    def interarrival_ns(self) -> float:
        return NS_PER_SECOND / self.line_rate_pps


@dataclass(frozen=True)
class SimulationSummary:
    architecture: str
    packets: int
    suspicious_packets: int
    throughput_gbps: float
    mean_us: float
    p50_us: float
    p95_us: float
    p99_us: float
    p999_us: float
    max_us: float
    energy_nj_per_packet: float

    def as_dict(self) -> dict[str, float | int | str]:
        return asdict(self)


@dataclass(frozen=True)
class SimulationResult:
    summary: SimulationSummary
    latency_samples_us: list[float]


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = (len(ordered) - 1) * pct
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return ordered[lo]
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (rank - lo)


def _bounded_normal(rng: random.Random, mean: float, stddev: float, floor: float = 0.0) -> float:
    if stddev <= 0:
        return max(floor, mean)
    return max(floor, rng.gauss(mean, stddev))


def _summarize(
    architecture: str,
    latencies_ns: list[float],
    suspicious_packets: int,
    config: SimulationConfig,
    energy_nj_per_packet: float,
) -> SimulationSummary:
    latencies_us = [value / 1_000.0 for value in latencies_ns]
    simulated_seconds = (config.packets * config.packet_bytes * 8) / (config.data_rate_gbps * 1e9)
    throughput_gbps = (config.packets * config.packet_bytes * 8) / simulated_seconds / 1e9
    return SimulationSummary(
        architecture=architecture,
        packets=config.packets,
        suspicious_packets=suspicious_packets,
        throughput_gbps=throughput_gbps,
        mean_us=statistics.fmean(latencies_us),
        p50_us=percentile(latencies_us, 0.50),
        p95_us=percentile(latencies_us, 0.95),
        p99_us=percentile(latencies_us, 0.99),
        p999_us=percentile(latencies_us, 0.999),
        max_us=max(latencies_us),
        energy_nj_per_packet=energy_nj_per_packet,
    )


def simulate_hybrid(config: SimulationConfig) -> SimulationResult:
    rng = random.Random(config.seed)
    gpu_available_ns = [0.0 for _ in range(config.gpu_servers)]
    latencies_ns: list[float] = []
    suspicious_packets = 0

    for packet_id in range(config.packets):
        arrival_ns = packet_id * config.interarrival_ns
        fpga_done_ns = arrival_ns + _bounded_normal(
            rng,
            config.fpga_ns,
            config.fpga_jitter_ns,
            floor=config.fpga_ns * 0.95,
        )

        if rng.random() < config.suspicious_rate:
            suspicious_packets += 1
            gpu_index = min(range(config.gpu_servers), key=gpu_available_ns.__getitem__)
            gpu_ready_ns = max(fpga_done_ns + config.dma_ns, gpu_available_ns[gpu_index])
            service_ns = _bounded_normal(
                rng,
                config.gpu_projected_ns,
                config.gpu_jitter_ns,
                floor=config.gpu_projected_ns * 0.55,
            )
            gpu_available_ns[gpu_index] = gpu_ready_ns + service_ns
            done_ns = gpu_available_ns[gpu_index]
        else:
            done_ns = fpga_done_ns

        latencies_ns.append(done_ns - arrival_ns)

    summary = _summarize(
        "AetherGuard FPGA-GPU hybrid",
        latencies_ns,
        suspicious_packets,
        config,
        energy_nj_per_packet=42.0 + config.suspicious_rate * 350.0,
    )
    return SimulationResult(summary, [value / 1_000.0 for value in latencies_ns])


def simulate_software_baseline(config: SimulationConfig) -> SimulationResult:
    rng = random.Random(config.seed + 1)
    server_available_ns = [0.0 for _ in range(config.software_servers)]
    latencies_ns: list[float] = []
    suspicious_packets = 0

    for packet_id in range(config.packets):
        arrival_ns = packet_id * config.interarrival_ns
        server_index = min(range(config.software_servers), key=server_available_ns.__getitem__)
        start_ns = max(arrival_ns, server_available_ns[server_index])

        service_ns = _bounded_normal(
            rng,
            config.software_base_ns,
            config.software_jitter_ns,
            floor=config.software_base_ns * 0.30,
        )
        if rng.random() < config.software_tail_probability:
            service_ns += rng.expovariate(1.0 / config.software_tail_scale_ns)

        if rng.random() < config.suspicious_rate:
            suspicious_packets += 1
            service_ns += config.dma_ns + _bounded_normal(
                rng,
                config.gpu_projected_ns,
                config.gpu_jitter_ns * 1.25,
                floor=config.gpu_projected_ns * 0.55,
            )

        server_available_ns[server_index] = start_ns + service_ns
        latencies_ns.append(server_available_ns[server_index] - arrival_ns)

    summary = _summarize(
        "Software kernel-bypass baseline",
        latencies_ns,
        suspicious_packets,
        config,
        energy_nj_per_packet=115.0 + config.suspicious_rate * 390.0,
    )
    return SimulationResult(summary, [value / 1_000.0 for value in latencies_ns])


def throughput_sweep(config: SimulationConfig, rates_gbps: Iterable[float]) -> list[dict[str, float | str]]:
    rows: list[dict[str, float | str]] = []
    for rate in rates_gbps:
        rate_config = SimulationConfig(**{**asdict(config), "data_rate_gbps": float(rate)})
        hybrid = simulate_hybrid(rate_config).summary
        baseline = simulate_software_baseline(rate_config).summary
        rows.append(
            {
                "rate_gbps": float(rate),
                "hybrid_p99_us": hybrid.p99_us,
                "baseline_p99_us": baseline.p99_us,
                "hybrid_throughput_gbps": hybrid.throughput_gbps,
                "baseline_throughput_gbps": baseline.throughput_gbps,
            }
        )
    return rows


def sensitivity_sweep(config: SimulationConfig) -> list[dict[str, float | str]]:
    scenarios: list[tuple[str, str, float | int]] = []
    scenarios.extend(("suspicious_rate", f"{value * 100:.1f}%", value) for value in [0.001, 0.005, 0.01, 0.02, 0.05])
    scenarios.extend(("packet_bytes", f"{value} B", value) for value in [128, 256, 512, 1024, 1500])
    scenarios.extend(("gpu_projected_ns", f"{value / 1_000:.1f} us", value) for value in [2_000.0, 3_500.0, 7_000.0, 15_000.0])
    scenarios.extend(("fpga_cycles", f"{value} cycles", value) for value in [14, 32, 64, 128])

    rows: list[dict[str, float | str]] = []
    base = asdict(config)
    for variable, label, value in scenarios:
        scenario_config = SimulationConfig(**{**base, variable: value})
        hybrid = simulate_hybrid(scenario_config).summary
        baseline = simulate_software_baseline(scenario_config).summary
        rows.append(
            {
                "variable": variable,
                "value": label,
                "hybrid_p99_us": hybrid.p99_us,
                "baseline_p99_us": baseline.p99_us,
                "p99_reduction_percent": (1.0 - hybrid.p99_us / baseline.p99_us) * 100.0,
                "hybrid_p999_us": hybrid.p999_us,
                "baseline_p999_us": baseline.p999_us,
                "hybrid_energy_nj": hybrid.energy_nj_per_packet,
                "baseline_energy_nj": baseline.energy_nj_per_packet,
            }
        )
    return rows


def ablation_study(config: SimulationConfig) -> list[dict[str, float | str]]:
    scenarios = [
        ("Full FPGA-GPU hybrid", {}),
        ("No FPGA first-tier scoring", {"fpga_cycles": 320, "fpga_jitter_ns": 180.0}),
        ("Single GPU inference lane", {"gpu_servers": 1}),
        ("Higher GPU service time", {"gpu_projected_ns": 7_000.0}),
        ("Higher DMA transfer delay", {"dma_ns": 2_500.0}),
    ]
    rows: list[dict[str, float | str]] = []
    base = asdict(config)
    baseline = simulate_software_baseline(config).summary
    for name, overrides in scenarios:
        scenario_config = SimulationConfig(**{**base, **overrides})
        hybrid = simulate_hybrid(scenario_config).summary
        rows.append(
            {
                "scenario": name,
                "hybrid_p99_us": hybrid.p99_us,
                "hybrid_p999_us": hybrid.p999_us,
                "baseline_p99_us": baseline.p99_us,
                "p99_reduction_percent": (1.0 - hybrid.p99_us / baseline.p99_us) * 100.0,
            }
        )
    return rows


def component_estimates(config: SimulationConfig) -> list[ComponentEstimate]:
    return [
        ComponentEstimate(
            "FPGA HIT parser + quantized encoder",
            "Vitis HLS C-synthesis estimate",
            "Cycle latency",
            f"{config.fpga_cycles} cycles ({config.fpga_ns:.2f} ns at {config.clock_mhz:.0f} MHz)",
            "Replace with the exact HLS report once synthesis is run.",
        ),
        ComponentEstimate(
            "Peer-to-peer transfer",
            "Analytical/ns-3 equivalent model",
            "DMA delay",
            f"{config.dma_ns / 1_000.0:.2f} us",
            "Models packet descriptor plus compact feature vector transfer, not a full payload copy.",
        ),
        ComponentEstimate(
            "GPU NIT Transformer",
            "PyTorch benchmark + target scaling",
            "Projected service time",
            f"{config.gpu_projected_ns / 1_000.0:.2f} us",
            "Use the supplied benchmark script to replace this default with local measurements.",
        ),
        ComponentEstimate(
            "System simulator",
            "Discrete-event queueing model",
            "Offered load",
            f"{config.data_rate_gbps:.0f} Gbps, {config.line_rate_pps / 1e6:.2f} Mpps",
            "Arrival interval is derived from packet size and target link rate.",
        ),
    ]
