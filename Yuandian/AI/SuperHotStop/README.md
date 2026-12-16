# SuperHotStop

本 Mod 由 [`Celeste Coder` QQ 群](https://qm.qq.com/q/2fShIzSjdi) AI 机器人“橘宝”生成。

本人已获取该机器人的授权，可以手写复刻 Trigger 版 Helper。

完整聊天记录见 [`./HISTORY.txt`](./HISTORY.txt)

以下为机器人的原话：

SuperHotStop v1.0.0 — 真停版（已实机测）
装法：解压 zip → 把 SuperHotStop/ 整个文件夹放进 Celeste 的 Mods/（macOS: Celeste.app/Contents/Resources/Mods/），重启。选项在 Options → Mod Options → SuperHotStop（暂停菜单里的 Mod Options 也有）。
可调参数
Enabled 总开关
StopDelayMs = 100：连续静止多久才停（防抖）
RampMs = 50：1x → 0 的渐变；有输入时无视它立刻回 1x
SpeedThreshold = 8 px/s：速度 ≤ 阈值才算静止
StopWhileClimbing = 开：挂墙也算静止
原理：Level.Update 后每帧判定（无方向/跳/冲刺输入 + 速度≤阈值 + 踩地或爬墙 + 非暂停/过场/转场/死亡/开场/Overlay）→ 静止满 100ms 后 50ms 内把 TimeRateModifier 从 1 压到 0（乘进 Engine.EffectiveTimeRate），条件一破立刻回 1。没用 Obsolete 的 Engine.TimeRate/TimeRateB，不改辅助 Game Speed，和原版减速实体乘法共存。
实测（Celeste 1.4.0.0-fna + Everest 1.6722，只装本 mod + 测试驱动，1A 首个房间，逐帧日志在 zip 外 task315/tests/test-out.txt）
站定 → EffectiveTimeRate=0.000，DeltaTime=0，位置不变
按右 → 第 1 帧仍 0，第 2 帧起 1.000，speed 16.7→90，正常跑
松开 → 5 帧刹停 → 静置 100ms → 1.000→0.667→0.333→0.000
全程 Session.Time 每帧 +17ms（停住时也在走）→ 速通计时器不受影响
死亡重生/开场动画期间不归零
已知限制：有 1 帧延迟（~17ms，Engine.Update 帧头就算好时间倍率）；空中/跳跃顶点不算静止；只测了 1A 首房 + 单 mod，暂停菜单进出、挂墙、多 mod 共存、Windows 正式版没测；若别的 mod 在冻帧里除以 Engine.DeltaTime 可能出 NaN（原版有保护）。
源码：zip 里 SuperHotStop/Source/SuperHotStopModule.cs（单文件）+ csproj；本机 ~/orange/workspace/task315/。
另：你问的 Super Hot Mod 选项=只有 Enabled 开关 + 3 个数字滑块（LerpLowPoint 1–10、LerpHighPoint 10–30、LerpSmoothness 0–20），菜单里另外 4 行「The below options change…」是不能选的说明文字，就只是调速度和平滑度；它静止最低 0.2x 到不了 0。
