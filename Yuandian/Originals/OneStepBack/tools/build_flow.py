#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OneStepBack / TimeBender2 地图逆向产物生成器。

输入：data/maps.json（从 Main.as 的 levels 数组提取并规范化）、data/tiles.json（Tile sprite 帧）
输出：
  flow.html / FLOW.md / flow.json
  rooms.csv / rooms_summary.csv
  rooms/room-XX.svg        精确矢量地图（不含网格）
  rooms/room-XX.grid.svg   精确矢量地图 + 33×33 格子分割
  rooms/room-XX.full.svg   精确矢量地图 + 格子分割 + 彩色始末/标记方块
  rooms/room-XX.txt        33×33 ASCII 点阵（一格一个图块字符）
  rooms-extra/room-XX.*    未使用关卡（同样含 .svg / .grid.svg / .full.svg / .txt）
"""
from __future__ import annotations

import csv
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT
ROOM_DIR = OUT / "rooms"

GRID_ROWS = 33
GRID_COLS = 33
TILE_W = 18
TILE_H = 18
STAGE_W = GRID_COLS * TILE_W
STAGE_H = GRID_ROWS * TILE_H
VIEW_W = 18.4
VIEW_H = 18.4
FONT = '"Maple Mono Normal NF CN", "Maple Mono NF CN", "Maple Mono", "Sarasa Term SC Nerd", ui-monospace, monospace'

MARKER_CHARS = {"s": "s", "f": "f", "r": "r", "ff": "x"}
MARKER_COLORS = {
    "s": "#FF8C00",  # 橘色
    "f": "#1E88E5",  # 蓝色
    "r": "#8E44AD",  # 紫色
    "ff": "#E53935",  # 默认红色（与 f/s 共用门精灵，无独立颜色）
}


def code_char(code: int) -> str:
    if code == 1:
        return "#"
    if code == 2:
        return "."
    return chr(ord("A") + code - 3)  # 3 -> A ... 23 -> U


def cell_char(value) -> str:
    if isinstance(value, str):
        return MARKER_CHARS.get(value, "?")
    return code_char(int(value))


def cell_code(value) -> int:
    """TileGrid 把 s/f/ff/r 都按图块 2 处理。"""
    if isinstance(value, str):
        return 2
    return int(value)


def load():
    maps = json.loads((DATA / "maps.json").read_text(encoding="utf-8"))
    tiles = json.loads((DATA / "tiles.json").read_text(encoding="utf-8"))["frames"]
    timing = json.loads((DATA / "timing.json").read_text(encoding="utf-8"))
    colors = json.loads((DATA / "colors.json").read_text(encoding="utf-8"))
    return maps, tiles, timing, colors


def door_time(timing, n):
    frames = timing["levelTimes"][n]
    return frames, frames / timing["framerate"]


def door_special_note(timing, n):
    return timing.get("notes", {}).get("special_rooms", {}).get(str(n))


def ascii_grid(grid):
    return ["".join(cell_char(v) for v in row) for row in grid]


def count_values(grid):
    from collections import Counter

    return Counter(str(v) for row in grid for v in row)


def markers_of(grid):
    out = {}
    for y, row in enumerate(grid):
        for x, v in enumerate(row):
            if isinstance(v, str):
                out.setdefault(v, []).append({"x": x, "y": y})
    return out


def tile_path_element(tile, extra_attrs=""):
    if not tile.get("path"):
        return ""
    a, b, c, d, e, f = tile["transform"]
    return (
        f'<path d="{html.escape(tile["path"], quote=True)}" fill="{tile.get("fill") or "#ffffff"}" '
        f'fill-rule="evenodd" stroke="none" '
        f'transform="matrix({a},{b},{c},{d},{e},{f})"{extra_attrs}/>'
    )


def make_map_svg(level, tiles, with_grid: bool, with_markers: bool = False) -> str:
    grid = level["grid"]
    used_codes = sorted(
        {
            int(v)
            for row in grid
            for v in row
            if not isinstance(v, str) and int(v) not in (2,)
            and tiles[str(int(v))].get("path")
        }
    )
    defs = "".join(
        f'<g id="tile-{code}">{tile_path_element(tiles[str(code)])}</g>'
        for code in used_codes
    )
    uses = []
    for y, row in enumerate(grid):
        for x, v in enumerate(row):
            code = cell_code(v)
            if code == 2 or not tiles[str(code)].get("path"):
                continue
            uses.append(
                f'<use href="#tile-{code}" xlink:href="#tile-{code}" x="{x * TILE_W}" y="{y * TILE_H}"/>'
            )
    grid_part = ""
    if with_grid:
        lines = []
        for i in range(GRID_COLS + 1):
            x = i * TILE_W
            lines.append(
                f'<line x1="{x}" y1="0" x2="{x}" y2="{STAGE_H}" stroke="#000" stroke-opacity="0.28" stroke-width="0.55"/>'
            )
        for i in range(GRID_ROWS + 1):
            y = i * TILE_H
            lines.append(
                f'<line x1="0" y1="{y}" x2="{STAGE_W}" y2="{y}" stroke="#000" stroke-opacity="0.28" stroke-width="0.55"/>'
            )
        grid_part = '<g id="grid" fill="none">' + "".join(lines) + "</g>"
    marker_part = ""
    if with_markers:
        parts = ['<g id="markers" font-family="Maple Mono Normal NF CN, monospace" font-weight="700" font-size="11" text-anchor="middle">']
        for y, row in enumerate(grid):
            for x, v in enumerate(row):
                if not isinstance(v, str):
                    continue
                color = MARKER_COLORS.get(v, "#E53935")
                label = MARKER_CHARS.get(v, "x")
                px, py = x * TILE_W, y * TILE_H
                text_fill = "#111111" if v == "s" else "#FFFFFF"
                parts.append(
                    f'<rect x="{px}" y="{py}" width="{TILE_W}" height="{TILE_H}" '
                    f'fill="{color}" stroke="#111111" stroke-opacity="0.55" stroke-width="0.6"/>'
                    f'<text x="{px + TILE_W / 2:g}" y="{py + TILE_H / 2 + 0.4:g}" '
                    f'fill="{text_fill}" dominant-baseline="central">{label}</text>'
                )
        parts.append("</g>")
        marker_part = "".join(parts)
    marker_line = f"  {marker_part}\n" if marker_part else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {STAGE_W} {STAGE_H}" '
        f'width="{STAGE_W}" height="{STAGE_H}">\n'
        f'  <rect width="{STAGE_W}" height="{STAGE_H}" fill="#9d9d9d"/>\n'
        f"  <defs>{defs}</defs>\n"
        f'  <g id="terrain">{"".join(uses)}</g>\n'
        f"  {grid_part}\n"
        f"{marker_line}"
        f"</svg>\n"
    )


def tile_preview_svg(tile) -> str:
    if not tile.get("path"):
        return (
            f'<svg viewBox="0 0 {VIEW_W} {VIEW_H}" width="46" height="46" aria-hidden="true">'
            f'<rect width="{VIEW_W}" height="{VIEW_H}" fill="#9d9d9d"/></svg>'
        )
    return (
        f'<svg viewBox="0 0 {VIEW_W} {VIEW_H}" width="46" height="46" aria-hidden="true">'
        f'<rect width="{VIEW_W}" height="{VIEW_H}" fill="#9d9d9d"/>'
        f'{tile_path_element(tile)}</svg>'
    )


def esc(s):
    return html.escape(str(s), quote=True)


def build_html(maps, tiles, timing, colors):
    levels = [lv for lv in maps["levels"] if lv["used"]]
    # tile legend
    tile_cards = []
    for code in range(1, 24):
        t = tiles[str(code)]
        ch = code_char(code)
        shape = t.get("shape_id")
        tile_cards.append(
            f'<div class="tile-card" id="tile-{code}">'
            f'<div class="tile-preview">{tile_preview_svg(t)}</div>'
            f'<div class="tile-meta"><b>代码 {code}</b> · ASCII <code>{esc(ch)}</code><br>'
            f'<span class="muted">shape {shape if shape else "—"}</span></div></div>'
        )
    # level table
    level_rows = []
    for lv in levels:
        n = lv["level"]
        markers = []
        for k, arr in sorted(lv["markers"].items()):
            markers.append(f"{k}: " + ", ".join(f"({p['x']},{p['y']})" for p in arr))
        counts = count_values(lv["grid"])
        terrain = sum(1 for row in lv["grid"] for v in row if not isinstance(v, str) and int(v) != 2)
        level_rows.append(
            f'<tr><td class="num"><a href="#room-{n}">{n:02d}</a></td>'
            f'<td><a href="rooms/room-{n:02d}.svg">SVG</a> · <a href="rooms/room-{n:02d}.grid.svg">网格 SVG</a> · '
            f'<a href="rooms/room-{n:02d}.txt">ASCII</a></td>'
            f'<td><code>{esc(lv.get("screenshot") or "")}</code></td>'
            f'<td class="num">{terrain}</td>'
            f'<td class="small">{esc(" ".join(markers))}</td></tr>'
        )
    fps = timing["framerate"]
    mwait = timing["mwait"]
    actual_spawn = timing.get("spawn_actual_frames", mwait + 1)
    timing_rows = []
    for lv in levels:
        n = lv["level"]
        frames, seconds = door_time(timing, n)
        note = door_special_note(timing, n) or "正走开门（door 帧 0→100）"
        timing_rows.append(
            f'<tr><td class="num">{n:02d}</td><td class="num">{frames}</td>'
            f'<td class="num">{seconds:.3f} s</td><td>{esc(note)}</td></tr>'
        )
    palette_rows = []
    for group_key, group_name in (("game", "原游戏 / SWF"), ("text", "文字（DefineText）"), ("diagram", "本报告图示")):
        for item in colors.get(group_key, []):
            swatches = item.get("swatches") or [item["hex"]]
            sw = "".join(
                f'<span class="swatch" style="background:{esc(c)}" title="{esc(c)}"></span>'
                for c in swatches
            )
            palette_rows.append(
                f'<tr><td class="small">{esc(group_name)}</td><td><div class="swatches">{sw}</div></td>'
                f'<td><b>{esc(item["name"])}</b></td><td><code>{esc(item["hex"])}</code></td>'
                f'<td class="small">{esc(item.get("source", ""))}</td>'
                f'<td class="small">{esc(item.get("usage", ""))}</td></tr>'
            )
    text_rows = []
    for item in colors.get("text", []):
        sw = "".join(
            f'<span class="swatch" style="background:{esc(c)}" title="{esc(c)}"></span>'
            for c in (item.get("swatches") or [item["hex"]])
        )
        text_rows.append(
            f'<tr><td class="num">{item.get("char_id", "")}</td>'
            f'<td><code>{esc(item.get("text", ""))}</code></td>'
            f'<td><div class="swatches">{sw}</div></td><td><code>{esc(item["hex"])}</code></td>'
            f'<td>{esc(item.get("usage", ""))}</td>'
            f'<td class="small">{esc(item.get("source", ""))}</td></tr>'
        )
    room_cards = []
    for lv in levels:
        n = lv["level"]
        grid = lv["grid"]
        ascii_lines = ascii_grid(grid)
        counts = count_values(grid)
        terrain = sum(1 for row in grid for v in row if not isinstance(v, str) and int(v) != 2)
        markers = []
        for k, arr in sorted(lv["markers"].items()):
            for p in arr:
                markers.append(
                    f'<span class="marker-chip"><b>{esc(k)}</b> ({p["x"]},{p["y"]})</span>'
                )
        count_text = " ".join(f"{esc(k)}:{v}" for k, v in sorted(counts.items(), key=lambda kv: (len(kv[0]), kv[0])))
        anomalies = [
            f"row {r['row']} len {r['raw_len']}"
            for r in maps["normalization"]["affected"]
            if r["level"] == n
        ]
        anomaly_html = (
            f'<div class="fact"><span class="k">规范化</span><span class="v">{esc("; ".join(anomalies))}（不足补 1，多余截断）</span></div>'
            if anomalies
            else ""
        )
        screenshot = lv.get("screenshot")
        shot_link = (
            f'<a href="rooms-human/{esc(screenshot)}">rooms-human/{esc(screenshot)}</a>'
            if screenshot
            else "—"
        )
        door_frames, door_seconds = door_time(timing, n)
        door_note = door_special_note(timing, n)
        door_note_html = f"（{esc(door_note)}）" if door_note else ""
        room_cards.append(
            f"""
      <article class="room-card" id="room-{n}">
        <header class="room-head">
          <h2>房间 {n:02d}</h2>
          <div class="room-links">
            <a href="rooms/room-{n:02d}.svg">精确 SVG</a>
            <a href="rooms/room-{n:02d}.grid.svg">网格 SVG</a>
            <a href="rooms/room-{n:02d}.txt">ASCII</a>
          </div>
        </header>
        <div class="room-body">
          <div class="map-col">
            <a href="rooms/room-{n:02d}.full.svg"><img class="map-img" src="rooms/room-{n:02d}.full.svg" alt="房间 {n:02d} 地图像素/矢量图（含 33×33 网格）" loading="lazy"></a>
            <div class="map-caption">33×33 网格，每格 18×18px，舞台 594×594px；图像由原始 Tile sprite 的 SVG 帧直接拼接，不含拟合。</div>
          </div>
          <div class="info-col">
            <div class="facts">
              <div class="fact"><span class="k">网格</span><span class="v">{len(grid[0])} × {len(grid)}（行列）· 图块 18 × 18 px</span></div>
              <div class="fact"><span class="k">有效地形图块数</span><span class="v">{terrain}（不含空图块 2）</span></div>
              <div class="fact"><span class="k">标记位置</span><span class="v">{''.join(markers) if markers else '—'}</span></div>
              <div class="fact"><span class="k">开门时长（正走 levelTimes）</span><span class="v">{door_frames} 移动帧 ≈ {door_seconds:.3f} s{door_note_html}</span></div>
              <div class="fact"><span class="k">原始截图</span><span class="v">{shot_link}</span></div>
              {anomaly_html}
              <div class="fact"><span class="k">图块代码计数</span><span class="v small">{esc(count_text)}</span></div>
            </div>
          </div>
        </div>
        <div class="ascii-wrap">
          <div class="ascii-title">ASCII 点阵拟合（33×33，一格一图块；图例见上）</div>
          <pre class="ascii-map">{esc(chr(10).join(ascii_lines))}</pre>
        </div>
      </article>"""
        )

    legend_rows = []
    for code in range(1, 24):
        t = tiles[str(code)]
        shape = t.get("shape_id")
        if code == 1:
            desc = "实心（满格）"
        elif code == 2:
            desc = "空（背景）"
        elif code == 23:
            desc = "半格实心（下半）"
        else:
            desc = f"斜坡 / 边角图块（shape {shape}）"
        tr = t.get("transform")
        tr_text = ", ".join(f"{v:g}" for v in tr) if tr else "—"
        legend_rows.append(
            f'<tr><td>{tile_preview_svg(t)}</td><td class="num">{code}</td><td><code>{esc(code_char(code))}</code></td>'
            f'<td>{esc(desc)}</td><td><code>{shape if shape else "—"}</code></td><td class="small"><code>{esc(tr_text)}</code></td></tr>'
        )

    style = f"""
:root {{
  --font: {FONT};
  --ink:#15181c; --muted:#5f6672; --line:#e2e5ea; --bg:#f5f6f8; --card:#ffffff;
  --fg:#ffffff; --mapbg:#9d9d9d;
}}
* {{ box-sizing: border-box; }}
html {{ scroll-behavior: smooth; }}
body {{ margin:0; background:var(--bg); color:var(--ink); font-family:var(--font); line-height:1.65; font-size:14px; }}
code, pre, .ascii-map {{ font-family:var(--font); }}
.page {{ max-width: 1180px; margin: 0 auto; padding: 28px 20px 64px; }}
header.hero {{ background:#111418; color:#fff; border-radius:16px; padding:30px 32px 26px; box-shadow:0 10px 30px rgba(0,0,0,.16); }}
header.hero h1 {{ margin:0 0 8px; font-size:30px; letter-spacing:.02em; }}
header.hero p {{ margin:4px 0; color:#c9ced6; }}
header.hero .meta {{ margin-top:14px; font-size:12px; color:#9aa3b0; }}
header.hero a {{ color:#9fc3ff; }}
section {{ margin-top:30px; }}
h2.sec {{ font-size:21px; margin:0 0 14px; padding-left:10px; border-left:5px solid #111418; }}
h3 {{ margin:18px 0 8px; font-size:16px; }}
.card {{ background:var(--card); border:1px solid var(--line); border-radius:14px; padding:18px 20px; box-shadow:0 2px 8px rgba(20,30,50,.04); }}
.note {{ background:#fff9e7; border:1px solid #f1dfa6; border-radius:10px; padding:10px 14px; color:#5b4b1f; font-size:13px; }}
.muted {{ color:var(--muted); }}
.small {{ font-size:12px; }}
code {{ font-size:.95em; background:#f0f2f5; padding:1px 5px; border-radius:4px; }}
.table-wrap {{ overflow-x:auto; border-radius:12px; border:1px solid var(--line); }}
table {{ width:100%; border-collapse:collapse; font-size:13px; background:#fff; }}
th, td {{ border:1px solid var(--line); padding:7px 9px; text-align:left; vertical-align:middle; }}
th {{ background:#f0f2f5; font-weight:700; white-space:nowrap; }}
td.num {{ text-align:right; font-variant-numeric: tabular-nums; white-space:nowrap; }}
.table-wrap table {{ border:0; }}
.table-wrap th, .table-wrap td {{ border-left:0; border-right:0; }}
.tile-grid {{ display:grid; grid-template-columns:repeat(auto-fill, minmax(150px, 1fr)); gap:8px; }}
.tile-card {{ display:flex; align-items:center; gap:8px; border:1px solid var(--line); border-radius:8px; padding:6px; background:#fbfbfc; }}
.tile-preview {{ flex:0 0 auto; line-height:0; }}
.tile-preview svg {{ display:block; border-radius:3px; }}
.tile-meta {{ font-size:11px; line-height:1.4; }}
.room-card {{ background:#fff; border:1px solid var(--line); border-radius:16px; overflow:hidden; box-shadow:0 3px 12px rgba(20,30,50,.05); margin-bottom:22px; }}
.room-head {{ display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:8px; padding:12px 18px; border-bottom:1px solid var(--line); background:#fbfbfc; }}
.room-head h2 {{ margin:0; font-size:19px; }}
.room-links {{ display:flex; flex-wrap:wrap; gap:10px; font-size:12px; }}
.room-links a {{ color:#2a4f9a; text-decoration:none; border:1px solid #cbd6ee; background:#f1f5ff; border-radius:999px; padding:2px 9px; }}
.room-links a:hover {{ text-decoration:underline; }}
.room-body {{ display:grid; grid-template-columns: minmax(0, 520px) minmax(0, 1fr); gap:22px; padding:18px; align-items:start; }}
.map-col {{ min-width:0; }}
.map-img {{ display:block; width:100%; max-width:520px; height:auto; border:1px solid var(--line); border-radius:8px; image-rendering:auto; }}
.map-caption {{ margin-top:7px; color:var(--muted); font-size:11px; }}
.facts {{ display:grid; gap:6px; }}
.fact {{ display:grid; grid-template-columns: 150px minmax(0,1fr); gap:10px; font-size:12px; padding:5px 0; border-bottom:1px dashed #e8eaee; }}
.fact .k {{ color:var(--muted); }}
.marker-chip {{ display:inline-block; border:1px solid #d0d7e4; background:#f7f9fc; border-radius:6px; padding:1px 6px; margin:1px 3px 1px 0; }}
.swatches {{ display:flex; flex-wrap:wrap; gap:3px; }}
.swatch {{ display:inline-block; width:22px; height:22px; border-radius:4px; border:1px solid rgba(0,0,0,.25); }}
.ascii-wrap {{ padding:0 18px 18px; }}
.ascii-title {{ font-size:12px; color:var(--muted); margin:2px 0 6px; }}
.ascii-map {{ margin:0; padding:12px; background:#f7f8fa; border:1px solid var(--line); border-radius:8px; font-size:13px; line-height:1.15; letter-spacing:0; overflow-x:auto; white-space:pre; }}
.kv {{ display:grid; grid-template-columns: 230px minmax(0,1fr); gap:4px 18px; font-size:13px; }}
.kv dt {{ color:var(--muted); }}
.kv dd {{ margin:0; }}
footer {{ margin-top:42px; color:var(--muted); font-size:12px; text-align:center; }}
@media (max-width: 900px) {{
  .room-body {{ grid-template-columns: 1fr; }}
  .fact {{ grid-template-columns: 1fr; gap:0; }}
  .kv {{ grid-template-columns: 1fr; }}
}}
"""

    nav = " · ".join(f'<a href="#room-{lv["level"]}">房间 {lv["level"]:02d}</a>' for lv in levels)
    body = f"""
<header class="hero">
  <h1>OneStepBack · 地图逆向报告</h1>
  <p>13 个使用中的关卡地图（level 0–12），从反编译代码的 TileGrid 关卡数组精确还原；SVG 使用原始 Tile sprite 矢量帧直接拼接，并另附 33×33 网格分割与 ASCII 点阵。</p>
  <p class="meta">来源：<code>game/one-step-back-6525.swf</code> · 反编译：<code>Main.as</code> / <code>Tile.as</code> / <code>TileGrid.as</code> · 参考截图：<code>rooms-human/</code>（按文件名顺序对应房间 00–12）· 字体：Maple Mono Normal NF CN</p>
</header>

<section>
  <h2 class="sec">一、为何选择 33×33</h2>
  <div class="card">
    <p>游戏在 <code>Main.as</code> 中通过 <code>new TileGrid(stage, this.levels[this.level], 33, 33, 18, 18)</code> 创建地图：<b>rows=33、cols=33、tile_width=18、tile_height=18</b>，舞台为 594×594 px。33×33 正好落在要求的 32×32～40×40 范围内，并且就是游戏原始图块网格，所以选择 <b>33×33</b>，不需要通过缩放或视觉拟合来猜测网格。</p>
    <p>代码中的 <code>this.levels</code> 实际定义了 16 组数组；<code>mlevel=12</code>，流程只会访问 <code>levels[0..12]</code>，共 13 个房间；另外 3 组（索引 13–15）保留在代码中但不在流程内，本报告未将其作为房间输出。</p>
  </div>
</section>

<section>
  <h2 class="sec">二、格网与图块</h2>
  <div class="table-wrap">
    <table>
      <thead><tr><th>项目</th><th>数值</th></tr></thead>
      <tbody>
        <tr><td>舞台</td><td>594 × 594 px</td></tr>
        <tr><td>网格</td><td>33 列 × 33 行</td></tr>
        <tr><td>单格 / 图块</td><td>18 × 18 px（Tile sprite 帧的 SVG 边界为 18.4 × 18.4，属于导出边界）</td></tr>
        <tr><td>行 / 列访问</td><td><code>levels[level][row][col]</code> → 绘制在 <code>x=col*18, y=row*18</code></td></tr>
        <tr><td>图块代码</td><td>1–23（1=实心满格；2=空/背景；其余为斜坡、边角、半格等）；s/f/r 等标记按空图块绘制</td></tr>
        <tr><td>图块来源</td><td><code>DefineSprite_143_Tile</code> 的 1–23 帧；形状 131–142 与 <code>game/shapes/map/*.svg</code> 路径一致，形状 99 用于满格/半格</td></tr>
        <tr><td>报告配色</td><td>地形 <code>#FFFFFF</code>；背景使用 <code>#9D9D9D</code>（原 SWF 背景 <code>#330099</code>、背景 sprite 渐变 <code>#6A6A6A→#9D9D9D</code>；颜色不是本次逆向重点）</td></tr>
      </tbody>
    </table>
  </div>
  <h3>ASCII 图块字符表</h3>
  <div class="tile-grid">{''.join(tile_cards)}</div>
  <div class="table-wrap" style="margin-top:12px">
    <table>
      <thead><tr><th>预览</th><th>代码</th><th>ASCII</th><th>几何</th><th>shape</th><th>Tile 帧 transform (a,b,c,d,e,f)</th></tr></thead>
      <tbody>{''.join(legend_rows)}</tbody>
    </table>
  </div>
  <p class="muted" style="margin-top:8px">ASCII 标记：<code>s</code>=起点/门标记，<code>f</code>=终点/门标记，<code>r</code>=星形标记，<code>x</code>=代码中的 <code>ff</code> 标记（只出现在未使用数组中）。这些标记所在图块在 TileGrid 中仍是空图块 2，SVG 地形不绘制它们；坐标见每房间信息。</p>
</section>

<section>
  <h2 class="sec">三、时长（移动帧 / 对应时间）</h2>
  <div class="note">
    <b>出人（CharMirror / 镜像）</b>：<code>mwait = {mwait}</code> 移动帧 ≈ {mwait / fps:.3f} 秒，全游戏相同。代码中的触发判定是 <code>wait &gt; mwait</code>，因此严格按帧计，相邻两次出人的间隔是 <b>{actual_spawn} 移动帧 ≈ {actual_spawn / fps:.3f} 秒</b>（按 {fps} fps 连续移动换算）。<br>
    房间 0 和 12 不累计 <code>wait</code>，不出人；其余房间正走、倒走都使用同一个出人周期。
  </div>
  <h3>正走开门时长（levelTimes）</h3>
  <div class="table-wrap">
    <table>
      <thead><tr><th>房间</th><th>levelTimes（移动帧）</th><th>对应时间（{fps} fps）</th><th>说明</th></tr></thead>
      <tbody>{''.join(timing_rows)}</tbody>
    </table>
  </div>
  <p class="muted" style="margin-top:8px">“对应时间”按 SWF 头部帧率 {fps} fps、连续移动换算（1 移动帧 = 1/{fps} 秒）。开门数值来自 <code>levelTimes</code>，用于正走时 door 的开启；倒走时 door 帧由 <code>caughtM / totalM</code>（已吃掉的镜像比例）驱动，不使用 <code>levelTimes</code>。房间 0 与 12 是特殊房间，见上表。</p>
</section>

<section>
  <h2 class="sec">四、配色</h2>
  <h3>文字颜色（DefineText，重点）</h3>
  <div class="table-wrap">
    <table>
      <thead><tr><th>CharacterID</th><th>文字</th><th>色样</th><th>颜色值</th><th>用途</th><th>来源</th></tr></thead>
      <tbody>{''.join(text_rows)}</tbody>
    </table>
  </div>
  <p class="muted" style="margin-top:6px">DefineText(33) 与 DefineText(47) 都是单一段颜色；其余 DefineText 文字颜色不在此次重点范围内。</p>
  <h3>全部颜色</h3>
  <p class="muted">以下颜色分成“原游戏 / SWF”（从 SWF 标签、Sprite SVG 和 Main.as 的 ColorTransform/lineStyle 取得）、“文字（DefineText）”与“本报告图示”（SVG 地图、full.svg 标记）三组。色样只是显示近似，十六进制值才是来源值。</p>
  <div class="table-wrap" style="margin-top:12px">
    <table>
      <thead><tr><th>组</th><th>色样</th><th>名称</th><th>颜色值</th><th>来源</th><th>用途</th></tr></thead>
      <tbody>{''.join(palette_rows)}</tbody>
    </table>
  </div>
  <p class="muted" style="margin-top:8px">说明：<code>ColorTransform.color</code> 的源码十进制数值为角色 <code>3407871</code>（<code>0x33FFFF</code>）、倒走镜像/轨迹 <code>15977586</code>（<code>0xF3CC72</code>）；正走轨迹线 <code>lineStyle(2,16777215,…)</code> = <code>#FFFFFF</code>。background_27 是 40 帧循环渐变，上表只列了灰色、蓝色、暖色三个示例帧。</p>
</section>

<section>
  <h2 class="sec">五、房间列表</h2>
  <div class="table-wrap">
    <table>
      <thead><tr><th>房间</th><th>文件</th><th>参考截图（rooms-human）</th><th>有效地形格数</th><th>标记坐标</th></tr></thead>
      <tbody>{''.join(level_rows)}</tbody>
    </table>
  </div>
  <p class="muted" style="margin-top:8px">{nav}</p>
</section>

<section>
  <h2 class="sec">六、每个房间</h2>
  {''.join(room_cards)}
</section>

<section>
  <h2 class="sec">七、数据与复现</h2>
  <div class="card">
    <dl class="kv">
      <dt>数据来源</dt><dd><code>Main.as</code> 中的 <code>levels</code> 数组（16 组）；本报告使用索引 0–12。每组 33×33；详见 <code>data/maps.json</code>。</dd>
      <dt>数据规范化</dt><dd>LEVEL 2 第 9 行少 1 项、第 11–13 行多 1–2 项；LEVEL 12 第 17 行少 1 项。统一按“每行取前 33 列、不足补 1（实心满格）”处理；缺失的末列在对应截图中为白色实心区域，补 1 与截图一致，多出的项被 TileGrid 的行内索引自然忽略。</dd>
      <dt>SVG 还原</dt><dd><code>rooms/room-XX.svg</code> 仅包含地形图块；<code>rooms/room-XX.grid.svg</code> 是在同一矢量地图上叠加 33×33 网格线。SVG 直接使用原始 Tile 帧的 path 与 transform，不做轮廓拟合、不做视觉描摹。</dd>
      <dt>ASCII 拟合</dt><dd><code>rooms/room-XX.txt</code>：33 行 × 33 列，每格一个字符；<code>#</code>=代码1，<code>.</code>=代码2，<code>A–U</code>=代码3–23，<code>s/f/r/x</code>=标记。</dd>
      <dt>附属数据</dt><dd><code>rooms.csv</code>（每格一行，含 raw/code/ascii/shape）、<code>rooms_summary.csv</code>（房间摘要）、<code>flow.json</code>（全部数据）。</dd>
      <dt>时长数据</dt><dd><code>data/timing.json</code>：<code>framerate=30</code>、<code>mwait=70</code>、<code>levelTimes</code> 以及 <code>wait &gt; mwait</code> 等说明；报告只展示流程使用的房间 0–12。</dd>
      <dt>配色数据</dt><dd><code>data/colors.json</code>：原游戏/SWF 颜色（背景、图块、角色、镜像、Door/Door2、Star、Diamond、粒子）与本报告 SVG/full.svg 图示颜色；<code>flow.json</code> 的 <code>palette</code> 字段同步输出。</dd>
      <dt>参考截图</dt><dd><code>rooms-human/</code> 下 13 张截图按文件名排序后依次对应房间 00–12；报告仅作对照链接，没有用截图进行视觉拟合。</dd>
      <dt>生成</dt><dd>在 OneStepBack 目录执行 <code>python tools/build_flow.py</code>（输入为 <code>data/maps.json</code>、<code>data/tiles.json</code>、<code>data/timing.json</code> 与 <code>data/colors.json</code>）。</dd>
    </dl>
  </div>
</section>

<footer>OneStepBack / TimeBender2 地图逆向 · 代码精确提取版</footer>
"""
    return (
        "<!DOCTYPE html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        "<title>OneStepBack · 地图逆向报告</title>\n"
        f"<style>{style}</style>\n</head>\n<body>\n<div class=\"page\">\n{body}\n</div>\n</body>\n</html>\n"
    )


def build_markdown(maps, tiles, timing, colors):
    lines = []
    a = lines.append
    a("# OneStepBack · 地图逆向报告（文字版）")
    a("")
    a("> 来源：`game/one-step-back-6525.swf` 反编译的 `Main.as`；地图为 33×33 的 TileGrid，每格 18×18px，舞台 594×594px。完全可视化报告见 [flow.html](flow.html)。")
    a("")
    a("## 为什么是 33×33")
    a("")
    a("- `Main.as`: `new TileGrid(stage, this.levels[this.level], 33, 33, 18, 18)`；要求范围 32×32～40×40，原始网格正好 33×33。")
    a("- `mlevel = 12`，流程使用 `levels[0..12]` 共 13 个房间；代码里另有三组未使用数组（索引 13–15）。")
    a("- `s` / `f` / `ff` / `r` 在 TileGrid 中按空图块 2 处理；它们作为标记保留在 ASCII 中。")
    a("")
    a("## 图块字符表")
    a("")
    a("| 代码 | ASCII | 几何 | shape |")
    a("|---:|---|---|---:|")
    for code in range(1, 24):
        t = tiles[str(code)]
        shape = t.get("shape_id")
        if code == 1:
            desc = "实心（满格）"
        elif code == 2:
            desc = "空（背景）"
        elif code == 23:
            desc = "半格实心（下半）"
        else:
            desc = "斜坡 / 边角图块"
        a(f"| {code} | `{code_char(code)}` | {desc} | {shape if shape else '—'} |")
    a("")
    a("> 预览小图与 Tile 帧 transform 见 `flow.html` 第二节。")
    a("")
    a("## 时长（移动帧 / 对应时间）")
    a("")
    fps = timing["framerate"]
    mwait = timing["mwait"]
    actual_spawn = timing.get("spawn_actual_frames", mwait + 1)
    a(f"- 出人（CharMirror）：`mwait = {mwait}` 移动帧 ≈ {mwait / fps:.3f} 秒，全游戏相同；代码判定 `wait > mwait`，严格按帧计相邻出人间隔为 **{actual_spawn} 移动帧 ≈ {actual_spawn / fps:.3f} 秒**（{fps} fps 连续移动）。房间 0、12 不累计 `wait`、不出人；其余房间正/倒走均使用同一周期。")
    a("- 正走开门时长来自 `levelTimes`；倒走时 door 帧由 `caughtM / totalM` 驱动，不使用 `levelTimes`。")
    a("")
    a("| 房间 | levelTimes（移动帧） | 对应时间（30 fps） | 说明 |")
    a("|---:|---:|---:|---|")
    for lv in maps["levels"]:
        if not lv["used"]:
            continue
        n = lv["level"]
        frames, seconds = door_time(timing, n)
        note = door_special_note(timing, n) or "正走开门（door 帧 0→100）"
        a(f"| {n:02d} | {frames} | {seconds:.3f} s | {note} |")
    a("")
    a("## 配色")
    a("")
    a("### 文字颜色（DefineText，重点）")
    a("")
    a("| CharacterID | 文字 | 颜色值 | 用途 | 来源 |")
    a("|---:|---|---|---|---|")
    for item in colors.get("text", []):
        a(f"| {item.get('char_id', '')} | `{item.get('text', '')}` | `{item['hex']}` | {item.get('usage', '')} | {item.get('source', '')} |")
    a("")
    a("> DefineText(33) 与 DefineText(47) 都是单一段颜色。")
    a("")
    a("### 全部颜色")
    a("")
    a("| 组 | 名称 | 颜色值 | 来源 | 用途 |")
    a("|---|---|---|---|---|")
    for group_key, group_name in (("game", "原游戏 / SWF"), ("text", "文字（DefineText）"), ("diagram", "本报告图示")):
        for item in colors.get(group_key, []):
            a(f"| {group_name} | {item['name']} | `{item['hex']}` | {item.get('source', '')} | {item.get('usage', '')} |")
    a("")
    a("> `ColorTransform.color` 的源码值：角色 `3407871` = `0x33FFFF`，倒走镜像/轨迹 `15977586` = `0xF3CC72`；正走轨迹 `lineStyle(2,16777215,…)` = `#FFFFFF`。背景 sprite `background_27` 是 40 帧循环渐变，表中只列灰/蓝/暖三个示例帧。")
    a("")
    a("## 房间列表")
    a("")
    a("| 房间 | 参考截图 | SVG | 网格 SVG | ASCII | 有效地形格数 |")
    a("|---:|---|---|---|---|---:|")
    for lv in maps["levels"]:
        if not lv["used"]:
            continue
        n = lv["level"]
        terrain = sum(1 for row in lv["grid"] for v in row if not isinstance(v, str) and int(v) != 2)
        a(f"| {n:02d} | `{lv.get('screenshot') or '—'}` | [SVG](rooms/room-{n:02d}.svg) | [网格 SVG](rooms/room-{n:02d}.grid.svg) | [ASCII](rooms/room-{n:02d}.txt) | {terrain} |")
    a("")
    a("## 各房间")
    a("")
    for lv in maps["levels"]:
        if not lv["used"]:
            continue
        n = lv["level"]
        grid = lv["grid"]
        a(f"### 房间 {n:02d}")
        a("")
        a(f"![房间 {n:02d} 地图（33×33 网格）](rooms/room-{n:02d}.grid.svg)")
        a("")
        a(f"- 精确 SVG：[rooms/room-{n:02d}.svg](rooms/room-{n:02d}.svg)")
        a(f"- 带网格 SVG：[rooms/room-{n:02d}.grid.svg](rooms/room-{n:02d}.grid.svg)")
        a(f"- 参考截图：[rooms-human/{lv.get('screenshot')}](rooms-human/{lv.get('screenshot')})")
        door_frames, door_seconds = door_time(timing, n)
        door_note = door_special_note(timing, n)
        door_suffix = f"（{door_note}）" if door_note else ""
        a(f"- 开门时长（正走 levelTimes）：{door_frames} 移动帧 ≈ {door_seconds:.3f} 秒{door_suffix}")
        markers = "; ".join(
            f"{k}: " + ", ".join(f"({p['x']},{p['y']})" for p in arr)
            for k, arr in sorted(lv["markers"].items())
        )
        a(f"- 标记坐标：{markers or '—'}")
        a("")
        a("```text")
        for row in ascii_grid(grid):
            a(row)
        a("```")
        a("")
    a("## 数据与复现")
    a("")
    a("- `data/maps.json`：从 `Main.as` 提取的 16 组关卡、规范化后的网格、标记、截图顺序。")
    a("- `data/tiles.json`：Tile sprite 的 1–23 帧 path / transform / shape id。")
    a("- `data/timing.json`：`framerate=30`、`mwait=70`、`levelTimes` 及时间判定说明。")
    a("- `data/colors.json`：原游戏/SWF 颜色与本报告图示颜色；`flow.json` 的 `palette` 字段同步输出。")
    a("- `rooms.csv`：每格一行（room,row,col,raw,code,ascii,shape_id,is_marker,marker）。")
    a("- `rooms_summary.csv`：房间摘要。")
    a("- `flow.json`：全部机器可读数据。")
    a("- 规范化：LEVEL 2 第 9 行少 1 项、11–13 行多出项；LEVEL 12 第 17 行少 1 项。统一截取前 33 列、不足补 1（实心图块）。缺失末列在截图中为白色实心，补 1 与截图一致。")
    a("")
    a("SVG 直接使用原始 Tile 帧的矢量 path 和 transform；`rooms/room-XX.png` 不是本报告的地图源（本报告以 SVG 精确还原）。")
    return "\n".join(lines) + "\n"


def main():
    maps, tiles, timing, colors = load()
    ROOM_DIR.mkdir(exist_ok=True)
    levels = [lv for lv in maps["levels"] if lv["used"]]
    fps = timing["framerate"]

    # Normalize and persist per-level data
    out_levels = []
    for lv in levels:
        n = lv["level"]
        grid = lv["grid"]
        ascii_lines = ascii_grid(grid)
        counts = count_values(grid)
        terrain = sum(1 for row in grid for v in row if not isinstance(v, str) and int(v) != 2)
        open_frames, open_seconds = door_time(timing, n)
        open_note = door_special_note(timing, n)
        # files
        (ROOM_DIR / f"room-{n:02d}.svg").write_text(make_map_svg(lv, tiles, False), encoding="utf-8")
        (ROOM_DIR / f"room-{n:02d}.grid.svg").write_text(make_map_svg(lv, tiles, True), encoding="utf-8")
        (ROOM_DIR / f"room-{n:02d}.full.svg").write_text(make_map_svg(lv, tiles, True, True), encoding="utf-8")
        (ROOM_DIR / f"room-{n:02d}.txt").write_text("\n".join(ascii_lines) + "\n", encoding="utf-8", newline="\n")
        out_levels.append(
            {
                "room": n,
                "screenshot": lv.get("screenshot"),
                "rows": len(grid),
                "cols": len(grid[0]),
                "tile_width": TILE_W,
                "tile_height": TILE_H,
                "markers": lv["markers"],
                "raw_row_lengths": lv["raw_row_lengths"],
                "terrain_cells": terrain,
                "door_open_frames": open_frames,
                "door_open_seconds": open_seconds,
                "door_open_uses_levelTimes": open_note is None,
                "door_open_note": open_note,
                "counts": dict(sorted(counts.items(), key=lambda kv: (len(kv[0]), kv[0]))),
                "ascii": ascii_lines,
                "files": {
                    "svg": f"rooms/room-{n:02d}.svg",
                    "grid_svg": f"rooms/room-{n:02d}.grid.svg",
                    "ascii": f"rooms/room-{n:02d}.txt",
                },
                "grid": grid,
            }
        )
    # 未使用关卡另外输出到 rooms-extra；不进入任何报告/汇总数据。
    extra_dir = OUT / "rooms-extra"
    extra_dir.mkdir(exist_ok=True)
    for lv in maps["levels"]:
        if lv["used"]:
            continue
        n = lv["level"]
        grid = lv["grid"]
        (extra_dir / f"room-{n:02d}.svg").write_text(
            make_map_svg(lv, tiles, False), encoding="utf-8"
        )
        (extra_dir / f"room-{n:02d}.grid.svg").write_text(
            make_map_svg(lv, tiles, True), encoding="utf-8"
        )
        (extra_dir / f"room-{n:02d}.full.svg").write_text(
            make_map_svg(lv, tiles, True, True), encoding="utf-8"
        )
        (extra_dir / f"room-{n:02d}.txt").write_text(
            "\n".join(ascii_grid(grid)) + "\n", encoding="utf-8", newline="\n"
        )
    # room CSV
    with (OUT / "rooms.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["room", "row", "col", "raw", "code", "ascii", "shape_id", "is_marker", "marker"])
        for lv in levels:
            n = lv["level"]
            for y, row in enumerate(lv["grid"]):
                for x, v in enumerate(row):
                    code = cell_code(v)
                    shape = tiles[str(code)].get("shape_id")
                    marker = v if isinstance(v, str) else ""
                    w.writerow([n, y, x, v, code, cell_char(v), shape if shape else "", bool(marker), marker])
    # summary CSV
    with (OUT / "rooms_summary.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["room", "screenshot", "rows", "cols", "tile_width", "tile_height", "terrain_cells", "door_open_frames", "door_open_seconds", "door_open_uses_levelTimes", "door_open_note", "markers", "counts", "svg", "grid_svg", "ascii"])
        for lv in levels:
            n = lv["level"]
            counts = count_values(lv["grid"])
            terrain = sum(1 for row in lv["grid"] for v in row if not isinstance(v, str) and int(v) != 2)
            open_frames, open_seconds = door_time(timing, n)
            open_note = door_special_note(timing, n)
            markers = ";".join(
                f"{k}:" + ",".join(f"{p['x']},{p['y']}" for p in arr)
                for k, arr in sorted(lv["markers"].items())
            )
            w.writerow([n, lv.get("screenshot"), len(lv["grid"]), len(lv["grid"][0]), TILE_W, TILE_H, terrain, open_frames, f"{open_seconds:.3f}", open_note is None, open_note or "", markers, json.dumps(dict(sorted(counts.items())), ensure_ascii=False), f"rooms/room-{n:02d}.svg", f"rooms/room-{n:02d}.grid.svg", f"rooms/room-{n:02d}.txt"])
    # flow json
    flow = {
        "title": "OneStepBack · 地图逆向报告",
        "font": "Maple Mono Normal NF CN",
        "source": maps["source"],
        "grid": maps["grid"],
        "architecture_note": maps.get("architecture_note"),
        "normalization": maps.get("normalization"),
        "tile_character_legend": {str(code): {"char": code_char(code), "shape_id": tiles[str(code)].get("shape_id"), "path": tiles[str(code)].get("path"), "transform": tiles[str(code)].get("transform")} for code in range(1, 24)},
        "marker_characters": MARKER_CHARS,
        "timing": {
            "framerate": fps,
            "unit": "movement frame",
            "mwait": timing["mwait"],
            "mwait_seconds": timing["mwait"] / fps,
            "spawn_actual_frames": timing.get("spawn_actual_frames", timing["mwait"] + 1),
            "spawn_actual_seconds": timing.get("spawn_actual_frames", timing["mwait"] + 1) / fps,
            "spawn_condition": timing.get("spawn_condition"),
            "spawn_note": timing.get("notes", {}).get("spawn"),
            "levelTimes_by_room": {str(lv["level"]): tuple(door_time(timing, lv["level"])) for lv in levels},
            "door_note": timing.get("notes", {}).get("door"),
            "special_rooms": {str(n): door_special_note(timing, n) for n in range(13) if door_special_note(timing, n)},
        },
        "palette": colors,
        "levels": out_levels,
    }
    (OUT / "flow.json").write_text(json.dumps(flow, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # HTML / MD
    (OUT / "flow.html").write_text(build_html(maps, tiles, timing, colors), encoding="utf-8")
    (OUT / "FLOW.md").write_text(build_markdown(maps, tiles, timing, colors), encoding="utf-8")
    print("OK")
    print("rooms:", len(out_levels), "grid:", GRID_COLS, "x", GRID_ROWS)
    for lv in out_levels:
        print(lv["room"], lv["terrain_cells"], lv["screenshot"])


if __name__ == "__main__":
    raise SystemExit(main())
