"""Draw the Math Factory mark: the Sierpiński arrowhead curve of order 4,
which traces the Sierpiński gasket, from a circle (where it starts) to a
square (where it ends). It follows the manner of the MathHarness mark, a
Hilbert curve from a circle to a square.

    python desktop/build/mark.py   # writes icon.svg and prints the header's path
"""

import math
from pathlib import Path


def curve(order: int = 4) -> list[tuple[float, float]]:
    """The points of the arrowhead curve, unit steps, standing on its base."""
    rule = "A"
    for _ in range(order):
        rule = "".join({"A": "B-A-B", "B": "A+B+A"}.get(c, c) for c in rule)
    x = y = angle = 0.0
    points = [(0.0, 0.0)]
    for c in rule:
        if c in "AB":
            x += math.cos(angle)
            y += math.sin(angle)
            points.append((x, y))
        else:
            angle += math.pi / 3 if c == "+" else -math.pi / 3
    return points


def fit(points, size: float, pad: float):
    """Scale into a square of the given size, centred, y pointing down."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    k = (size - 2 * pad) / (max(xs) - min(xs))
    lift = (size - 2 * pad - (max(ys) - min(ys)) * k) / 2
    return [
        (pad + (x - min(xs)) * k, size - pad - lift - (y - min(ys)) * k)
        for x, y in points
    ]


def mark(size, pad, stroke, line, ends, offset=0.0) -> str:
    points = [(x + offset, y + offset) for x, y in fit(curve(), size, pad)]
    path = "M" + " ".join(f"{x:.2f} {y:.2f}" for x, y in points)
    (sx, sy), (ex, ey) = points[0], points[-1]
    r, q = stroke * 1.25, stroke * 2.5
    return (
        f'<path d="{path}" fill="none" stroke="{line}" stroke-width="{stroke:g}" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
        f'<circle cx="{sx:.2f}" cy="{sy:.2f}" r="{r:.2f}" fill="{ends}"/>'
        f'<rect x="{ex - q / 2:.2f}" y="{ey - q / 2:.2f}" width="{q:.2f}" '
        f'height="{q:.2f}" fill="{ends}"/>'
    )


if __name__ == "__main__":
    here = Path(__file__).parent
    (here / "icon.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" '
        'viewBox="0 0 1024 1024">\n'
        "  <!-- The application icon: the mark (mark.py) on a dark tile. -->\n"
        '  <rect x="64" y="64" width="896" height="896" rx="200" fill="#141414"/>\n'
        "  " + mark(736, 40, 30, "#e6eaef", "#93bff7", offset=144) + "\n</svg>\n"
    )
    print(mark(28, 2, 1.3, "currentColor", "currentColor"))
