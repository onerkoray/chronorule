"""Render the timing distribution from the two CSV files, no external assets."""

import csv
from math import ceil, log2
from pathlib import Path
from statistics import median

P = Path(__file__).resolve().parents[1] / "evidence/benchmark"


def read(name):
    with (P / name).open(encoding="ascii") as f:
        return list(csv.DictReader(f))


pairs = read("pairs.csv")
ratios = [int(r["scan_ns"]) / int(r["sweep_ns"]) for r in pairs]
span = max(1, ceil(max(abs(log2(x)) for x in ratios)))


def pos(n):
    return 567 + log2(n) * 300 / span


svg = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="1150" height="810" viewBox="0 0 1150 810" role="img" aria-labelledby="title desc">',
    '<title id="title">Timing 288 paired history evaluations</title>',
    '<desc id="desc">Each row shows 24 scan to sweep time ratios on a log scale. The sweep usually saves time for large histories with many changes. Results vary for smaller ledgers.</desc>',
    '<rect width="1150" height="810" fill="#ffffff"/>',
    '<g font-family="Arial, sans-serif">',
]


def text(x, y, s, size=17, c="#192945", w=400, align="start"):
    svg.append(
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" font-weight="{w}" text-anchor="{align}">{s}</text>'
    )


text(40, 45, "CHRONORULE     /     EXPERIMENT 03", 16, "#244dbc", 700)
text(1110, 45, "Linux x86_64   ·   Rust 1.100.1", 16, "#54627a", 500, "end")
text(40, 96, "When does the event sweep save time?", 34, w=700)
text(
    40,
    134,
    "Each dot is one paired timing. A ratio above 1 means the sweep took less time. Diamonds mark medians.",
    19,
)
for x, s, a in [
    (40, "History", "start"),
    (230, "Rows", "end"),
    (567, "Scan time / sweep time   ·   log scale", "middle"),
    (981, "Median", "end"),
    (1110, "Wins / 24", "end"),
]:
    text(x, 185, s, 16, "#556177", 600, a)
for i in range(12):
    y = 224 + i * 40 + (i // 4) * 12
    if i % 2 == 0:
        svg.append(
            f'<rect x="25" y="{y - 19}" width="1100" height="38" fill="#f4f7fc"/>'
        )
for i in range(-span, span + 1):
    x = pos(2**i)
    ink = "#2c4263" if i == 0 else "#cbd6e5"
    svg.append(
        f'<path d="M{x} 205V709" stroke="{ink}" stroke-width="{2 if i == 0 else 1}"/>'
    )
    text(x, 736, f"{2**i:g}", 15, align="middle")
for i, r in enumerate(read("summary.csv")):
    y = 224 + i * 40 + (i // 4) * 12
    sample = [
        x
        for p, x in zip(pairs, ratios, strict=True)
        if p["shape"] == r["shape"] and p["rows"] == r["rows"]
    ]
    if len(sample) != 24:
        raise ValueError("incomplete timing series")
    val = median(sample)
    ink = "#244dbc" if val >= 1 else "#9a5005"
    if i % 4 == 0:
        text(40, y + 6, r["shape"].title(), 18, w=700)
    text(230, y + 6, f"{int(r['rows']):,}", 17, align="end")
    for j, x in enumerate(sample):
        svg.append(
            f'<circle cx="{pos(x):.2f}" cy="{y + (j % 7 - 3) * 3}" r="3.3" fill="#527397" fill-opacity="0.55"/>'
        )
    svg.append(
        f'<path d="M{pos(val):.2f} {y - 10}l8 10-8 10-8-10z" fill="{ink}" stroke="white" stroke-width="1.4"/>'
    )
    text(981, y + 6, f"{val:.3f}", 18, ink, 700, "end")
    text(1110, y + 6, r["sweep_faster"], 17, align="end")
text(
    40,
    785,
    "Measured in process, including parsing and validation. Timings describe one host and synthetic inputs.",
    16,
    "#556177",
)
svg.append("</g></svg>")
(P / "distribution.svg").write_text("\n".join(svg) + "\n", encoding="utf8")
