"""Self-contained animated statistics. Outline Geist so SVGs need no external fonts."""

import html
import io
import math
import re
from functools import lru_cache
from math import cos, pi, sin
from pathlib import Path
from xml.etree import ElementTree as ET

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

BG = "#0d1117"
FG = "#f6f7f9"
MID = "#c9cdd5"
SUB = "#aab2be"
RULE = "#343b45"


def f(x):
    return str(round(float(x), 1)).removesuffix(".0")


@lru_cache(None)
def font(mono, w):
    name = "geist-mono" if mono else "geist"
    file = Path(__file__).resolve().parent / "fonts" / (name + ".woff2")
    var = TTFont(file)
    var.flavor = None
    ft = instantiateVariableFont(var, {"wght": w}, inplace=True)
    io1 = io.BytesIO()
    ft.save(io1)
    return (
        hb.Font(hb.Face(io1.getvalue())),
        ft.getGlyphSet(),
        ft.getGlyphOrder(),
        ft["head"].unitsPerEm,
    )


def glyphs(s, size, wei, mono, sp):
    h, g, o, upm = font(mono, wei)
    buf = hb.Buffer()
    buf.add_str(s)
    buf.guess_segment_properties()
    hb.shape(h, buf)
    k = size / upm
    result = []
    x = 0
    for a, b in zip(buf.glyph_infos, buf.glyph_positions):
        if not a.codepoint:
            raise ValueError("No glyph for " + repr(s))
        result.append((g[o[a.codepoint]], x + b.x_offset * k, b.y_offset * k))
        x += b.x_advance * k + sp * size
    return x - sp * size, k, g, result


def typepath(
    s, x, y, size, color=FG, weight=450, mono=False, sp=None, align="start", limit=None
):
    if sp is None:
        sp = 0 if mono else -0.018
    try:
        wide, k, g, pts = glyphs(s, size, weight, mono, sp)
    except ValueError:
        # Use the browser's fallback font for language names outside the Latin subset.
        attrs = f'textLength="{limit}" lengthAdjust="spacingAndGlyphs"' if limit else ""
        return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{align}" font-family="sans-serif" {attrs}>{html.escape(s)}</text>'
    scale = min(1, limit / wide) if limit else 1
    if align == "end":
        x -= wide * scale
    if align == "middle":
        x -= wide * scale / 2
    pen = SVGPathPen(g, ntos=f)
    for gly, dx, dy in pts:
        gly.draw(
            TransformPen(
                pen, (k * scale, 0, 0, -k * scale, x + dx * scale, y - dy * scale)
            )
        )
    return f'<path aria-label="{html.escape(s)}" fill="{color}" d="{pen.getCommands()}"/>\n'


def stroke(d, c=FG, w=2):
    return f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'


def line(w, y=0, x=24):
    return stroke(f"M{x} {y + 0.5}H{w - x}", RULE, 1.2)


def dot(x, y, r, c=FG, opacity=1):
    return f'<circle cx="{f(x)}" cy="{f(y)}" r="{r}" fill="{c}" opacity="{opacity}"/>'


def rect(x, y, w, h, c, rx=0):
    return f'<rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="{f(rx)}" fill="{c}"/>'


def group(x, y, scale, s):
    return f'<g transform="translate({f(x)} {f(y)}) scale({scale})">{s}</g>'


def heading(s, x, y, m=False):
    return typepath(s.upper(), x, y, 20 if m else 17, "#d7dae1", 450, True, 0.145)


glow = '<radialGradient id="glow"><stop stop-color="#ecf7ff"/><stop offset=".12" stop-color="#b1dcff" stop-opacity=".95"/><stop offset=".28" stop-color="#73b9ff" stop-opacity=".46"/><stop offset=".62" stop-color="#4295ff" stop-opacity=".11"/><stop offset="1" stop-color="#2376ff" stop-opacity="0"/></radialGradient>'


def image(W, H, title, body, defs=""):
    s = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(title)}">
<title>{html.escape(title)}</title>
<defs>{defs}</defs>
{rect(0, 0, W, H, BG)}
{"".join(body)}
</svg>'''
    ET.fromstring(s)
    if re.search(
        r'<script|foreignObject|@import|href="(?:http|data|file)', s, re.IGNORECASE
    ):
        raise ValueError("Unexpected active content in chart")
    if 'repeatCount="indefinite"' not in s:
        raise ValueError("Missing chart animation")
    return s


colors = ["#a1cefa", "#c5b6ff", "#80d7d3", "#f5d591", "#efa58e", "#97a5f4", "#ebbdca"]
levels = ["#202631", "#354f69", "#557fa5", "#80baf3", "#c6e4ff"]


def activity(dates, m):
    days = list(dates.items())
    total = sum(v for d, v in days)
    peak = max(v for d, v in days)
    active = sum(v > 0 for d, v in days)
    st = best = 0
    for day, n in days:
        st = st + 1 if n else 0
        best = max(st, best)
    period = days[0][0].strftime("%d %b %Y") + " – " + days[-1][0].strftime("%d %b %Y")
    W = 650 if m else 1080
    H = 559 if m else 452
    a = [line(W), heading("GitHub activity", 24, 53, m)]
    a.append(
        typepath(
            period,
            24 if m else W - 24,
            91 if m else 53,
            21 if m else 16,
            MID,
            410,
            True,
            align="start" if m else "end",
        )
    )
    metrics = [
        (str(total), "Contributions"),
        (str(active), "Active days"),
        (str(best) + "d", "Longest streak"),
        (str(peak), "Best day"),
    ]
    for i, (num, desc) in enumerate(metrics):
        x = [24, 360, 24, 360][i] if m else [24, 310, 570, 834][i]
        y = (167 + i // 2 * 112) if m else 142
        if (m and i % 2 == 1) or (not m and i > 0):
            a.append(stroke(f"M{x - 33} {y - 32}v68", RULE, 1.15))
        a.append(typepath(num, x, y, 48 if m else 44, FG, 500, sp=-0.045))
        a.append(typepath(desc, x, y + 36, 24 if m else 19, MID, 430))
    offset = (days[0][0].weekday() + 1) % 7
    step = (W - 48) / math.ceil((offset + len(days)) / 7)
    above = 387 if m else 252
    rendered = []
    for idx, (day, n) in enumerate(days):
        col, row = divmod(idx + offset, 7)
        x = 24 + col * step
        if day.day == 1 and (not m or day.month % 2 == 1) and x < W - 43:
            a.append(
                typepath(
                    day.strftime("%b"), x, above - 13, 19 if m else 15, SUB, 400, True
                )
            )
        size = step * 0.795
        level = 0 if n == 0 else 1 if n <= 2 else 2 if n <= 4 else 3 if n <= 8 else 4
        y = above + row * step
        item = rect(x, y, size, size, levels[level], f(size * 0.18))
        a.append(item)
        if n > 0:
            rendered.append(rect(x, y, size, size, "#ecf6ff", f(size * 0.18)))
    defs = f'''<linearGradient id="flash"><stop stop-color="white" stop-opacity="0"/><stop offset=".5" stop-color="white" stop-opacity=".50"/><stop offset="1" stop-color="white" stop-opacity="0"/></linearGradient>
    <mask id="sweep" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><rect x="{-W * 0.19}" width="{W * 0.19}" height="{H}" fill="url(#flash)"><animate attributeName="x" values="{-W * 0.19};{W};{W}" dur="7s" keyTimes="0;.82;1" repeatCount="indefinite"/></rect></mask>'''
    a.append('<g mask="url(#sweep)">' + "".join(rendered) + "</g>")
    yy = H - 28
    a.append(
        typepath(
            "Less",
            W - (198 if m else 174),
            yy,
            18 if m else 15,
            SUB,
            400,
            True,
            align="end",
        )
    )
    for j, c in enumerate(levels):
        a.append(
            rect(
                W - (183 if m else 162) + j * (22 if m else 19),
                yy - (15 if m else 13),
                16 if m else 14,
                16 if m else 14,
                c,
                2.5,
            )
        )
    a.append(typepath("More", W - 24, yy, 18 if m else 15, SUB, 400, True, align="end"))
    return image(
        W,
        H,
        f"{period} · {total} contributions, {active} active days, longest streak {best} days, best day {peak} contributions.",
        a,
        defs,
    )


def languages(sizes, counts, repos, m):
    names = sorted(sizes, key=lambda name: (-sizes[name], name))
    byteTotal = sum(sizes.values())
    W = 650 if m else 1080
    tableY = 483 if m else 119
    rowH = 62 if m else 55
    bottom = tableY + rowH * len(names)
    H = bottom + (201 if m else 139)
    a = [line(W), heading("Most used languages", 24, 53, m)]
    a.append(
        typepath(
            f"{repos} public repos with code",
            W - 24,
            53,
            18 if m else 16,
            MID,
            400,
            True,
            align="end",
        )
    )
    ring = []
    for j in range(120):
        r = 137 if not j % 10 else 132
        ang = 2 * pi * j / 120
        ring.append(
            stroke(
                f"M{f(127 * cos(ang))} {f(127 * sin(ang))}L{f(r * cos(ang))} {f(r * sin(ang))}",
                "#8996a7" if not j % 10 else "#46505e",
                1,
            )
        )
    ring.append('<circle r="97" fill="none" stroke="#374350" stroke-width=".95"/>')
    loc = 0
    for i, label in enumerate(names):
        part = 100 * sizes[label] / byteTotal
        ring.append(
            f'<circle transform="rotate(-90)" r="111" fill="none" stroke="{colors[i % len(colors)]}" stroke-width="14" pathLength="100" stroke-dasharray="{part:.8f} 100" stroke-dashoffset="{-loc:.8f}"/>'
        )
        loc += part
    ring.append(
        '<g><animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="10s" repeatCount="indefinite"/>'
    )
    for j in range(26):
        t = -j * 0.022
        ring.append(
            dot(123 * cos(t), 123 * sin(t), 0.94, "#b6d9fe", f(0.96 - j * 0.035))
        )
    ring.append(dot(123, 0, 15, "url(#glow)") + dot(123, 0, 2.1) + "</g>")
    ring += [
        typepath(
            f"{byteTotal / 1e6:.2f}",
            0,
            5,
            38,
            FG,
            510,
            sp=-0.048,
            align="middle",
            limit=172,
        ),
        typepath("MB total", 0, 35, 15, MID, 410, True, align="middle"),
    ]
    a.append(
        group(325 if m else 193, 265 if m else 247, 1.24 if m else 1.10, "".join(ring))
    )
    x = 24 if m else 393
    col2 = 392 if m else 809
    start = 423 if m else 877
    for txt, xp, ali in [
        ("Language", x, "start"),
        ("Byte share", col2, "end"),
        ("Repositories", W - 24, "end"),
    ]:
        a.append(typepath(txt, xp, tableY, 20 if m else 16, SUB, 420, True, align=ali))
    for i, name in enumerate(names):
        y = tableY + rowH * (i + 1)
        num = counts[name]
        a.append(stroke(f"M{x} {y - rowH + 15}H{W - 24}", RULE, 1))
        a.append(dot(x + 7, y - 7, 6.2, colors[i % len(colors)]))
        a.append(
            typepath(
                name, x + 25, y, 23 if m else 19.5, FG, 440, limit=226 if m else 275
            )
        )
        pct = sizes[name] / byteTotal * 100
        a.append(
            typepath(
                f"{pct:.2f}%" if pct >= 0.005 else "<0.01%",
                col2,
                y,
                22 if m else 18,
                FG,
                425,
                True,
                align="end",
            )
        )
        step = (W - start - (72 if m else 66)) / repos
        for j in range(repos):
            a.append(
                rect(
                    start + step * j,
                    y - 15,
                    step * 0.735,
                    16 if m else 14,
                    colors[i % len(colors)] if j < num else "#2c323c",
                    2,
                )
            )
        a.append(
            typepath(str(num), W - 24, y, 22 if m else 18, FG, 425, True, align="end")
        )
    if m:
        for j, txt in enumerate(
            [
                "Notebook sizes include saved outputs. The bars count",
                "public projects using each language. Forks, private",
                "repositories and this profile are excluded.",
            ]
        ):
            a.append(
                typepath(txt, x, bottom + 66 + j * 35, 22.5, SUB, 410, limit=W - 48)
            )
    else:
        for j, txt in enumerate(
            [
                "GitHub counts notebooks separately from Python. Saved outputs add to notebook size. The bars count",
                "projects using each language. Forks, private repositories and this profile are excluded.",
            ]
        ):
            a.append(
                typepath(txt, 24, bottom + 64 + j * 29, 18, SUB, 410, limit=W - 48)
            )
    a.append(line(W, H - 1))
    txt = "Most used languages · " + ", ".join(
        f"{n} {sizes[n] * 100 / byteTotal:.2f}% in {counts[n]} repos" for n in names
    )
    return image(W, H, txt, a, glow)
