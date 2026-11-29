"""冰裂纹参数化生成 → 切割 SVG + 预览 PNG + 工艺读数。

移植自 出图/ice_crack.py（命令行版），算法不变：一块板反复被直线劈开，每块碎片再劈，
直到碎片小于目标尺寸；上密下疏靠目标尺寸随高度线性变化。碎片之间留连接筋，碎片向内
收缩后就是要切掉的孔；孔内切圆直径小于刀具直径的碎片并为实心不切，内角按刀具半径倒圆。
单位全部为 mm。读数只来自几何计算，不含任何价格。
"""
from __future__ import annotations

import base64
import io
import math
import random
from dataclasses import asdict, dataclass

from PIL import Image, ImageDraw
from shapely.geometry import LineString, box
from shapely.ops import split


@dataclass
class IceCrackParams:
    w: float = 900
    h: float = 1800
    frame: float = 40
    cell_top: float = 110
    cell_bottom: float = 260
    bar: float = 12
    tool: float = 6
    seed: int = 7

    def validate(self) -> None:
        if not (100 <= self.w <= 3000 and 100 <= self.h <= 3000):
            raise ValueError("板宽/板高需在 100–3000 mm 之间")
        if not (0 <= self.frame < min(self.w, self.h) / 3):
            raise ValueError("留边需大于等于 0 且小于板短边的三分之一")
        if not (30 <= self.cell_top <= 1000 and 30 <= self.cell_bottom <= 1000):
            raise ValueError("碎片尺寸需在 30–1000 mm 之间")
        if not (1 <= self.bar <= 100):
            raise ValueError("筋宽需在 1–100 mm 之间")
        if not (0.5 <= self.tool <= 50):
            raise ValueError("刀具直径需在 0.5–50 mm 之间")
        # Bound the recursion cost: estimated cell count from the finest size.
        inner_area = (self.w - 2 * self.frame) * (self.h - 2 * self.frame)
        if inner_area / (min(self.cell_top, self.cell_bottom) ** 2) > 1500:
            raise ValueError("碎片太密（估计超过 1500 片），请增大碎片尺寸或减小板面")


def _crack(poly, target, rng, depth=0):
    minx, miny, maxx, maxy = poly.bounds
    if math.sqrt(poly.area) <= target((miny + maxy) / 2) or depth > 14:
        return [poly]
    rect = poly.minimum_rotated_rectangle.exterior.coords
    e1 = (rect[1][0] - rect[0][0], rect[1][1] - rect[0][1])
    e2 = (rect[2][0] - rect[1][0], rect[2][1] - rect[1][1])
    long_e = e1 if math.hypot(*e1) >= math.hypot(*e2) else e2
    base = math.atan2(long_e[1], long_e[0]) + math.pi / 2
    c = poly.centroid
    length = 4 * max(maxx - minx, maxy - miny)
    cands = []
    for _ in range(8):
        ang = base + rng.uniform(-1.0, 1.0)
        t = rng.uniform(-0.2, 0.2) * math.sqrt(poly.area)
        ox, oy = c.x + t * math.cos(ang - math.pi / 2), c.y + t * math.sin(ang - math.pi / 2)
        line = LineString([(ox - length * math.cos(ang), oy - length * math.sin(ang)),
                           (ox + length * math.cos(ang), oy + length * math.sin(ang))])
        parts = [g for g in split(poly, line).geoms if g.area > 1]
        if len(parts) != 2:
            continue
        cands.append((min(4 * math.pi * p.area / p.length ** 2 for p in parts), parts))
    if not cands:
        return [poly]
    top = max(score for score, _ in cands)
    parts = rng.choice([p for score, p in cands if score >= 0.75 * top])
    out = []
    for p in parts:
        out += _crack(p, target, rng, depth + 1)
    return out


def _inradius(poly):
    lo, hi = 0.0, math.sqrt(poly.area)
    for _ in range(20):
        mid = (lo + hi) / 2
        if poly.buffer(-mid).is_empty:
            hi = mid
        else:
            lo = mid
    return lo


def generate(params: IceCrackParams, preview_height: int = 900) -> dict:
    params.validate()
    a = params
    rng = random.Random(a.seed)
    inner = box(a.frame, a.frame, a.w - a.frame, a.h - a.frame)
    span = max(a.h - 2 * a.frame, 1e-6)
    target = lambda y: a.cell_top + (a.cell_bottom - a.cell_top) * ((y - a.frame) / span)  # noqa: E731
    cells = _crack(inner, target, rng)

    holes, merged = [], 0
    for cell in cells:
        hole = cell.buffer(-a.bar / 2, join_style="mitre")
        if hole.is_empty or hole.geom_type != "Polygon" or _inradius(hole) * 2 < a.tool:
            merged += 1
            continue
        r = a.tool / 2
        rounded = hole.buffer(-r).buffer(r)
        if rounded.is_empty or rounded.geom_type != "Polygon":
            merged += 1
            continue
        holes.append(rounded)

    cut_len = 2 * (a.w + a.h) + sum(h.exterior.length for h in holes)
    open_area = sum(h.area for h in holes)
    stats = {
        "panel_mm": [a.w, a.h], "frame_mm": a.frame, "bar_mm": a.bar, "tool_mm": a.tool, "seed": a.seed,
        "cells": len(cells), "holes": len(holes), "merged_solid": merged,
        "open_ratio": round(open_area / (a.w * a.h), 3),
        "cut_length_m": round(cut_len / 1000, 2),
        "note": "切割总长可乘设备每米切割单价估加工费；镂空率影响板材强度与透光。几何读数，非结构计算。",
    }

    def path(p):
        return "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in p.exterior.coords) + " Z"
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{a.w}mm" height="{a.h}mm" viewBox="0 0 {a.w} {a.h}">',
           f'<rect x="0" y="0" width="{a.w}" height="{a.h}" fill="none" stroke="#000" stroke-width="0.2"/>']
    svg += [f'<path d="{path(h)}" fill="none" stroke="#e00" stroke-width="0.2"/>' for h in holes]
    svg.append("</svg>")

    s = preview_height / a.h
    im = Image.new("RGB", (max(1, int(a.w * s)), max(1, int(a.h * s))), (244, 244, 246))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, a.w * s, a.h * s], fill=(176, 172, 166))
    for h in holes:
        d.polygon([(x * s, y * s) for x, y in h.exterior.coords], fill=(244, 244, 246))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return {
        "params": asdict(a), "stats": stats, "svg": "\n".join(svg),
        "preview_png": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii"),
    }
