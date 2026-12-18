# 原点 · 可读游戏流程（文字版）

> 数据来源：`game/yuandian.dat`、`game/yuandian.pas`、`game/display.pp`。完整可视化报告见 [flow.html](flow.html)；图片在 `rooms/`，数据表见 `rooms.csv`、`story.csv`、`flow.json`。新版剧情按“正走进入 ↔ 倒走通过”配对；上一版产物保存在 `初版/`。

## 流程总览

- 房间 0：正走（序章）→ 房间 1–9 依次正走 → 房间 9–1 依次倒走 → 回到房间 0 正走（循环）。
- 房间 0 的正走状态碰到红色出口 `e` 会直接关闭窗口（结束游戏）。
- 房间 1–9 每个房间都经历一次正走（躲避追逐者）和一次倒走（吃掉追逐者）。

## 时间口径与全局参数

- 帧率：60 fps；1 个“移动帧”＝玩家位置发生变化的 1 帧；站着不动不计时。
- 格子：32×32，每格 20px（窗口 640×640px）。
- 追逐者 / 过去的自己产生间隔：160 移动帧 ≈ 2.667 s（所有房间相同）。
- 过关点开门所需时间：见每房间的 `stpm`；正走时到达 o 且 stpn ≥ stpm 即开门。
- 玩家：16×36 黑色矩形。

## 配色

| 用途 | 颜色 | 说明 |
|---|---|---|
| 背景 / 地板 | `#FFFFFF` | 房间地板与过场遮罩底色 |
| 墙 | `#808080` | 网格值 x；20×20 像素一格；外圈由程序强制为墙 |
| 玩家 | `#000000` | 16×36 像素的黑色矩形 |
| 过去的自己（正走） | `#404000 → #7F7F00` | 每 160 移动帧一个残影；越旧越亮，亮度从 0x40 到 0x7F |
| 过去的自己（倒走） | `#000040 → #00007F` | 每 160 移动帧一个残影；越旧越亮，亮度从 0x40 到 0x7F |
| 起点 i 的生成进度条（正走） | `#7F7F00` | gsit=1 时在 i 处，随 160 帧周期伸缩的黄色条（满值约 #7F7F00） |
| 起点 i 的生成进度条（倒走） | `#00007F` | gsit=2 时在 i 处，随 160 帧周期伸缩的蓝色条 |
| 过关门 o 的开门进度条（正走 / 序章） | `#0000BF` | 高度 = min(36, (stpn+1)/stpm*36)，随时间充满 |
| 过关门 o 的开门进度条（倒走） | `#BFBF00` | gsit=2 时 o 处的黄色进度条 |
| 出口 e | `#FF0000` | 仅房间 0 存在；gsit=0 时碰到即 closewin()（结束游戏） |
| 剧情文字（正走 / 序章） | `#0000BF` | gsit<2 时显示 stext[room,1,1..4] |
| 剧情文字（倒走） | `#7F7F00` | gsit=2 时显示 stext[room,2,1..4] |

> 正走/序章文字 `#0000BF`；倒走文字 `#7F7F00`。gsit=1 时 i 黄、o 蓝；gsit=2 时 i 蓝、o 黄；序章 gsit=0 不画 i 的进度条（只画 o 蓝、e 红）。格子图是固定配色的标记示意图（i 黄、o 蓝、e 红、墙灰）。

## 房间参数总表

| 房间 | 方向 | stpm（移动帧） | 开门时间 | 追逐者间隔 | i | o | e |
|---|---|---:|---:|---:|---|---|---|
| 0 | 正走（序章） | 1 | 0.017 s | 160 (2.667 s) | (3,29) | (28,23) | (3,6) |
| 1 | 正走（躲避）；倒走（吃掉） | 200 | 3.333 s | 160 (2.667 s) | (3,17) | (28,17) | — |
| 2 | 正走（躲避）；倒走（吃掉） | 400 | 6.667 s | 160 (2.667 s) | (28,23) | (8,18) | — |
| 3 | 正走（躲避）；倒走（吃掉） | 800 | 13.333 s | 160 (2.667 s) | (3,26) | (22,8) | — |
| 4 | 正走（躲避）；倒走（吃掉） | 600 | 10.000 s | 160 (2.667 s) | (3,28) | (28,6) | — |
| 5 | 正走（躲避）；倒走（吃掉） | 800 | 13.333 s | 160 (2.667 s) | (8,6) | (23,6) | — |
| 6 | 正走（躲避）；倒走（吃掉） | 800 | 13.333 s | 160 (2.667 s) | (25,25) | (9,9) | — |
| 7 | 正走（躲避）；倒走（吃掉） | 1200 | 20.000 s | 160 (2.667 s) | (2,29) | (29,2) | — |
| 8 | 正走（躲避）；倒走（吃掉） | 1400 | 23.333 s | 160 (2.667 s) | (28,5) | (28,23) | — |
| 9 | 正走（躲避）；倒走（吃掉） | 2000 | 33.333 s | 160 (2.667 s) | (4,18) | (2,18) | — |

## 剧情配对（正走进入 ↔ 倒走通过）

配对规则：**配对 N（房间 N，N=1..9）** = 「正走进入房间 N 时显示的剧情（来自房间 N-1 的正走过关）」+「倒走通过房间 N 时显示的剧情（来自房间 N 的倒走过关）」。房间 9 正走过关后的剧情是单独的转折剧情；房间 0 是起点，没有进入剧情，它的正走过关剧情就是进入房间 1 的进入剧情。

| 配对 / 房间 | 正走进入剧情 | 倒走通过剧情 |
|---|---|---|
| 1 | 正走进入剧情（来自房间 0 正走） | 倒走通过剧情（来自房间 1 倒走） |
| 2 | 正走进入剧情（来自房间 1 正走） | 倒走通过剧情（来自房间 2 倒走） |
| 3 | 正走进入剧情（来自房间 2 正走） | 倒走通过剧情（来自房间 3 倒走） |
| 4 | 正走进入剧情（来自房间 3 正走） | 倒走通过剧情（来自房间 4 倒走） |
| 5 | 正走进入剧情（来自房间 4 正走） | 倒走通过剧情（来自房间 5 倒走） |
| 6 | 正走进入剧情（来自房间 5 正走） | 倒走通过剧情（来自房间 6 倒走） |
| 7 | 正走进入剧情（来自房间 6 正走） | 倒走通过剧情（来自房间 7 倒走） |
| 8 | 正走进入剧情（来自房间 7 正走） | 倒走通过剧情（来自房间 8 倒走） |
| 9 | 正走进入剧情（来自房间 8 正走） | 倒走通过剧情（来自房间 9 倒走） |
| — | 转折剧情（来自房间 9 正走，转身前） | — |

按实际显示顺序：

1. 正走进入房间 1（来自房间 0 正走）（颜色 `#0000BF`）
2. 正走进入房间 2（来自房间 1 正走）（颜色 `#0000BF`）
3. 正走进入房间 3（来自房间 2 正走）（颜色 `#0000BF`）
4. 正走进入房间 4（来自房间 3 正走）（颜色 `#0000BF`）
5. 正走进入房间 5（来自房间 4 正走）（颜色 `#0000BF`）
6. 正走进入房间 6（来自房间 5 正走）（颜色 `#0000BF`）
7. 正走进入房间 7（来自房间 6 正走）（颜色 `#0000BF`）
8. 正走进入房间 8（来自房间 7 正走）（颜色 `#0000BF`）
9. 正走进入房间 9（来自房间 8 正走）（颜色 `#0000BF`）
10. 转折剧情（房间 9 正走过关后、转身前）（颜色 `#0000BF`）
11. 倒走通过房间 9（来自房间 9 倒走）（颜色 `#7F7F00`）
12. 倒走通过房间 8（来自房间 8 倒走）（颜色 `#7F7F00`）
13. 倒走通过房间 7（来自房间 7 倒走）（颜色 `#7F7F00`）
14. 倒走通过房间 6（来自房间 6 倒走）（颜色 `#7F7F00`）
15. 倒走通过房间 5（来自房间 5 倒走）（颜色 `#7F7F00`）
16. 倒走通过房间 4（来自房间 4 倒走）（颜色 `#7F7F00`）
17. 倒走通过房间 3（来自房间 3 倒走）（颜色 `#7F7F00`）
18. 倒走通过房间 2（来自房间 2 倒走）（颜色 `#7F7F00`）
19. 倒走通过房间 1（来自房间 1 倒走）（颜色 `#7F7F00`）

## 房间 0

![房间 0 格子图](rooms/room-00.png)

ASCII 点阵地图：[rooms/room-00.txt](rooms/room-00.txt)

```text
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
x..............................x
x..............................x
x..............................x
x..............................x
x..e...........................x
xxxxxxxxxxxxxxxxxxxxxx.........x
xxxxxxxxxxxxxxxxxxxxxxx........x
xxxxxxxxxxxxxxxxxxxxxxxx.......x
xxxxxxxxxxxxxxxxxxxxxxxxx......x
xxxxxxxxxxxxxxxxxxxxxxxxxx.....x
xxxxxxxxxxxxxxxxxxxxxxxxxx.....x
xxxxxxxxxxxxxxxxxxxxxxxxxx.....x
xxxxxxxxxxxxxxxxxxxxxxxxxx.....x
xxxxxxxxxxxxxxxxxxxxxxxxxx.....x
xxxxxxxxxxxxxxxxxxxxxxxxxx.....x
xxxxxxxxxxxxxxxxxxxxxxxxxx.....x
xxxxxxxxxxxxxxxxxxxxxxxxx......x
x..............................x
x..............................x
x..............................x
x..............................x
x...........................o..x
x......................xxxxxxxxx
x.....................xxxxxxxxxx
x....................xxxxxxxxxxx
x............xxxxxxxxxxxxxxxxxxx
x...........xxxxxxxxxxxxxxxxxxxx
x..i.......xxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

- 方向：正走（序章）（正走；此时过去的自己只显示、不触发碰撞）
- 追逐者 / 过去的自己产生间隔：160 移动帧 ≈ 2.667 s
- 过关点开门所需时间（stpm）：1 移动帧 ≈ 0.017 s
- 坐标：e(3,6), i(3,29), o(28,23)

**剧情**：房间 0 是游戏起点，没有“进入”剧情。离开房间 0（到达 o）时显示的正走剧情就是进入房间 1 的进入剧情，已在房间 1 配对展示。

## 房间 1

![房间 1 格子图](rooms/room-01.png)

ASCII 点阵地图：[rooms/room-01.txt](rooms/room-01.txt)

```text
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
x..............................x
x..............................x
x..............................x
x..i........................o..x
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

- 方向：正走（躲避）（躲避“追逐者”（过去的自己））；倒走（吃掉）（吃掉“追逐者”（过去的自己））
- 追逐者 / 过去的自己产生间隔：160 移动帧 ≈ 2.667 s
- 过关点开门所需时间（stpm）：200 移动帧 ≈ 3.333 s
- 坐标：i(3,17), o(28,17)

### 正走进入剧情（进入房间 1；来源：房间 0 正走；颜色 `#0000BF`）

1. 如果说
2. 人始终无法摆脱自己的过去
3. when people say
4. you can't escape your past

### 倒走通过剧情（通过房间 1；来源：房间 1 倒走；颜色 `#7F7F00`）

1. 人们说始终无法摆脱自己的过去
2. 那，只是无稽之谈
3. when someone says you cannot escape your past
4. I beg to differ

## 房间 2

![房间 2 格子图](rooms/room-02.png)

ASCII 点阵地图：[rooms/room-02.txt](rooms/room-02.txt)

```text
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
x..............................x
x.......x......................x
x.......xx.....................x
x.......xxx....................x
x.......xxxx...................x
x.......x......................x
x.......x......................x
x.......x......................x
x.......x......................x
x..............................x
x.......o......................x
x......xxx.....................x
x.....xxxxx....................x
x....xxxxxxx...................x
x...xxxxxxxxx..................x
x..xxxxxxxxxxx..............i..x
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

- 方向：正走（躲避）（躲避“追逐者”（过去的自己））；倒走（吃掉）（吃掉“追逐者”（过去的自己））
- 追逐者 / 过去的自己产生间隔：160 移动帧 ≈ 2.667 s
- 过关点开门所需时间（stpm）：400 移动帧 ≈ 6.667 s
- 坐标：i(28,23), o(8,18)

### 正走进入剧情（进入房间 2；来源：房间 1 正走；颜色 `#0000BF`）

1. 不断向前奔跑
2. 眼前的目标，我已然看到了
3. keeps running forward
4. i see the goal before me

### 倒走通过剧情（通过房间 2；来源：房间 2 倒走；颜色 `#7F7F00`）

1. 继续
2. 不断向前奔跑
3. and
4. keeps running forward

## 房间 3

![房间 3 格子图](rooms/room-03.png)

ASCII 点阵地图：[rooms/room-03.txt](rooms/room-03.txt)

```text
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxx...............x
xxxxxxxxxxxxxxx................x
xxxxxxxxxxxxxx.................x
xxxxxxxxxxxxx.........o........x
xxxxxxxxxxxx......xxxxxx......xx
xxxxxxxxxxx......xxxxxx......xxx
xxxxxxxxxx......xxxxxx......xxxx
xxxxxxxxx......xxxxxx......xxxxx
xxxxxxxx......xxxxxx......xxxxxx
xxxxxxx......xxxxxx......xxxxxxx
xxxxxx......xxxxxx......xxxxxxxx
xxxxx......xxxxxx......xxxxxxxxx
xxxx......xxxxxx......xxxxxxxxxx
xxx......xxxxxx......xxxxxxxxxxx
xx......xxxxxx......xxxxxxxxxxxx
x......xxxxxx......xxxxxxxxxxxxx
x.....xxxxxx......xxxxxxxxxxxxxx
x....xxxxxx......xxxxxxxxxxxxxxx
x...............xxxxxxxxxxxxxxxx
x..............xxxxxxxxxxxxxxxxx
x.............xxxxxxxxxxxxxxxxxx
x..i.........xxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

- 方向：正走（躲避）（躲避“追逐者”（过去的自己））；倒走（吃掉）（吃掉“追逐者”（过去的自己））
- 追逐者 / 过去的自己产生间隔：160 移动帧 ≈ 2.667 s
- 过关点开门所需时间（stpm）：800 移动帧 ≈ 13.333 s
- 坐标：i(3,26), o(22,8)

### 正走进入剧情（进入房间 3；来源：房间 2 正走；颜色 `#0000BF`）

1. 回头向后看
2. 会让自己因过去的自己而伤感
3. turning back now
4. will not solve anything

### 倒走通过剧情（通过房间 3；来源：房间 3 倒走；颜色 `#7F7F00`）

1. 回头向后看
2. 眼前的目标，我已然看到了
3. turning back now,
4. i see the goal before me

## 房间 4

![房间 4 格子图](rooms/room-04.png)

ASCII 点阵地图：[rooms/room-04.txt](rooms/room-04.txt)

```text
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xx............................xx
x..............................x
x..............................x
x...........................o.xx
x.....xxxxxxxxxxxxxxxxxxxxxxxxxx
x....xxxxxxxxxxxxxxxxxxxxxxxxxxx
x....xxxxxxxxxxxxxxxxxxxxxxxxxxx
x....xxxxxxxxxxxxxxxxxxxxxxxxxxx
x....xxxxxxxxxxxxxxxxxxxxxxxxxxx
x....xxxxxxxxxxxxxxxxxxxxxxxxxxx
x.....xxxxxxxxxxxxxxxxxxxxxxxxxx
x.............................xx
x..............................x
x..............................x
xx.............................x
xxxxxxxxxxxxxxxxxxxxxxxxxx.....x
xxxxxxxxxxxxxxxxxxxxxxxxxxx....x
xxxxxxxxxxxxxxxxxxxxxxxxxxx....x
xxxxxxxxxxxxxxxxxxxxxxxxxxx....x
xxxxxxxxxxxxxxxxxxxxxxxxxxx....x
xxxxxxxxxxxxxxxxxxxxxxxxxxx....x
xxxxxxxxxxxxxxxxxxxxxxxxxx.....x
xx.............................x
x..............................x
x..............................x
xx.i..........................xx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

- 方向：正走（躲避）（躲避“追逐者”（过去的自己））；倒走（吃掉）（吃掉“追逐者”（过去的自己））
- 追逐者 / 过去的自己产生间隔：160 移动帧 ≈ 2.667 s
- 过关点开门所需时间（stpm）：600 移动帧 ≈ 10.000 s
- 坐标：i(3,28), o(28,6)

### 正走进入剧情（进入房间 4；来源：房间 3 正走；颜色 `#0000BF`）

1. 在无尽的轮回中前行
2. 我避免自己再次犯下曾经的过错
3. leading me away from myself in circle
4. avoiding mistakes

### 倒走通过剧情（通过房间 4；来源：房间 4 倒走；颜色 `#7F7F00`）

1. 在无尽的轮回中前行
2. 会让自己因过去的自己而伤感
3. leading me away from myself in circle
4. will not solve anything

## 房间 5

![房间 5 格子图](rooms/room-05.png)

ASCII 点阵地图：[rooms/room-05.txt](rooms/room-05.txt)

```text
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xx......xxxxxxxxxxxxxxxx......xx
xx.......xxxxxxxxxxxxxx.......xx
xxx..........................xxx
xxx..........................xxx
xxxx....i..............o....xxxx
xxxx....x..............x....xxxx
xxxxx...x..............x...xxxxx
xxxxx...x..............x...xxxxx
xxxxxx..x..............x..xxxxxx
xxxxxx..xx............xx..xxxxxx
xxxxxx..xx............xx..xxxxxx
xxxxxx..xxx..........xxx..xxxxxx
xxxxxx..xxxxx......xxxxx..xxxxxx
xxxxxx..xxxxxxx..xxxxxxx..xxxxxx
xxxxxx..xxxxxxx..xxxxxxx..xxxxxx
xxxxxx..xxxxx......xxxxx..xxxxxx
xxxxxx..xxx..........xxx..xxxxxx
xxxxxx..xx............xx..xxxxxx
xxxxxx..xx............xx..xxxxxx
xxxxxx..x..............x..xxxxxx
xxxxx...x..............x...xxxxx
xxxxx...x..............x...xxxxx
xxxx....x..............x....xxxx
xxxx........................xxxx
xxx..........................xxx
xxx..........................xxx
xx.......xxxxxxxxxxxxxx......xxx
xx......xxxxxxxxxxxxxxxx.....xxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

- 方向：正走（躲避）（躲避“追逐者”（过去的自己））；倒走（吃掉）（吃掉“追逐者”（过去的自己））
- 追逐者 / 过去的自己产生间隔：160 移动帧 ≈ 2.667 s
- 过关点开门所需时间（stpm）：800 移动帧 ≈ 13.333 s
- 坐标：i(8,6), o(23,6)

### 正走进入剧情（进入房间 5；来源：房间 4 正走；颜色 `#0000BF`）

1. 我记得过去的一切
2. 我知道时间，时间是可怕的敌人
3. time is the enemy
4. i remember all too well

### 倒走通过剧情（通过房间 5；来源：房间 5 倒走；颜色 `#7F7F00`）

1. 我记得过去的一切
2. 我避免自己再次犯下曾经的过错
3. avoiding mistakes
4. i remember all too well

## 房间 6

![房间 6 格子图](rooms/room-06.png)

ASCII 点阵地图：[rooms/room-06.txt](rooms/room-06.txt)

```text
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxx.........xxxxxx.........xxxx
xxx...........xxxx...........xxx
xx.............xx.............xx
x........o.....................x
x.....xxxxxxx......xxxxxxx.....x
x....xxxxxxxxx....xxxxxxxxx....x
x....xxxxxxxxx....xxxxxxxxx....x
x....xxxxxxxxx....xxxxxxxxx....x
x....xxxxxxxxx....xxxxxxxxx....x
x....xxxxxxxxx....xxxxxxxxx....x
x....xxxxxxxxx....xxxxxxxxx....x
x....xxxxxxxxx....xxxxxxxxx....x
x....xxxxxxxxx....xxxxxxxxx....x
x....xxxxxxxxx....xxxxxxxxx....x
x....xxxxxxxxx....xxxxxxxxx....x
x.....xxxxxxx......xxxxxxx.....x
x..............................x
xx.............xx.............xx
xxx...........xxxx...........xxx
xxxx.........xxxxxx......i..xxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

- 方向：正走（躲避）（躲避“追逐者”（过去的自己））；倒走（吃掉）（吃掉“追逐者”（过去的自己））
- 追逐者 / 过去的自己产生间隔：160 移动帧 ≈ 2.667 s
- 过关点开门所需时间（stpm）：800 移动帧 ≈ 13.333 s
- 坐标：i(25,25), o(9,9)

### 正走进入剧情（进入房间 6；来源：房间 5 正走；颜色 `#0000BF`）

1. 命运决定了我是谁
2. 它们是我不可分离的一部分
3. i know now that
4. fortune are part of who i am

### 倒走通过剧情（通过房间 6；来源：房间 6 倒走；颜色 `#7F7F00`）

1. 命运决定了我是谁
2. 因为我知道时间，时间是可怕的敌人
3. i know now that fortune
4. time is the enemy

## 房间 7

![房间 7 格子图](rooms/room-07.png)

ASCII 点阵地图：[rooms/room-07.txt](rooms/room-07.txt)

```text
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxx..........x
xxxxxxxxxxxxxxxxx............o.x
xxxxxxxxxxxxx................xxx
xxxxxxxxx................x.....x
xxxxx................x.........x
x................x.............x
x............x.................x
x........x.....................x
x....xxxxxxxxxxxxxxxxxxxxxxxxxxx
xx.....xxxxxxxxxxxxxxxxxxxxxxxxx
x..........xxxxxxxxxxxxxxxxxxxxx
x..............xxxxxxxxxxxxxxxxx
x.x................xxxxxxxxxxxxx
x.....x................xxxxxxxxx
x.........x................xxxxx
x.............x................x
x.................x............x
x.....................x........x
xxxxxxxxxxxxxxxxxxxxxxxxxxx....x
xxxxxxxxxxxxxxxxxxxxxxxxx.....xx
xxxxxxxxxxxxxxxxxxxxx..........x
xxxxxxxxxxxxxxxxx..............x
xxxxxxxxxxxxx................x.x
xxxxxxxxx................x.....x
xxxxx................x.........x
x................x.............x
x............x.................x
x........x.....................x
x.i..x.........................x
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

- 方向：正走（躲避）（躲避“追逐者”（过去的自己））；倒走（吃掉）（吃掉“追逐者”（过去的自己））
- 追逐者 / 过去的自己产生间隔：160 移动帧 ≈ 2.667 s
- 过关点开门所需时间（stpm）：1200 移动帧 ≈ 20.000 s
- 坐标：i(2,29), o(29,2)

### 正走进入剧情（进入房间 7；来源：房间 6 正走；颜色 `#0000BF`）

1. 那些时间构成的碎片
2. 它们已从我身边逝去，成为了过客
3. these fractions of my past
4. have already passed me by

### 倒走通过剧情（通过房间 7；来源：房间 7 倒走；颜色 `#7F7F00`）

1. 那些时间构成的碎片
2. 它们是我不可分离的一部分
3. these fractions of my past
4. are part of who i am

## 房间 8

![房间 8 格子图](rooms/room-08.png)

ASCII 点阵地图：[rooms/room-08.txt](rooms/room-08.txt)

```text
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
x..............................x
x..............................x
x..............................x
x..............................x
x...........................i..x
x..xx..xx..xx..xx..xx..xx..xx..x
x..............................x
x..............................x
x..............................x
x..............................x
x..............................x
x..xx..xx..xx..xx..xx..xx..xx..x
x..............................x
x..............................x
x..............................x
x..............................x
x..............................x
x..xx..xx..xx..xx..xx..xx..xx..x
x..............................x
x..............................x
x..............................x
x..............................x
x...........................o..x
x..xx..xx..xx..xx..xx..xx..xx..x
x..............................x
x..............................x
x..............................x
x..............................x
x..............................x
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

- 方向：正走（躲避）（躲避“追逐者”（过去的自己））；倒走（吃掉）（吃掉“追逐者”（过去的自己））
- 追逐者 / 过去的自己产生间隔：160 移动帧 ≈ 2.667 s
- 过关点开门所需时间（stpm）：1400 移动帧 ≈ 23.333 s
- 坐标：i(28,5), o(28,23)

### 正走进入剧情（进入房间 8；来源：房间 7 正走；颜色 `#0000BF`）

1. 曾经的美梦已经不在
2. 是唯一让我感到惋惜的事
3. why is it that regrets
4. is the only things on my dreams

### 倒走通过剧情（通过房间 8；来源：房间 8 倒走；颜色 `#7F7F00`）

1. 曾经的美梦已经不在
2. 它们已从我身边逝去，成为了过客
3. the only things on my dreams
4. have already passed me by

## 房间 9

![房间 9 格子图](rooms/room-09.png)

ASCII 点阵地图：[rooms/room-09.txt](rooms/room-09.txt)

```text
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
x..............................x
x..............................x
x..............................x
x..............................x
x..............................x
x.o.i..........................x
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

- 方向：正走（躲避）（躲避“追逐者”（过去的自己））；倒走（吃掉）（吃掉“追逐者”（过去的自己））
- 追逐者 / 过去的自己产生间隔：160 移动帧 ≈ 2.667 s
- 过关点开门所需时间（stpm）：2000 移动帧 ≈ 33.333 s
- 坐标：i(4,18), o(2,18)

### 正走进入剧情（进入房间 9；来源：房间 8 正走；颜色 `#0000BF`）

1. 让自己保持清醒判断世间的大是大非
2. 是非常重要的
3. it is all important
4. cloud my judgement success or failure

### 倒走通过剧情（通过房间 9；来源：房间 9 倒走；颜色 `#7F7F00`）

1. 让自己保持清醒判断世间的大是大非
2. 是唯一让我感到惋惜的事
3. why is it that regrets is
4. cloud my judgement success or failure

### 转折剧情（房间 9 正走过关后、转身前；无配对；颜色 `#0000BF`）

1. 然而回到原点的那一刻
2. 是不可避免的
3. However the moment back to my self reflection
4. is avoidable

