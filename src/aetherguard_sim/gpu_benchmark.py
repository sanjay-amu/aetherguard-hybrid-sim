from __future__ import annotations

import argparse
import json
import time


def main() -> int:
    parser = argparse.ArgumentParser(description="Optional PyTorch Transformer inference benchmark.")
    parser.add_argument("--tokens", type=int, default=32)
    parser.add_argument("--batch", type=int, default=1)
    parser.add_argument("--runs", type=int, default=1000)
    parser.add_argument("--h100-scale", type=float, default=10.0)
    args = parser.parse_args()

    try:
        import torch
    except ImportError:
        print("PyTorch is not installed. Install torch to run the empirical GPU benchmark.")
        return 2

    device = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
    dtype = torch.float16 if device in {"cuda", "mps"} else torch.float32
    layer = torch.nn.TransformerEncoderLayer(
        d_model=128,
        nhead=4,
        dim_feedforward=256,
        batch_first=True,
        dtype=dtype,
    ).to(device)
    model = torch.nn.TransformerEncoder(layer, num_layers=2).eval().to(device)
    x = torch.randn(args.batch, args.tokens, 128, device=device, dtype=dtype)

    with torch.no_grad():
        for _ in range(20):
            model(x)
        if device == "cuda":
            torch.cuda.synchronize()

        start = time.perf_counter_ns()
        for _ in range(args.runs):
            model(x)
        if device == "cuda":
            torch.cuda.synchronize()
        elapsed_ns = time.perf_counter_ns() - start

    local_us = elapsed_ns / args.runs / 1_000.0
    result = {
        "device": device,
        "dtype": str(dtype),
        "batch": args.batch,
        "tokens": args.tokens,
        "runs": args.runs,
        "local_mean_us": local_us,
        "projected_h100_us": local_us / args.h100_scale,
        "scaling_factor": args.h100_scale,
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

