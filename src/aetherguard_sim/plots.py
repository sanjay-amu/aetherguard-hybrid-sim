from __future__ import annotations

from pathlib import Path


def _polyline(points: list[tuple[float, float]]) -> str:
    return " ".join(f"{x:.2f},{y:.2f}" for x, y in points)


def render_latency_svg(rows: list[dict[str, float | str]], output_path: Path) -> None:
    width = 900
    height = 520
    margin_left = 72
    margin_bottom = 62
    margin_top = 36
    margin_right = 36
    plot_w = width - margin_left - margin_right
    plot_h = height - margin_top - margin_bottom

    rates = [float(row["rate_gbps"]) for row in rows]
    hybrid = [float(row["hybrid_p99_us"]) for row in rows]
    baseline = [float(row["baseline_p99_us"]) for row in rows]
    max_y = max(max(hybrid), max(baseline)) * 1.12
    min_x = min(rates)
    max_x = max(rates)

    def sx(value: float) -> float:
        return margin_left + ((value - min_x) / (max_x - min_x)) * plot_w

    def sy(value: float) -> float:
        return margin_top + plot_h - (value / max_y) * plot_h

    hybrid_points = [(sx(rate), sy(value)) for rate, value in zip(rates, hybrid)]
    baseline_points = [(sx(rate), sy(value)) for rate, value in zip(rates, baseline)]
    x_ticks = "\n".join(
        f'<text x="{sx(rate):.1f}" y="{height - 24}" text-anchor="middle">{rate:.0f}</text>'
        f'<line x1="{sx(rate):.1f}" y1="{margin_top}" x2="{sx(rate):.1f}" y2="{height - margin_bottom}" class="grid"/>'
        for rate in rates
    )
    y_ticks = []
    for i in range(6):
        value = max_y * i / 5
        y = sy(value)
        y_ticks.append(
            f'<text x="{margin_left - 12}" y="{y + 4:.1f}" text-anchor="end">{value:.1f}</text>'
            f'<line x1="{margin_left}" y1="{y:.1f}" x2="{width - margin_right}" y2="{y:.1f}" class="grid"/>'
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <style>
    text {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #17202a; font-size: 14px; }}
    .title {{ font-size: 22px; font-weight: 700; }}
    .axis {{ stroke: #17202a; stroke-width: 1.5; }}
    .grid {{ stroke: #d9e1e8; stroke-width: 1; }}
    .hybrid {{ fill: none; stroke: #067a6f; stroke-width: 4; }}
    .baseline {{ fill: none; stroke: #9b2c2c; stroke-width: 4; }}
  </style>
  <rect width="100%" height="100%" fill="#ffffff"/>
  <text x="{margin_left}" y="24" class="title">P99 Latency Under 100Gbps-Class Offered Load</text>
  {x_ticks}
  {"".join(y_ticks)}
  <line x1="{margin_left}" y1="{height - margin_bottom}" x2="{width - margin_right}" y2="{height - margin_bottom}" class="axis"/>
  <line x1="{margin_left}" y1="{margin_top}" x2="{margin_left}" y2="{height - margin_bottom}" class="axis"/>
  <polyline points="{_polyline(baseline_points)}" class="baseline"/>
  <polyline points="{_polyline(hybrid_points)}" class="hybrid"/>
  <text x="{width / 2:.1f}" y="{height - 6}" text-anchor="middle">Offered link rate (Gbps)</text>
  <text x="18" y="{height / 2:.1f}" transform="rotate(-90 18 {height / 2:.1f})" text-anchor="middle">P99 latency (us)</text>
  <rect x="620" y="54" width="220" height="74" rx="6" fill="#ffffff" stroke="#c9d3dc"/>
  <line x1="640" y1="78" x2="696" y2="78" class="hybrid"/>
  <text x="708" y="83">FPGA-GPU hybrid</text>
  <line x1="640" y1="106" x2="696" y2="106" class="baseline"/>
  <text x="708" y="111">Software baseline</text>
</svg>
"""
    output_path.write_text(svg, encoding="utf-8")


def render_sensitivity_svg(rows: list[dict[str, float | str]], output_path: Path) -> None:
    width = 1080
    height = 620
    margin_left = 210
    margin_right = 92
    margin_top = 48
    margin_bottom = 44
    bar_h = 18
    gap = 8
    plot_w = width - margin_left - margin_right
    min_value = -100.0
    max_value = 100.0

    def sx(value: float) -> float:
        clipped = max(min_value, min(max_value, value))
        return margin_left + ((clipped - min_value) / (max_value - min_value)) * plot_w

    zero_x = sx(0.0)

    row_parts = []
    for i, row in enumerate(rows):
        y = margin_top + i * (bar_h + gap)
        label = f'{row["variable"]}: {row["value"]}'
        value = float(row["p99_reduction_percent"])
        x = min(zero_x, sx(value))
        bar_w = abs(sx(value) - zero_x)
        color = "#067a6f" if value >= 0 else "#9b2c2c"
        display_value = "&lt; -100%" if value < min_value else f"{value:.1f}%"
        value_x = sx(value) + 6 if value >= 0 else sx(value) - 6
        anchor = "start" if value >= 0 else "end"
        row_parts.append(
            f'<text x="{margin_left - 12}" y="{y + 14}" text-anchor="end">{label}</text>'
            f'<rect x="{x:.1f}" y="{y}" width="{bar_w:.1f}" height="{bar_h}" fill="{color}"/>'
            f'<text x="{value_x:.1f}" y="{y + 14}" text-anchor="{anchor}">{display_value}</text>'
        )

    x_axis_y = height - margin_bottom
    tick_parts = []
    for tick in [-100, -50, 0, 50, 100]:
        x = sx(float(tick))
        tick_parts.append(
            f'<line x1="{x:.1f}" y1="{margin_top - 10}" x2="{x:.1f}" y2="{x_axis_y}" stroke="#d9e1e8"/>'
            f'<text x="{x:.1f}" y="{height - 18}" text-anchor="middle">{tick}%</text>'
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <style>
    text {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #17202a; font-size: 13px; }}
    .title {{ font-size: 22px; font-weight: 700; }}
  </style>
  <rect width="100%" height="100%" fill="#ffffff"/>
  <text x="{margin_left}" y="28" class="title">Sensitivity of P99 Latency Reduction</text>
  {"".join(tick_parts)}
  <line x1="{zero_x:.1f}" y1="{margin_top - 12}" x2="{zero_x:.1f}" y2="{x_axis_y}" stroke="#17202a" stroke-width="1.5"/>
  {"".join(row_parts)}
  <line x1="{margin_left}" y1="{x_axis_y}" x2="{width - margin_right}" y2="{x_axis_y}" stroke="#17202a"/>
</svg>
"""
    output_path.write_text(svg, encoding="utf-8")
