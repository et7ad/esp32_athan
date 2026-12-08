#!/usr/bin/env python3
"""The website's schematic of the board (docs/assets/schematic.svg) from hardware/pcb/esp32_athan.kicad_sch.

kicad-cli exports the sheet as SVG (no frame, no background) from a temporary copy of the project (kicad-cli rewrites
project files next to what it opens). This then makes it the site's own:

- KiCad's colours become CSS variables (--sch-*, docs/assets/site.css), each with the light colour as its fallback,
  so the drawing follows the site's light and dark themes and still shows when the file is opened on its own.
- KiCad draws every letter as strokes and puts an invisible copy of the text on top. The strokes go, and the text is
  shown in the site's font at the strokes' place and KiCad's angle, so it is sharp at any zoom, can be searched, and the file is far smaller. data-w keeps the width KiCad
  gave it: the page narrows a text that comes out wider (build.html).
- The drawing is cropped to what is on the sheet, in the sheet's own millimetres: the page's blocks (build.html,
  SCHEMATIC_BLOCKS) are rectangles in the same units, so they stay valid as long as the parts do not move.

Run it after the schematic changes (KiCad 10's kicad-cli, on the PATH or in /Applications/KiCad):

    python3 scripts/make_site_schematic.py
"""
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, 'hardware', 'pcb')
OUT = os.path.join(ROOT, 'docs', 'assets', 'schematic.svg')
KICAD_CLI = shutil.which('kicad-cli') or '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'

# KiCad's default schematic colours -> the site's variables (with the light theme's colour as the fallback).
COLOURS = {
    '#009600': ('--sch-wire', '#0b7d72'),     # wires, junctions
    '#840000': ('--sch-line', '#2b3a36'),     # symbol outlines, pins, power symbols, global labels
    '#FFFFC2': ('--sch-body', '#e3efe9'),     # symbol bodies
    '#006464': ('--sch-text', '#17201e'),     # references, values, pin names
    '#A90000': ('--sch-pin', '#6b7a75'),      # pin numbers
    '#0F0F0F': ('--sch-label', '#17201e'),    # local labels
    '#000084': ('--sch-nc', '#6b7a75'),       # no-connect crosses
    '#840084': ('--sch-note', '#a96f0c'),     # notes and extra fields
    '#DC090D': ('--sch-dnp', '#d23f31'),      # "not fitted" crosses
    '#9B9B98': ('--sch-dim', '#a9b3ae'),      # parts not fitted
    '#939390': ('--sch-dim', '#a9b3ae'),
    '#000000': ('--sch-line', '#2b3a36'),
}
MARGIN = 3.0  # mm around the drawing


def export(tmp):
    proj = os.path.join(tmp, 'proj')
    os.makedirs(proj)
    for name in ('esp32_athan.kicad_sch', 'esp32_athan.kicad_pro', 'sym-lib-table', 'fp-lib-table'):
        shutil.copy2(os.path.join(PCB, name), proj)
    shutil.copytree(os.path.join(PCB, 'libs'), os.path.join(proj, 'libs'))  # real copies, never a link
    subprocess.run([KICAD_CLI, 'sch', 'export', 'svg', '--exclude-drawing-sheet', '--no-background-color',
                    '-o', os.path.join(tmp, 'out'), 'esp32_athan.kicad_sch'], cwd=proj, check=True,
                   stdout=subprocess.DEVNULL)
    with open(os.path.join(tmp, 'out', 'esp32_athan.svg')) as f:
        return f.read()


def colour(hexcode):
    var, fallback = COLOURS.get(hexcode.upper(), (None, None))
    if var is None:
        sys.exit(f'unknown KiCad colour {hexcode}: add it to COLOURS')
    return f'var({var},{fallback})'


NUM = re.compile(r'-?\d+(?:\.\d+)?(?:[eE]-?\d+)?')
SVG = '{http://www.w3.org/2000/svg}'


def points(d):
    """The coordinates a path passes through (M and L with implicit repeats; for A the end point, enough for a box)."""
    out = []
    for cmd, args in re.findall(r'([MLAZmlaz])([^MLAZmlaz]*)', d):
        n = [float(x) for x in NUM.findall(args)]
        if cmd in 'ML':
            out += list(zip(n[0::2], n[1::2]))
        elif cmd == 'A':
            out += [(n[i + 5], n[i + 6]) for i in range(0, len(n) - 6, 7)]
    return out


def r2(x):
    s = f'{x:.2f}'.rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


def short(d):
    d = NUM.sub(lambda m: r2(float(m.group())), d.replace(',', ' '))
    return re.sub(r'\s+', ' ', re.sub(r'\s*([MLAZ])\s*', r' \1', d)).strip()


def style_of(el, parent):
    st = dict(parent)
    for kv in el.get('style', '').replace('\n', ' ').split(';'):
        if ':' in kv:
            k, v = kv.split(':', 1)
            st[k.strip()] = v.strip()
    return st


def paint(st):
    """(fill, stroke, width, fill-rule) as the output's style string, or None when nothing shows."""
    fill = st.get('fill', 'none')
    if fill != 'none' and float(st.get('fill-opacity', '1')) == 0:
        fill = 'none'
    stroke, width = st.get('stroke', 'none'), float(st.get('stroke-width', '0'))
    if width <= 0.001:
        stroke = 'none'
    parts = [f'fill:{colour(fill)}' if fill != 'none' else 'fill:none']
    if stroke != 'none':
        parts.append(f'stroke:{colour(stroke)};stroke-width:{r2(width)}')
    if st.get('fill-rule') == 'evenodd' and fill != 'none':
        parts.append('fill-rule:evenodd')
    if fill == 'none' and stroke == 'none':
        return None
    return ';'.join(parts)


def convert(svg):
    import xml.etree.ElementTree as ET
    root = ET.fromstring(re.sub(r'<!DOCTYPE[^>]*>', '', svg[svg.index('<svg'):], flags=re.S))
    # KiCad writes each text twice: an invisible <text> (inside a rotate() group when turned) and then its strokes
    # (g.stroked-text). They come in the same order.
    strokes = [g for g in root.iter(SVG + 'g') if g.get('class') == 'stroked-text']
    n_text = sum(1 for _ in root.iter(SVG + 'text'))
    if len(strokes) != n_text:
        sys.exit(f'{n_text} texts but {len(strokes)} stroked texts: the export format changed')
    items, box, texts = [], [], iter(strokes)

    def add(style, el):
        if items and items[-1][0] == style and el.startswith('<path') and items[-1][1][-1].startswith('<path') \
                and 'fill:none' in style:
            items[-1][1][-1] = items[-1][1][-1][:-3] + ' ' + el[9:-3] + '"/>'  # strokes only: one path
        elif items and items[-1][0] == style:
            items[-1][1].append(el)
        else:
            items.append((style, [el]))

    def walk(el, st, angle):
        for c in el:
            tag = c.tag.replace(SVG, '')
            cst = style_of(c, st)
            if tag == 'g':
                if c.get('class') == 'stroked-text':
                    continue
                m = re.match(r'rotate\(\s*([-\d.]+)', c.get('transform', ''))
                walk(c, cst, float(m.group(1)) if m else angle)
            elif tag == 'text':
                g = next(texts)
                pts = [p for path in g.iter(SVG + 'path') for p in points(path.get('d', ''))]
                if not pts:
                    continue
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
                # The site's font runs about a fifth narrower than KiCad's: crop to what it draws, not KiCad's strokes.
                hw, hh = (max(xs) - min(xs)) * 0.42, (max(ys) - min(ys)) / 2
                if abs(angle) % 180 == 90:
                    hw, hh = (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) * 0.42
                box.extend([(cx - hw, cy - hh), (cx + hw, cy + hh)])
                label = c.text or ''
                over = label.startswith('~{') and label.endswith('}')
                shown = html.escape(label[2:-1] if over else label, quote=False)
                col = cst.get('stroke', 'none')
                col = col if col != 'none' else cst.get('fill', '#000000')
                rot = f' transform="rotate({r2(angle)} {r2(cx)} {r2(cy)})"' if angle else ''
                deco = ' text-decoration="overline"' if over else ''
                size = float(c.get('font-size')) * 0.82
                add(f'class:t;fill:{colour(col)}',
                    f'<text x="{r2(cx)}" y="{r2(cy)}" font-size="{r2(size)}" data-w="{r2(float(c.get("textLength")))}"'
                    f'{rot}{deco}>{shown}</text>')
            elif tag in ('path', 'circle', 'rect'):
                style = paint(cst)
                if style is None:
                    continue
                if tag == 'path':
                    d = c.get('d', '')
                    box.extend(points(d))
                    add(style, f'<path d="{short(d)}"/>')
                elif tag == 'circle':
                    x, y, r = (float(c.get(k)) for k in ('cx', 'cy', 'r'))
                    box.extend([(x - r, y - r), (x + r, y + r)])
                    add(style, f'<circle cx="{r2(x)}" cy="{r2(y)}" r="{r2(r)}"/>')
                else:
                    x, y, w, h = (float(c.get(k)) for k in ('x', 'y', 'width', 'height'))
                    box.extend([(x, y), (x + w, y + h)])
                    add(style, f'<rect x="{r2(x)}" y="{r2(y)}" width="{r2(w)}" height="{r2(h)}"/>')

    walk(root, {}, 0)
    body = ''.join(
        f'<g class="t" style="{style[8:]}">{"".join(els)}</g>' if style.startswith('class:t;')
        else f'<g style="{style}">{"".join(els)}</g>' for style, els in items)
    xs, ys = [p[0] for p in box], [p[1] for p in box]
    x0, y0 = min(xs) - MARGIN, min(ys) - MARGIN
    w, h = max(xs) + MARGIN - x0, max(ys) + MARGIN - y0
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{r2(x0)} {r2(y0)} {r2(w)} {r2(h)}" '
            f'class="schematic" font-family="Roboto, Atkinson Hyperlegible, system-ui, sans-serif" '
            f'text-anchor="middle" dominant-baseline="central" stroke-linecap="round" stroke-linejoin="round">'
            f'<title>The athan clock board: schematic</title>{body}</svg>\n'), n_text


def main():
    with tempfile.TemporaryDirectory() as tmp:
        svg = export(tmp)
    out, n = convert(svg)
    with open(OUT, 'w') as f:
        f.write(out)
    print(f'{os.path.relpath(OUT, ROOT)}: {len(out) / 1024:.0f} KB, {n} texts')


if __name__ == '__main__':
    main()
