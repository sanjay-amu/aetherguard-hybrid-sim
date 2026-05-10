import unittest

from aetherguard_sim.model import (
    SimulationConfig,
    ablation_study,
    sensitivity_sweep,
    simulate_hybrid,
    simulate_software_baseline,
)


class ModelTest(unittest.TestCase):
    def test_hybrid_reduces_tail_latency(self) -> None:
        config = SimulationConfig(packets=10_000, seed=7)
        hybrid = simulate_hybrid(config).summary
        baseline = simulate_software_baseline(config).summary
        self.assertLess(hybrid.p99_us, baseline.p99_us)
        self.assertEqual(hybrid.throughput_gbps, baseline.throughput_gbps)

    def test_fpga_latency_calculation(self) -> None:
        config = SimulationConfig(fpga_cycles=14, clock_mhz=320.0)
        self.assertEqual(round(config.fpga_ns, 4), 43.75)

    def test_robustness_tables_are_generated(self) -> None:
        config = SimulationConfig(packets=1_000)
        self.assertEqual(len(sensitivity_sweep(config)), 18)
        self.assertEqual(len(ablation_study(config)), 5)


if __name__ == "__main__":
    unittest.main()
