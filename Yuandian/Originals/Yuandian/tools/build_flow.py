#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 game/yuandian.dat + game/yuandian.pas 生成《原点》可读游戏流程。

产物（均写在仓库根目录，game/ 被 .gitignore 忽略，不存放产物）：
  flow.html              完整可读流程（配色、房间格子图、方向、时间、剧情）
  flow.json              同一份数据的机器可读版本
  rooms.csv              每个格子一行（room,row,col,cell,meaning）
  rooms_summary.csv      房间摘要（方向、时间、i/o/e 坐标）
  story.csv              剧情文字与颜色
  rooms/room-XX.png      每个房间的 640×640 格子图（20px/格）
  rooms/room-XX.txt      每个房间的 ASCII 点阵地图（32×32 行）
  FLOW.md                文字版摘要
"""
from __future__ import annotations

import csv
import html
import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DAT = ROOT / "game" / "yuandian.dat"

BDSZ = 20
FRAMERATE = 60
GRID_W = 32
GRID_H = 32
STP_STP = 0xA0  # 160，过去的自己/追逐者产生间隔（移动帧）
STP_MAX = 0x10000
PLAYER_W = 16
PLAYER_H = 36

PHASES = {
    "forward": {
        "name": "正走",
        "short": "正",
        "desc": "躲避“追逐者”（过去的自己）",
        "gsit": 1,
        "text_color": "#0000BF",
        "text_hex_bgr": "$BF*c[1]",
    },
    "backward": {
        "name": "倒走",
        "short": "倒",
        "desc": "吃掉“追逐者”（过去的自己）",
        "gsit": 2,
        "text_color": "#7F7F00",
        "text_hex_bgr": "$7F*c[2]",
    },
}

PALETTE = [
    {
        "name": "背景 / 地板",
        "hex": "#FFFFFF",
        "rgb": [255, 255, 255],
        "source": "CreateWin(w,h,black,white) / Clear()",
        "usage": "房间地板与过场遮罩底色",
    },
    {
        "name": "墙",
        "hex": "#808080",
        "rgb": [128, 128, 128],
        "source": "pbd[1] := gray (#808080)",
        "usage": "网格值 x；20×20 像素一格；外圈由程序强制为墙",
    },
    {
        "name": "玩家",
        "hex": "#000000",
        "rgb": [0, 0, 0],
        "source": "($80-$80)*c[3-gsit] = 0",
        "usage": "16×36 像素的黑色矩形",
    },
    {
        "name": "过去的自己（正走）",
        "hex": "#404000 → #7F7F00",
        "rgb": [64, 64, 0],
        "source": "($80-colorc)*c[3]，c[3]=(1,1,0)，colorc 每次 /2",
        "usage": "每 160 移动帧一个残影；越旧越亮，亮度从 0x40 到 0x7F",
        "swatches": ["#404000", "#606000", "#707000", "#787800", "#7C7C00", "#7E7E00", "#7F7F00"],
    },
    {
        "name": "过去的自己（倒走）",
        "hex": "#000040 → #00007F",
        "rgb": [0, 0, 64],
        "source": "($80-colorc)*c[1]，c[1]=(0,0,1)",
        "usage": "每 160 移动帧一个残影；越旧越亮，亮度从 0x40 到 0x7F",
        "swatches": ["#000040", "#000060", "#000070", "#000078", "#00007C", "#00007E", "#00007F"],
    },
    {
        "name": "起点 i 的生成进度条（正走）",
        "hex": "#7F7F00",
        "rgb": [127, 127, 0],
        "source": "($7F-colorc)*c[2]，c[2]=(1,1,0)",
        "usage": "gsit=1 时在 i 处，随 160 帧周期伸缩的黄色条（满值约 #7F7F00）",
    },
    {
        "name": "起点 i 的生成进度条（倒走）",
        "hex": "#00007F",
        "rgb": [0, 0, 127],
        "source": "($7F-colorc)*c[1]，c[1]=(0,0,1)",
        "usage": "gsit=2 时在 i 处，随 160 帧周期伸缩的蓝色条",
    },
    {
        "name": "过关门 o 的开门进度条（正走 / 序章）",
        "hex": "#0000BF",
        "rgb": [0, 0, 191],
        "source": "$BF*c[gsit]，gsit=0/1 时 c[0]=c[1]=(0,0,1)",
        "usage": "高度 = min(36, (stpn+1)/stpm*36)，随时间充满",
    },
    {
        "name": "过关门 o 的开门进度条（倒走）",
        "hex": "#BFBF00",
        "rgb": [191, 191, 0],
        "source": "$BF*c[2]，c[2]=(1,1,0)",
        "usage": "gsit=2 时 o 处的黄色进度条",
    },
    {
        "name": "出口 e",
        "hex": "#FF0000",
        "rgb": [255, 0, 0],
        "source": "$FF*c[4]，c[4]=(1,0,0)",
        "usage": "仅房间 0 存在；gsit=0 时碰到即 closewin()（结束游戏）",
    },
    {
        "name": "剧情文字（正走 / 序章）",
        "hex": "#0000BF",
        "rgb": [0, 0, 191],
        "source": "c[1]*$BF，c[1]=(0,0,1)",
        "usage": "gsit<2 时显示 stext[room,1,1..4]",
    },
    {
        "name": "剧情文字（倒走）",
        "hex": "#7F7F00",
        "rgb": [127, 127, 0],
        "source": "c[2]*$7F，c[2]=(1,1,0)",
        "usage": "gsit=2 时显示 stext[room,2,1..4]",
    },
]

GLYPHS = {
    "i": ["..#..", ".....", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "o": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "e": [".###.", "#...#", "#####", "#....", "#....", "#...#", ".###."],
}

MEANING = {
    "x": "墙",
    ".": "地板",
    "i": "起点 i（正走出生点 / 倒走终点）",
    "o": "过关门 o（倒走出生点）",
    "e": "出口 e（仅房间 0；gsit=0 时触碰即结束游戏）",
}


def parse_dat(path: Path):
    lines = path.read_bytes().decode("gbk").splitlines()
    idx = 0
    bdln = int(lines[idx])
    idx += 1
    bdw, bdh = map(int, lines[idx].split())
    idx += 1

    forward_texts = {}
    for lv in range(bdln + 1):
        forward_texts[lv] = lines[idx : idx + 4]
        idx += 4

    backward_texts = {}
    for lv in range(bdln, 0, -1):
        backward_texts[lv] = lines[idx : idx + 4]
        idx += 4

    rooms = []
    for lv in range(bdln + 1):
        stpm = int(lines[idx])
        idx += 1
        raw_rows = lines[idx : idx + bdh]
        idx += bdh
        if len(raw_rows) != bdh or any(len(r) != bdw for r in raw_rows):
            raise ValueError(f"room {lv}: bad grid dimensions")
        grid = [list(r) for r in raw_rows]
        # initbd() 强制把最外圈设为墙
        for x in range(bdw):
            grid[0][x] = "x"
            grid[bdh - 1][x] = "x"
        for y in range(bdh):
            grid[y][0] = "x"
            grid[y][bdw - 1] = "x"
        coords = {}
        for y, row in enumerate(grid):
            for x, ch in enumerate(row):
                if ch in "ioe":
                    if ch in coords:
                        raise ValueError(f"room {lv}: duplicate {ch}")
                    coords[ch] = {"x": x, "y": y}
        rooms.append(
            {
                "lv": lv,
                "stpm": stpm,
                "raw_grid": raw_rows,
                "grid": ["".join(r) for r in grid],
                "coords": coords,
            }
        )

    if idx != len(lines):
        raise ValueError(f"trailing data: {len(lines) - idx} lines")
    return {
        "bdln": bdln,
        "bdw": bdw,
        "bdh": bdh,
        "forward_texts": forward_texts,
        "backward_texts": backward_texts,
        "rooms": rooms,
        "source_lines": len(lines),
    }


def room_phases(lv: int):
    if lv == 0:
        return [
            {
                "key": "forward",
                "label": "正走（序章）",
                "desc": "正走；此时过去的自己只显示、不触发碰撞",
                "gsit": 0,
                "text_color": "#0000BF",
            }
        ]
    return [
        {
            "key": "forward",
            "label": "正走（躲避）",
            "desc": PHASES["forward"]["desc"],
            "gsit": 1,
            "text_color": PHASES["forward"]["text_color"],
        },
        {
            "key": "backward",
            "label": "倒走（吃掉）",
            "desc": PHASES["backward"]["desc"],
            "gsit": 2,
            "text_color": PHASES["backward"]["text_color"],
        },
    ]


def ts(seconds: float) -> str:
    return f"{seconds:.3f}".rstrip("0").rstrip(".") if seconds != int(seconds) else f"{seconds:.1f}"


def fmt_seconds(frames: int) -> str:
    s = frames / FRAMERATE
    return f"{s:.3f} s"


def build_model(parsed):
    rooms = []
    for r in parsed["rooms"]:
        lv = r["lv"]
        rooms.append(
            {
                "lv": lv,
                "stpm": r["stpm"],
                "stpm_seconds": r["stpm"] / FRAMERATE,
                "spawn_interval": STP_STP,
                "spawn_interval_seconds": STP_STP / FRAMERATE,
                "width": parsed["bdw"],
                "height": parsed["bdh"],
                "grid": r["grid"],
                "coords": r["coords"],
                "phases": room_phases(lv),
            }
        )
    return rooms


def story_item(parsed, source_room, source_phase, role, pair_room, display_window):
    if source_phase == "forward":
        texts = parsed["forward_texts"][source_room]
        color = PHASES["forward"]["text_color"]
        source_label = "正走"
    else:
        texts = parsed["backward_texts"][source_room]
        color = PHASES["backward"]["text_color"]
        source_label = "倒走"
    return {
        "pair_room": pair_room,
        "role": role,
        "source_room": source_room,
        "source_phase": source_phase,
        "source_label": source_label,
        "color_hex": color,
        "texts": list(texts),
        "display_window": display_window,
    }


def build_story(parsed):
    """剧情配对：进入房间 N 的正走剧情（来自房间 N-1） ↔ 通过房间 N 的倒走剧情（来自房间 N）。

    F0..F8 分别是进入房间 1..9 的正走剧情；F9 是房间 9 正走转身前的转折剧情；
    B9..B1 分别是倒走通过房间 9..1 的剧情。
    """
    pairs = []
    for n in range(1, 10):
        enter = story_item(
            parsed,
            n - 1,
            "forward",
            "正走进入剧情",
            n,
            f"在房间 {n - 1} 到达过关门 o 后、进入房间 {n} 前显示",
        )
        pass_ = story_item(
            parsed,
            n,
            "backward",
            "倒走通过剧情",
            n,
            f"在房间 {n} 倒走回到起点 i 后、进入房间 {n - 1} 前显示",
        )
        pairs.append({"pair_room": n, "enter": enter, "pass": pass_})
    turn = story_item(
        parsed,
        9,
        "forward",
        "转折剧情",
        None,
        "在房间 9 正走到达过关门 o 后、转身进入倒走前显示（无配对）",
    )
    play_order = [pair["enter"] for pair in pairs] + [turn] + [
        pair["pass"] for pair in reversed(pairs)
    ]
    return {
        "pairing_rule": "配对 N（房间 N，N=1..9）：正走进入剧情 = 房间 N-1 的正走过关剧情；倒走通过剧情 = 房间 N 的倒走过关剧情。房间 9 正走过关后的剧情是单独的转折剧情。",
        "pairs": pairs,
        "turn": turn,
        "play_order": play_order,
    }


# ---------- PNG ----------


def _chunk(tag: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def write_png(path: Path, width: int, height: int, rgb_rows):
    raw = bytearray()
    for row in rgb_rows:
        raw.append(0)
        raw.extend(row)
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _chunk(b"IEND", b"")
    path.write_bytes(png)


def make_room_png(room, path: Path):
    cell = BDSZ
    W = room["width"] * cell
    H = room["height"] * cell
    wall = (128, 128, 128)
    floor = (255, 255, 255)
    grid_line = (225, 225, 225)
    marker_colors = {
        "i": ((191, 191, 0), (0, 0, 0)),
        "o": ((0, 0, 191), (255, 255, 255)),
        "e": ((255, 0, 0), (255, 255, 255)),
    }

    img = [[floor for _ in range(W)] for _ in range(H)]
    for y, row in enumerate(room["grid"]):
        for x, ch in enumerate(row):
            if ch == "x":
                col = wall
            elif ch in marker_colors:
                col = marker_colors[ch][0]
            else:
                col = floor
            for yy in range(y * cell, (y + 1) * cell):
                line = img[yy]
                for xx in range(x * cell, (x + 1) * cell):
                    line[xx] = col

    # 1px 网格线
    for x in range(0, W, cell):
        for yy in range(H):
            img[yy][x] = grid_line
    for y in range(0, H, cell):
        for xx in range(W):
            img[y][xx] = grid_line

    # 标记字母，5×7 字体放大 2 倍（10×14）
    for y, row in enumerate(room["grid"]):
        for x, ch in enumerate(row):
            if ch not in GLYPHS:
                continue
            _, fg = marker_colors[ch]
            glyph = GLYPHS[ch]
            scale = 2
            gx0 = x * cell + (cell - 5 * scale) // 2
            gy0 = y * cell + (cell - 7 * scale) // 2
            for gy, grow in enumerate(glyph):
                for gx, bit in enumerate(grow):
                    if bit != "#":
                        continue
                    for dy in range(scale):
                        for dx in range(scale):
                            px = gx0 + gx * scale + dx
                            py = gy0 + gy * scale + dy
                            if 0 <= px < W and 0 <= py < H:
                                img[py][px] = fg

    rows = [bytes(component for px in line for component in px) for line in img]
    write_png(path, W, H, rows)


# ---------- HTML helpers ----------

TICKS = (0, 8, 16, 24, 31)


def svg_grid(room):
    cell = 14
    margin = 18
    size = margin * 2 + GRID_W * cell
    grid = room["grid"]
    parts = [
        f'<svg class="grid-svg" viewBox="0 0 {size} {size}" width="{size}" height="{size}" '
        f'role="img" aria-label="房间 {room["lv"]} 的 32×32 格子图">'
    ]
    for t in TICKS:
        cx = margin + t * cell + cell / 2
        cy = margin + t * cell + cell / 2
        parts.append(
            f'<text class="axis" x="{cx:.1f}" y="{margin - 5}" text-anchor="middle">{t}</text>'
        )
        parts.append(
            f'<text class="axis" x="{margin - 6}" y="{cy + 3:.1f}" text-anchor="end">{t}</text>'
        )
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch == "x":
                fill, stroke = "#808080", "#6f6f6f"
            elif ch == "i":
                fill, stroke = "#BFBF00", "#8a8a00"
            elif ch == "o":
                fill, stroke = "#0000BF", "#000080"
            elif ch == "e":
                fill, stroke = "#FF0000", "#a00000"
            else:
                fill, stroke = "#FFFFFF", "#E3E3E3"
            px = margin + x * cell
            py = margin + y * cell
            parts.append(
                f'<rect x="{px}" y="{py}" width="{cell}" height="{cell}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="0.6" shape-rendering="crispEdges"/>'
            )
            if ch in "ioe":
                color = "#000000" if ch == "i" else "#FFFFFF"
                parts.append(
                    f'<text x="{px + cell / 2:.1f}" y="{py + cell / 2 + 0.5:.1f}" '
                    f'text-anchor="middle" dominant-baseline="central" '
                    f'font-family="Arial, sans-serif" font-size="11" font-weight="700" '
                    f'fill="{color}">{ch}</text>'
                )
    parts.append("</svg>")
    return "".join(parts)


def esc(s):
    return html.escape(str(s), quote=True)


def mode_badge(ph):
    cls = "badge forward" if ph["key"] == "forward" else "badge backward"
    return f'<span class="{cls}">{esc(ph["label"])}</span>'


def story_block(item, anchor_id, title):
    lines = []
    for i, text in enumerate(item["texts"], start=1):
        cls = "zh" if i <= 2 else "en"
        lines.append(f'<li class="{cls}">{esc(text)}</li>')
    color = item["color_hex"]
    sub = f"来源：房间 {item['source_room']} · {item['source_label']}；{item['display_window']}"
    return (
        f'<div class="story" id="{anchor_id}" style="--story-color:{color}">'
        f'<div class="story-head"><span class="story-title">{esc(title)}</span>'
        f'<span class="story-color"><span class="dot" style="background:{color}"></span>'
        f'{color}</span></div>'
        f'<div class="story-sub">{esc(sub)}</div>'
        f'<ol class="story-lines">{"".join(lines)}</ol></div>'
    )


def build_html(model, story, parsed):
    # --- flow chain ---
    chain = []
    for r in model:
        chain.append(f'<span class="chain-node f">房间 {r["lv"]} · 正</span>')
    # forward 1..9 after room0 already appended; backward 9..1
    for lv in range(9, 0, -1):
        chain.append(f'<span class="chain-node b">房间 {lv} · 倒</span>')
    chain.append('<span class="chain-node loop">回到 房间 0 · 正（循环）</span>')
    chain_html = '<span class="chain-arrow">→</span>'.join(chain)

    # --- parameter table ---
    param_rows = []
    for r in model:
        phases = "；".join(p["label"] for p in r["phases"])
        coords = " ".join(
            f'{k}({v["x"]},{v["y"]})' for k, v in sorted(r["coords"].items())
        )
        param_rows.append(
            f'<tr><td class="num">{r["lv"]}</td><td>{esc(phases)}</td>'
            f'<td class="num">{r["stpm"]}</td><td class="num">{fmt_seconds(r["stpm"])}</td>'
            f'<td class="num">{r["spawn_interval"]} ({fmt_seconds(r["spawn_interval"])})</td>'
            f'<td><code>{esc(coords)}</code></td></tr>'
        )

    # --- story content by room ---
    story_by_room = {}
    for pair in story["pairs"]:
        n = pair["pair_room"]
        story_by_room[n] = (
            '<div class="story-pair">'
            + story_block(
                pair["enter"], f"story-{n}-enter", f"正走进入剧情 · 进入房间 {n}"
            )
            + story_block(
                pair["pass"], f"story-{n}-pass", f"倒走通过剧情 · 通过房间 {n}"
            )
            + "</div>"
        )
    story_by_room[9] += story_block(
        story["turn"], "story-9-turn", "转折剧情 · 房间 9 转身前（无配对）"
    )
    story_by_room[0] = (
        '<div class="story-note">房间 0 是游戏起点，没有“进入”剧情。'
        '离开房间 0（到达 o）时显示的正走剧情就是进入房间 1 的“正走进入剧情”，'
        '已与“倒走通过房间 1”的剧情配对，见房间 1。</div>'
    )

    # --- room cards ---
    room_cards = []
    for r in model:
        lv = r["lv"]
        ph_labels = " ".join(mode_badge(p) for p in r["phases"])
        coords = []
        for k, v in sorted(r["coords"].items()):
            coords.append(f'<span class="coord"><b>{k}</b> ({v["x"]},{v["y"]})</span>')
        phases_desc = "；".join(f'{p["label"]}：{p["desc"]}' for p in r["phases"])
        grid_pre = "\n".join(r["grid"])
        room_cards.append(
            f"""
      <article class="room-card" id="room-{lv}">
        <header class="room-head">
          <h2>房间 {lv}</h2>
          <div class="badges">{ph_labels}</div>
        </header>
        <div class="room-body">
          <div class="grid-col">
            {svg_grid(r)}
            <div class="grid-caption">
              <span><i class="sw wall"></i>墙 x</span>
              <span><i class="sw sw-i"></i>起点 i</span>
              <span><i class="sw sw-o"></i>过关门 o</span>
              <span><i class="sw sw-e"></i>出口 e</span>
            </div>
            <div class="coord-line">{''.join(coords)}</div>
            <div class="png-link">图片版：<a href="rooms/room-{lv:02d}.png">rooms/room-{lv:02d}.png</a></div>
            <div class="png-link">ASCII 点阵地图：<a href="rooms/room-{lv:02d}.txt">rooms/room-{lv:02d}.txt</a></div>
          </div>
          <div class="info-col">
            <div class="facts">
              <div class="fact"><span class="k">方向</span><span class="v">{esc(phases_desc)}</span></div>
              <div class="fact"><span class="k">追逐者 / 过去的自己产生间隔</span><span class="v">{r["spawn_interval"]} 移动帧 ≈ {fmt_seconds(r["spawn_interval"])}</span></div>
              <div class="fact"><span class="k">过关点开门所需时间（stpm）</span><span class="v">{r["stpm"]} 移动帧 ≈ {fmt_seconds(r["stpm"])}</span></div>
              <div class="fact"><span class="k">格子</span><span class="v">{r["width"]}×{r["height"]}，每格 {BDSZ}px，窗口 {r["width"]*BDSZ}×{r["height"]*BDSZ}px</span></div>
            </div>
            <details class="char-grid">
              <summary>字符网格（可直接复制）</summary>
              <pre>{esc(grid_pre)}</pre>
            </details>
          </div>
        </div>
        <div class="room-story">
          {story_by_room[lv]}
        </div>
      </article>"""
        )

    # --- story order links ---
    order_items = []
    pair_rows = []
    for pair in story["pairs"]:
        n = pair["pair_room"]
        pair_rows.append(
            f'<tr><td class="num">{n}</td>'
            f'<td><a href="#story-{n}-enter">正走进入剧情</a><br>'
            f'<span class="muted">进入房间 {n} 前显示；来自房间 {n-1} 的正走过关剧情</span></td>'
            f'<td><a href="#story-{n}-pass">倒走通过剧情</a><br>'
            f'<span class="muted">倒走通过房间 {n} 后显示；来自房间 {n} 的倒走过关剧情</span></td></tr>'
        )
    pair_rows.append(
        '<tr><td class="num">—</td>'
        '<td colspan="2"><a href="#story-9-turn">转折剧情</a>'
        '<br><span class="muted">房间 9 正走过关后、转身进入倒走前显示；无配对</span></td></tr>'
    )

    for item in story["play_order"]:
        color = item["color_hex"]
        if item["role"] == "转折剧情":
            anchor = "story-9-turn"
            label = f'转折 · 房间 {item["source_room"]} 正走过关后（转身）'
        elif item["role"] == "正走进入剧情":
            anchor = f'story-{item["pair_room"]}-enter'
            label = (
                f'正走进入房间 {item["pair_room"]}'
                f'（来自房间 {item["source_room"]} 正走）'
            )
        else:
            anchor = f'story-{item["pair_room"]}-pass'
            label = (
                f'倒走通过房间 {item["pair_room"]}'
                f'（来自房间 {item["source_room"]} 倒走）'
            )
        order_items.append(
            f'<li><a href="#{anchor}"><span class="dot" style="background:{color}"></span>'
            f'{esc(label)}</a>'
            f'<span class="order-color">{color}</span></li>'
        )

    palette_rows = []
    for p in PALETTE:
        if "swatches" in p:
            sw = "".join(
                f'<span class="swatch" style="background:{c}" title="{c}"></span>' for c in p["swatches"]
            )
            swatch_html = f'<div class="swatches">{sw}</div>'
        else:
            swatch_html = f'<span class="swatch big" style="background:{p["hex"]}"></span>'
        palette_rows.append(
            f'<tr><td>{swatch_html}</td><td><b>{esc(p["name"])}</b></td>'
            f'<td><code>{esc(p["hex"])}</code><br><span class="muted">RGB {p["rgb"]}</span></td>'
            f'<td><code>{esc(p["source"])}</code></td><td>{esc(p["usage"])}</td></tr>'
        )

    style = """
:root {
  --ink:#15181c; --muted:#5f6672; --line:#e2e5ea; --bg:#f5f6f8; --card:#ffffff;
  --blue:#0000BF; --yellow:#7F7F00; --red:#FF0000;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin:0; background:var(--bg); color:var(--ink);
  font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans SC", "Segoe UI", sans-serif;
  line-height:1.65;
}
.page { max-width: 1180px; margin: 0 auto; padding: 28px 20px 64px; }
header.hero {
  background:#111418; color:#fff; border-radius:16px; padding:34px 34px 28px;
  box-shadow:0 10px 30px rgba(0,0,0,.16);
}
header.hero h1 { margin:0 0 8px; font-size:34px; letter-spacing:.04em; }
header.hero p { margin:4px 0; color:#c9ced6; }
header.hero .meta { margin-top:14px; font-size:13px; color:#9aa3b0; }
header.hero a { color:#9fc3ff; }
section { margin-top:34px; }
h2.sec { font-size:22px; margin:0 0 14px; padding-left:10px; border-left:5px solid #111418; }
h3 { margin:20px 0 8px; font-size:17px; }
.card {
  background:var(--card); border:1px solid var(--line); border-radius:14px;
  padding:18px 20px; box-shadow:0 2px 8px rgba(20,30,50,.04);
}
.note { background:#fff9e7; border:1px solid #f1dfa6; border-radius:10px; padding:10px 14px; color:#5b4b1f; font-size:14px; }
.muted { color:var(--muted); }
code { font-family: Consolas, "SFMono-Regular", Menlo, monospace; font-size: .92em; background:#f0f2f5; padding:1px 5px; border-radius:4px; }
.chain { display:flex; flex-wrap:wrap; gap:8px; align-items:center; padding:16px; background:#fff; border:1px solid var(--line); border-radius:14px; }
.chain-node { display:inline-block; padding:5px 10px; border-radius:999px; font-size:13px; font-weight:600; border:1px solid; white-space:nowrap; }
.chain-node.f { color:#0000BF; background:#eef0ff; border-color:#c9ceff; }
.chain-node.b { color:#7F7F00; background:#fffbea; border-color:#e8df9c; }
.chain-node.loop { color:#444; background:#f0f0f0; border-color:#ccc; }
.chain-arrow { color:#9aa3b0; font-weight:700; }
table { width:100%; border-collapse:collapse; font-size:14px; background:#fff; }
th, td { border:1px solid var(--line); padding:8px 10px; text-align:left; vertical-align:top; }
th { background:#f0f2f5; font-weight:700; white-space:nowrap; }
td.num { text-align:right; font-variant-numeric: tabular-nums; white-space:nowrap; }
.table-wrap { overflow-x:auto; border-radius:12px; border:1px solid var(--line); }
.table-wrap table { border:0; }
.table-wrap th, .table-wrap td { border-left:0; border-right:0; }
.swatch { display:inline-block; width:22px; height:22px; border-radius:5px; border:1px solid rgba(0,0,0,.2); vertical-align:middle; margin:1px; }
.swatch.big { width:42px; height:42px; }
.swatches { display:flex; flex-wrap:wrap; }
.dot { display:inline-block; width:11px; height:11px; border-radius:50%; margin-right:6px; vertical-align:baseline; }
.flow-note { margin-top:12px; }
.rooms { display:flex; flex-direction:column; gap:22px; }
.room-card { background:#fff; border:1px solid var(--line); border-radius:16px; overflow:hidden; box-shadow:0 3px 12px rgba(20,30,50,.05); }
.room-head { display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:8px; padding:14px 18px; border-bottom:1px solid var(--line); background:#fbfbfc; }
.room-head h2 { margin:0; font-size:20px; }
.room-sub { margin-left:10px; font-size:13px; font-weight:400; color:var(--muted); }
.badges { display:flex; flex-wrap:wrap; gap:6px; }
.badge { font-size:12px; font-weight:700; padding:3px 9px; border-radius:999px; border:1px solid; }
.badge.forward { color:#0000BF; background:#eef0ff; border-color:#c9ceff; }
.badge.backward { color:#7F7F00; background:#fffbea; border-color:#e8df9c; }
.room-body { display:grid; grid-template-columns: 470px minmax(0,1fr); gap:22px; padding:18px; }
.grid-col { min-width:0; }
.grid-svg { width:100%; height:auto; background:#fff; border:1px solid var(--line); border-radius:8px; }
.axis { font-size:9px; fill:#8a909a; font-family:Consolas, "SFMono-Regular", Menlo, monospace; }
.grid-caption { display:flex; flex-wrap:wrap; gap:10px; margin-top:8px; font-size:12px; color:var(--muted); }
.grid-caption .sw { display:inline-block; width:11px; height:11px; border-radius:2px; margin-right:3px; vertical-align:-1px; border:1px solid rgba(0,0,0,.2); }
.sw.wall { background:#808080; } .sw-i { background:#BFBF00; } .sw-o { background:#0000BF; } .sw-e { background:#FF0000; }
.coord-line { margin-top:6px; font-size:13px; color:#333; display:flex; flex-wrap:wrap; gap:12px; }
.coord b { color:#111; }
.png-link { margin-top:4px; font-size:12px; color:var(--muted); }
.facts { display:grid; gap:7px; margin-bottom:12px; }
.fact { display:grid; grid-template-columns: 190px minmax(0,1fr); gap:10px; font-size:14px; padding:6px 0; border-bottom:1px dashed #e8eaee; }
.fact .k { color:var(--muted); }
.room-story { padding: 0 18px 18px; border-top:1px solid var(--line); }
.story-pair { display:grid; grid-template-columns:1fr 1fr; gap:12px; margin:14px 0; }
.story-pair .story { margin:0; }
.story { border-left:4px solid var(--story-color); background:#fafafa; border-radius:0 10px 10px 0; padding:10px 14px; margin:12px 0; }
.story-head { display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:4px; font-size:13px; }
.story-title { font-weight:700; color:var(--story-color); }
.story-color { color:var(--muted); font-family:Consolas, monospace; }
.story-sub { color:var(--muted); font-size:12px; margin-bottom:4px; }
.story-note { background:#f7f8fa; border:1px dashed #cfd5de; border-radius:10px; padding:10px 12px; font-size:13px; color:#4b5260; margin:14px 0; }
.story-lines { margin:4px 0 0; padding-left:26px; }
.story-lines li { margin:2px 0; white-space:pre-wrap; }
.story-lines li.zh { font-family: "SimHei", "黑体", "Microsoft YaHei", sans-serif; color:var(--story-color); font-size:16px; }
.story-lines li.en { font-family: Consolas, "SFMono-Regular", Menlo, monospace; color:var(--story-color); font-size:15px; }
.story-lines li::marker { color:#9aa3b0; }
.char-grid { margin-top:10px; font-size:13px; }
.char-grid pre { font-family: Consolas, monospace; font-size:12px; line-height:1.25; overflow-x:auto; background:#f7f8fa; padding:10px; border-radius:8px; }
.order-list { columns: 2; column-gap: 30px; padding-left:22px; font-size:14px; }
.order-list li { break-inside: avoid; margin:3px 0; }
.order-list a { color:inherit; text-decoration:none; }
.order-list a:hover { text-decoration:underline; }
.order-color { margin-left:8px; font-size:11px; color:var(--muted); font-family:Consolas, monospace; }
.kv { display:grid; grid-template-columns: 200px minmax(0,1fr); gap:4px 18px; font-size:14px; }
.kv dt { color:var(--muted); }
.kv dd { margin:0; }
footer { margin-top:42px; color:var(--muted); font-size:13px; text-align:center; }
@media (max-width: 900px) {
  .room-body { grid-template-columns: 1fr; }
  .story-pair { grid-template-columns: 1fr; }
  .order-list { columns: 1; }
  .fact { grid-template-columns: 1fr; gap:0; }
  .kv { grid-template-columns: 1fr; }
}
"""

    body = f"""
<header class="hero">
  <h1>原点 · 可读游戏流程</h1>
  <p>从原版游戏逆向得到的房间、配色、方向、追逐者间隔、过关点开门时间与剧情文字（新版：剧情按“正走进入 ↔ 倒走通过”配对）。</p>
  <p class="meta">数据来源：<code>game/yuandian.dat</code>、<code>game/yuandian.pas</code>、<code>game/display.pp</code>；生成脚本：<code>tools/build_flow.py</code>。game/ 被 .gitignore 忽略，本报告、CSV 与图片位于仓库根目录及其 rooms/ 子目录；上一版产物保存在 <code>初版/</code>。</p>
</header>

<section>
  <h2 class="sec">一、流程总览</h2>
  <div class="chain">{chain_html}</div>
  <p class="flow-note muted">房间 0 只以“正走（序章）”出现；房间 1–9 先正走、后倒走。倒走房间 1 结束后回到房间 0 正走，形成循环。房间 0 中还画有红色出口 e：在正走状态碰到 e 会直接关闭窗口（结束游戏）。</p>
</section>

<section>
  <h2 class="sec">二、核心参数与时间口径</h2>
  <div class="card">
    <dl class="kv">
      <dt>窗口 / 格子</dt><dd>{GRID_W}×{GRID_H} 格，每格 {BDSZ}px → {GRID_W*BDSZ}×{GRID_H*BDSZ}px 窗口；外圈由程序强制为墙。</dd>
      <dt>帧率</dt><dd>{FRAMERATE} 帧/秒。</dd>
      <dt>“时间”的单位</dt><dd>移动帧：玩家位置发生变化的帧才让 stpn 加 1（站着不动不计时）。下文“秒”按连续移动 60 帧/秒换算。</dd>
      <dt>追逐者 / 过去的自己产生间隔</dt><dd><code>stpstp = $A0</code> = {STP_STP} 移动帧 ≈ {fmt_seconds(STP_STP)}（所有房间相同）。残影位于 stpn−160、stpn−320… 的记录位置；越旧的残影越亮。</dd>
      <dt>过关点开门所需时间</dt><dd>每房间的 <code>stpm</code>；正走时到达 o 且 stpn ≥ stpm 即开门；倒走时目标是回到 i 并吃掉全部过去的自己。</dd>
      <dt>玩家</dt><dd>{PLAYER_W}×{PLAYER_H} 像素，黑色。</dd>
      <dt>计时上限</dt><dd><code>stpmax = $10000</code> = {STP_MAX} 移动帧；到达后重置当前房间。</dd>
      <dt>特殊标记</dt><dd><b>i</b>：正走出生点 / 倒走终点；<b>o</b>：过关点（倒走出生点）；<b>e</b>：仅房间 0 的红色出口，gsit=0 时碰到即结束游戏。</dd>
    </dl>
  </div>
</section>

<section>
  <h2 class="sec">三、游戏配色</h2>
  <div class="note">源码中的颜色是 Windows COLORREF（0x00BBGGRR，BGR 顺序）。基色数组：<code>c = ($010000, $010000, $000101, $00101, $000001)</code>，即 c[0]=c[1]=蓝基色(0,0,1)、c[2]=c[3]=基色(1,1,0)、c[4]=红基色(1,0,0)，再乘以亮度系数。下表已换算为 RGB/十六进制。</div>
  <div class="table-wrap" style="margin-top:12px">
    <table>
      <thead><tr><th>色样</th><th>用途</th><th>颜色</th><th>源码表达式</th><th>说明</th></tr></thead>
      <tbody>{''.join(palette_rows)}</tbody>
    </table>
  </div>
  <p class="muted" style="margin-top:10px">注：gsit=1（正走）时 i 为黄色、o 为蓝色；gsit=2（倒走）时 i 为蓝色、o 为黄色；序章 gsit=0 只画 o 的蓝色进度条和红色 e，不画 i 的进度条。格子图是固定配色的标记示意图（i 黄、o 蓝、e 红、墙灰），不代表每一帧游戏画面。</p>
</section>

<section>
  <h2 class="sec">四、房间参数总表</h2>
  <div class="table-wrap">
    <table>
      <thead><tr><th>房间</th><th>方向</th><th>stpm（移动帧）</th><th>开门时间</th><th>追逐者间隔</th><th>坐标 i / o / e</th></tr></thead>
      <tbody>{''.join(param_rows)}</tbody>
    </table>
  </div>
  <p class="muted" style="margin-top:8px">“开门时间”按连续移动、60 帧/秒换算；“追逐者间隔”对每个房间都相同（160 移动帧）。</p>
</section>

<section>
  <h2 class="sec">五、剧情配对（正走进入 ↔ 倒走通过）</h2>
  <div class="note">
    每次过关后淡入并等待按键的过场文字共 4 行：第 1–2 行为黑体中文，第 3–4 行为 Consolas 英文，字号 <code>14×28</code>。<br>
    正走 / 序章文字颜色：<span style="color:#0000BF;font-weight:700">#0000BF</span>（<code>$BF*c[1]</code>）；倒走文字颜色：<span style="color:#7F7F00;font-weight:700">#7F7F00</span>（<code>$7F*c[2]</code>）。<br>
    配对规则：<b>配对 N（房间 N，N=1..9）</b> = 「正走进入房间 N 时显示的剧情（来自房间 N-1 的正走过关）」+「倒走通过房间 N 时显示的剧情（来自房间 N 的倒走过关）」。<br>
    房间 9 正走过关后是单独的<b>转折剧情</b>（房间 9 转身前），无配对。房间 0 是起点，本身没有进入剧情；它的正走过关剧情就是进入房间 1 的正走进入剧情。
  </div>
  <h3>配对总览</h3>
  <div class="table-wrap">
    <table>
      <thead><tr><th>配对 / 房间</th><th>正走进入剧情</th><th>倒走通过剧情</th></tr></thead>
      <tbody>{''.join(pair_rows)}</tbody>
    </table>
  </div>
  <h3>按实际显示顺序</h3>
  <div class="card">
    <ol class="order-list">{''.join(order_items)}</ol>
  </div>
</section>

<section>
  <h2 class="sec">六、每个房间</h2>
  <div class="rooms">{''.join(room_cards)}</div>
</section>

<section>
  <h2 class="sec">七、数据与复现</h2>
  <div class="card">
    <dl class="kv">
      <dt>原始数据</dt><dd><code>game/yuandian.dat</code>（GBK 文本，{parsed["source_lines"]} 行）：首行房间号上限 {parsed["bdln"]}，第二行 {parsed["bdw"]} {parsed["bdh"]}；随后 40 行正走剧情、36 行倒走剧情；之后每个房间 1 行 stpm + 32 行 32 列地图。</dd>
      <dt>边界修正</dt><dd>数据中房间 0 的第 22 行第 31 列是 <code>.</code>，但 <code>initbd()</code> 会把最外圈强制设为墙，所以本报告/CSV/图片都按墙处理。</dd>
      <dt>网格字符</dt><dd><code>x</code> 墙、<code>.</code> 地板、<code>i</code> 起点、<code>o</code> 过关门、<code>e</code> 出口。</dd>
      <dt>剧情配对</dt><dd><code>story.csv</code> 同时给出 <code>play_order</code>（实际显示顺序）、<code>pair_room</code>（配对房间）、<code>role</code>（正走进入剧情 / 倒走通过剧情 / 转折剧情）与 <code>source_room</code>（原始数据所属房间）。</dd>
      <dt>附带文件</dt><dd><code>rooms/room-00.png</code> … <code>room-09.png</code>（640×640 图片）、<code>rooms/room-00.txt</code> … <code>room-09.txt</code>（32×32 ASCII 点阵地图）、<code>rooms.csv</code>（每格一行）、<code>rooms_summary.csv</code>（房间摘要）、<code>story.csv</code>（剧情、配对与颜色）、<code>flow.json</code>（全部数据的 JSON）、<code>FLOW.md</code>（文字版）。上一版产物在 <code>初版/</code>。</dd>
      <dt>重新生成</dt><dd>在仓库根目录执行 <code>python tools/build_flow.py</code>（需要本地存在被忽略的 <code>game/yuandian.dat</code>）。</dd>
    </dl>
  </div>
</section>

<footer>原点（Yuandian）逆向流程 · 本报告由源码与数据直接生成</footer>
"""
    return (
        "<!DOCTYPE html>\n<html lang=\"zh-CN\">\n<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>原点 · 可读游戏流程</title>\n"
        f"<style>{style}</style>\n</head>\n<body>\n<div class=\"page\">\n{body}\n</div>\n</body>\n</html>\n"
    )


def build_markdown(model, story):
    lines = []
    a = lines.append
    a("# 原点 · 可读游戏流程（文字版）")
    a("")
    a("> 数据来源：`game/yuandian.dat`、`game/yuandian.pas`、`game/display.pp`。完整可视化报告见 [flow.html](flow.html)；图片在 `rooms/`，数据表见 `rooms.csv`、`story.csv`、`flow.json`。新版剧情按“正走进入 ↔ 倒走通过”配对；上一版产物保存在 `初版/`。")
    a("")
    a("## 流程总览")
    a("")
    a("- 房间 0：正走（序章）→ 房间 1–9 依次正走 → 房间 9–1 依次倒走 → 回到房间 0 正走（循环）。")
    a("- 房间 0 的正走状态碰到红色出口 `e` 会直接关闭窗口（结束游戏）。")
    a("- 房间 1–9 每个房间都经历一次正走（躲避追逐者）和一次倒走（吃掉追逐者）。")
    a("")
    a("## 时间口径与全局参数")
    a("")
    a(f"- 帧率：{FRAMERATE} fps；1 个“移动帧”＝玩家位置发生变化的 1 帧；站着不动不计时。")
    a(f"- 格子：{GRID_W}×{GRID_H}，每格 {BDSZ}px（窗口 {GRID_W*BDSZ}×{GRID_H*BDSZ}px）。")
    a(f"- 追逐者 / 过去的自己产生间隔：{STP_STP} 移动帧 ≈ {fmt_seconds(STP_STP)}（所有房间相同）。")
    a("- 过关点开门所需时间：见每房间的 `stpm`；正走时到达 o 且 stpn ≥ stpm 即开门。")
    a("- 玩家：16×36 黑色矩形。")
    a("")
    a("## 配色")
    a("")
    a("| 用途 | 颜色 | 说明 |")
    a("|---|---|---|")
    for p in PALETTE:
        a(f"| {p['name']} | `{p['hex']}` | {p['usage']} |")
    a("")
    a("> 正走/序章文字 `#0000BF`；倒走文字 `#7F7F00`。gsit=1 时 i 黄、o 蓝；gsit=2 时 i 蓝、o 黄；序章 gsit=0 不画 i 的进度条（只画 o 蓝、e 红）。格子图是固定配色的标记示意图（i 黄、o 蓝、e 红、墙灰）。")
    a("")
    a("## 房间参数总表")
    a("")
    a("| 房间 | 方向 | stpm（移动帧） | 开门时间 | 追逐者间隔 | i | o | e |")
    a("|---|---|---:|---:|---:|---|---|---|")
    for r in model:
        direction = "；".join(p["label"] for p in r["phases"])
        def c(ch):
            v = r["coords"].get(ch)
            return f"({v['x']},{v['y']})" if v else "—"
        a(
            f"| {r['lv']} | {direction} | {r['stpm']} | {fmt_seconds(r['stpm'])} | "
            f"{r['spawn_interval']} ({fmt_seconds(r['spawn_interval'])}) | {c('i')} | {c('o')} | {c('e')} |"
        )
    a("")
    a("## 剧情配对（正走进入 ↔ 倒走通过）")
    a("")
    a("配对规则：**配对 N（房间 N，N=1..9）** = 「正走进入房间 N 时显示的剧情（来自房间 N-1 的正走过关）」+「倒走通过房间 N 时显示的剧情（来自房间 N 的倒走过关）」。房间 9 正走过关后的剧情是单独的转折剧情；房间 0 是起点，没有进入剧情，它的正走过关剧情就是进入房间 1 的进入剧情。")
    a("")
    a("| 配对 / 房间 | 正走进入剧情 | 倒走通过剧情 |")
    a("|---|---|---|")
    for pair in story["pairs"]:
        n = pair["pair_room"]
        e = pair["enter"]
        p = pair["pass"]
        a(
            f"| {n} | {e['role']}（来自房间 {e['source_room']} 正走） | "
            f"{p['role']}（来自房间 {p['source_room']} 倒走） |"
        )
    t = story["turn"]
    a(f"| — | {t['role']}（来自房间 {t['source_room']} 正走，转身前） | — |")
    a("")
    a("按实际显示顺序：")
    a("")
    for idx, item in enumerate(story["play_order"], start=1):
        if item["role"] == "转折剧情":
            label = f"转折剧情（房间 {item['source_room']} 正走过关后、转身前）"
        elif item["role"] == "正走进入剧情":
            label = (
                f"正走进入房间 {item['pair_room']}"
                f"（来自房间 {item['source_room']} 正走）"
            )
        else:
            label = (
                f"倒走通过房间 {item['pair_room']}"
                f"（来自房间 {item['source_room']} 倒走）"
            )
        a(f"{idx}. {label}（颜色 `{item['color_hex']}`）")
    a("")
    pairs_by_room = {pair["pair_room"]: pair for pair in story["pairs"]}

    def add_texts(item):
        for i, text in enumerate(item["texts"], start=1):
            a(f"{i}. {text}")

    for r in model:
        a(f"## 房间 {r['lv']}")
        a("")
        a(f"![房间 {r['lv']} 格子图](rooms/room-{r['lv']:02d}.png)")
        a("")
        a(f"ASCII 点阵地图：[rooms/room-{r['lv']:02d}.txt](rooms/room-{r['lv']:02d}.txt)")
        a("")
        a("```text")
        for row in r["grid"]:
            a(row)
        a("```")
        a("")
        a(f"- 方向：{'；'.join(p['label'] + '（' + p['desc'] + '）' for p in r['phases'])}")
        a(f"- 追逐者 / 过去的自己产生间隔：{r['spawn_interval']} 移动帧 ≈ {fmt_seconds(r['spawn_interval'])}")
        a(f"- 过关点开门所需时间（stpm）：{r['stpm']} 移动帧 ≈ {fmt_seconds(r['stpm'])}")
        a(f"- 坐标：{', '.join(f'{k}({v['x']},{v['y']})' for k, v in sorted(r['coords'].items()))}")
        a("")
        if r["lv"] == 0:
            a("**剧情**：房间 0 是游戏起点，没有“进入”剧情。离开房间 0（到达 o）时显示的正走剧情就是进入房间 1 的进入剧情，已在房间 1 配对展示。")
            a("")
        else:
            pair = pairs_by_room[r["lv"]]
            e = pair["enter"]
            p = pair["pass"]
            a(f"### 正走进入剧情（进入房间 {r['lv']}；来源：房间 {e['source_room']} 正走；颜色 `{e['color_hex']}`）")
            a("")
            add_texts(e)
            a("")
            a(f"### 倒走通过剧情（通过房间 {r['lv']}；来源：房间 {p['source_room']} 倒走；颜色 `{p['color_hex']}`）")
            a("")
            add_texts(p)
            a("")
        if r["lv"] == 9:
            t = story["turn"]
            a(f"### 转折剧情（房间 9 正走过关后、转身前；无配对；颜色 `{t['color_hex']}`）")
            a("")
            add_texts(t)
            a("")
    return "\n".join(lines) + "\n"


def main():
    if not DAT.exists():
        print(f"ERROR: {DAT} not found", file=sys.stderr)
        return 1
    parsed = parse_dat(DAT)
    model = build_model(parsed)
    story = build_story(parsed)

    # JSON
    out_json = {
        "version": "剧情配对版（正走进入 ↔ 倒走通过）；上一版在 初版/",
        "source": {
            "dat": "game/yuandian.dat",
            "encoding": "GBK",
            "lines": parsed["source_lines"],
            "program": "game/yuandian.pas",
            "display_unit": "game/display.pp",
        },
        "constants": {
            "framerate": FRAMERATE,
            "bdsz": BDSZ,
            "grid_width": parsed["bdw"],
            "grid_height": parsed["bdh"],
            "stpstp": STP_STP,
            "stpstp_seconds": STP_STP / FRAMERATE,
            "stpmax": STP_MAX,
            "player_width": PLAYER_W,
            "player_height": PLAYER_H,
            "color_array_bgr": ["$010000", "$010000", "$000101", "$00101", "$000001"],
        },
        "palette": PALETTE,
        "flow": {
            "forward_rooms": list(range(10)),
            "backward_rooms": list(range(9, 0, -1)),
            "loop": "back to room 0 forward",
            "escape": "room 0 marker e closes the window in gsit=0",
        },
        "story": story,
        "rooms": model,
    }
    (ROOT / "flow.json").write_text(
        json.dumps(out_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # rooms.csv (long format)
    with (ROOT / "rooms.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["room", "row", "col", "cell", "meaning"])
        for r in model:
            for y, row in enumerate(r["grid"]):
                for x, ch in enumerate(row):
                    w.writerow([r["lv"], y, x, ch, MEANING.get(ch, "")])

    # rooms_summary.csv
    with (ROOT / "rooms_summary.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "room",
                "phases",
                "stpm_frames",
                "stpm_seconds",
                "spawn_interval_frames",
                "spawn_interval_seconds",
                "i_x",
                "i_y",
                "o_x",
                "o_y",
                "e_x",
                "e_y",
            ]
        )
        for r in model:
            def coord(ch, axis):
                v = r["coords"].get(ch)
                return v[axis] if v else ""

            w.writerow(
                [
                    r["lv"],
                    ";".join(p["label"] for p in r["phases"]),
                    r["stpm"],
                    f"{r['stpm'] / FRAMERATE:.3f}",
                    r["spawn_interval"],
                    f"{r['spawn_interval'] / FRAMERATE:.3f}",
                    coord("i", "x"),
                    coord("i", "y"),
                    coord("o", "x"),
                    coord("o", "y"),
                    coord("e", "x"),
                    coord("e", "y"),
                ]
            )

    # story.csv
    with (ROOT / "story.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "play_order",
                "pair_room",
                "role",
                "source_room",
                "source_phase",
                "line",
                "text",
                "color_hex",
                "font",
                "display_window",
            ]
        )
        for order_no, item in enumerate(story["play_order"], start=1):
            for i, text in enumerate(item["texts"], start=1):
                font = "黑体 14×28" if i <= 2 else "Consolas 14×28"
                w.writerow(
                    [
                        order_no,
                        item["pair_room"] if item["pair_room"] is not None else "",
                        item["role"],
                        item["source_room"],
                        item["source_phase"],
                        i,
                        text,
                        item["color_hex"],
                        font,
                        item["display_window"],
                    ]
                )

    # PNGs
    rooms_dir = ROOT / "rooms"
    rooms_dir.mkdir(exist_ok=True)
    for r in model:
        make_room_png(r, rooms_dir / f"room-{r['lv']:02d}.png")
        (rooms_dir / f"room-{r['lv']:02d}.txt").write_text(
            "\n".join(r["grid"]) + "\n", encoding="utf-8", newline="\n"
        )

    # HTML + Markdown
    (ROOT / "flow.html").write_text(build_html(model, story, parsed), encoding="utf-8")
    (ROOT / "FLOW.md").write_text(build_markdown(model, story), encoding="utf-8")

    print("OK")
    print(f"rooms: {len(model)}")
    print(f"grid: {parsed['bdw']}x{parsed['bdh']}, dat lines: {parsed['source_lines']}")
    for r in model:
        print(
            f"room {r['lv']}: stpm={r['stpm']} coords={ {k: (v['x'], v['y']) for k, v in r['coords'].items()} }"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
