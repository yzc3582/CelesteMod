using System;
using System.Reflection;
using Celeste.Mod.Entities;
using Microsoft.Xna.Framework;
using Monocle;

namespace Celeste.Mod.SuperHotStop
{
    /// <summary>
    /// SuperHotStop 0.9.3 —— 精简参考版：**只在地面上停**（老模式），另带可选的「坐标模式」。
    ///
    /// Super Hot 式时间停止：Madeline 站在地上不动 → 游戏时间停住；一动（有输入）立刻恢复。
    /// 挂在墙上不算静止（没有 StopWhileClimbing / 没有 Climb 相关逻辑），想改挂墙版看 1.0.x。
    ///
    /// 机制（Everest 1.6xxx / Celeste 1.4.0.0）：
    ///  * 时间倍率写 Everest 的 TimeRateModifier 组件（乘进 Engine.EffectiveTimeRate），
    ///    不直接写 Engine.TimeRate / TimeRateB（已 Obsolete，留给原版减速实体和辅助 Game Speed）。
    ///  * 判定挂在 Level.Update 之后（每帧都跑，暂停/转场分支也经过），关卡里常驻一个带组件的实体。
    ///  * 所有计时用 Engine.RawDeltaTime：时间停住时 Engine.DeltaTime == 0，只有真实时间还在走。
    ///  * 速通计时器（Level.UpdateTime）本来就用 RawDeltaTime 累加，所以不受影响。
    /// </summary>
    public class SuperHotStopModule : EverestModule
    {
        public static SuperHotStopModule Instance { get; private set; }

        public override Type SettingsType => typeof(SuperHotStopSettings);
        public static SuperHotStopSettings Settings => (SuperHotStopSettings)Instance._Settings;

        public override void Load()
        {
            Instance = this;
            On.Celeste.Level.LoadLevel += LoadLevelHook;
            On.Celeste.Level.Update += LevelUpdateHook;
        }

        public override void Unload()
        {
            On.Celeste.Level.LoadLevel -= LoadLevelHook;
            On.Celeste.Level.Update -= LevelUpdateHook;
            Instance = null;
        }

        private static void LoadLevelHook(On.Celeste.Level.orig_LoadLevel orig, Level self, Player.IntroTypes playerIntro, bool isFromLoader)
        {
            orig(self, playerIntro, isFromLoader);
            if (self != null && self.Tracker.GetEntity<IdleTimeStopEntity>() == null)
            {
                self.Add(new IdleTimeStopEntity());
                self.Entities.UpdateLists();
            }
        }

        private static void LevelUpdateHook(On.Celeste.Level.orig_Update orig, Level self)
        {
            orig(self);
            Evaluate(self);
        }

        /// <summary>每帧一次：该不该停时间 → 写到 TimeRateModifier 上（下一帧 Engine.Update 生效）。</summary>
        private static void Evaluate(Level level)
        {
            IdleTimeStopEntity entity = level?.Tracker.GetEntity<IdleTimeStopEntity>();
            if (entity == null) return;

            SuperHotStopSettings settings = Settings;
            Player player = level.Tracker.GetEntity<Player>();

            // 不该停的场合（没设置/暂停/转场/过场/冻结帧/通关/Overlay/Wipe/死亡/开场动画）→ 立刻 1x
            if (settings == null || !settings.Enabled || player == null || !CanStop(level, player))
            {
                entity.ResetAll();
                entity.SetTimeRate(1f);
                return;
            }

            float rawDelta = Engine.RawDeltaTime;

            if (settings.PositionMode)
            {
                EvaluateByPosition(entity, player, settings);
                return;
            }

            entity.hasAnchor = false;

            if (entity.CurrentTimeRate > 0.0001f)
            {
                // —— 没停：判断"在地面上站住不动"，连续够 StopDelayMs 后开始压时间 ——
                if (!IsRestingOnGround(player, settings))
                {
                    entity.ResetIdle();
                    entity.SetTimeRate(1f);
                    return;
                }

                entity.idleFor += rawDelta;
                float delay = Math.Max(0, settings.StopDelayMs) / 1000f;
                if (entity.idleFor < delay)
                {
                    entity.SetTimeRate(1f);
                    return;
                }

                float ramp = Math.Max(0, settings.RampMs) / 1000f;
                entity.SetTimeRate(ramp <= 0f ? 0f : Math.Max(0f, entity.CurrentTimeRate - rawDelta / ramp));
                return;
            }

            // —— 已经停住（CurrentTimeRate == 0）：迟滞 —— 只有"真的要动"才解冻：
            //    有方向/跳/冲刺输入，或速度超过容差，或不再踩在地面上。
            bool keepFrozen = !HasActiveInput(player, settings)
                              && player.Speed.Length() <= Math.Max(settings.SpeedThreshold, 0.5f)
                              && IsOnGround(player);

            if (keepFrozen)
                entity.SetTimeRate(0f);
            else
            {
                entity.ResetIdle();
                entity.SetTimeRate(1f);
            }
        }

        // ==================== 坐标模式（PositionMode = true） ====================

        private static float PositionPrecisionPixels(PositionPrecision precision)
        {
            switch (precision)
            {
                case PositionPrecision.Px2: return 2f;
                case PositionPrecision.Px05: return 0.5f;
                case PositionPrecision.Px01: return 0.1f;
                default: return 1f;
            }
        }

        /// <summary>
        /// 坐标模式：玩家坐标（ExactPosition = Position + 亚像素余量 movementCounter）相对锚点的位移 ≤ 精度 就算"没动"。
        ///  - 没冻结：位移 ≤ 精度 累计 StopDelayMs → 按 RampMs 压到 0。
        ///  - 冻结中：解冻条件 = 坐标被外力移出精度范围，或出现"新输入"边沿（方向键按下/换向、跳/冲刺/冲刺跳 Pressed）。
        ///    按住不放不算——所以"按着方向顶着墙"（坐标不变）会一直停住，不会一帧冻一帧放。
        ///  - 输入边沿解冻后进入 awaitingMotion：只要位移还在逐帧变大（真的走起来了）就不计静止；
        ///    位移不再变大（被墙挡住 / 松手停下）→ 结束等待，开始按静止计时。这样 StopDelayMs=0 时
        ///    起步那几帧的亚像素位移（< 精度）也不会把时间又冻回去。
        /// </summary>
        private static void EvaluateByPosition(IdleTimeStopEntity entity, Player player, SuperHotStopSettings settings)
        {
            float rawDelta = Engine.RawDeltaTime;
            float precision = PositionPrecisionPixels(settings.Precision);
            Vector2 pos = player.ExactPosition;

            int mx = Input.MoveX.Value;
            int my = Input.MoveY.Value;
            bool dirEdge = !entity.hasPrevInput || mx != entity.prevMoveX || my != entity.prevMoveY;
            if (dirEdge && settings.IgnoreBlockedInput && IsDirectionalInputBlocked(player)
                && !(Input.Jump.Pressed || Input.Dash.Pressed || Input.CrouchDash.Pressed))
                dirEdge = false;   // 对着墙按方向不算"新输入"
            bool inputEdge = dirEdge || Input.Jump.Pressed || Input.Dash.Pressed || Input.CrouchDash.Pressed;
            entity.prevMoveX = mx;
            entity.prevMoveY = my;
            entity.hasPrevInput = true;

            bool frozen = entity.CurrentTimeRate <= 0.0001f;

            if (frozen)
            {
                bool moved = !entity.hasAnchor || Vector2.Distance(pos, entity.anchorPos) > precision;
                if (moved || inputEdge)
                {
                    entity.anchorPos = pos;
                    entity.hasAnchor = true;
                    entity.idleFor = 0f;
                    entity.awaitingMotion = true;
                    entity.lastDist = 0f;
                    entity.SetTimeRate(1f);
                    return;
                }
                entity.SetTimeRate(0f);
                return;
            }

            if (!entity.hasAnchor)
            {
                entity.anchorPos = pos;
                entity.hasAnchor = true;
                entity.idleFor = 0f;
                entity.awaitingMotion = false;
                entity.SetTimeRate(1f);
                return;
            }

            if (inputEdge)
            {
                entity.anchorPos = pos;
                entity.idleFor = 0f;
                entity.awaitingMotion = true;
                entity.lastDist = 0f;
                entity.SetTimeRate(1f);
                return;
            }

            float dist = Vector2.Distance(pos, entity.anchorPos);

            if (entity.awaitingMotion)
            {
                if (dist > precision)
                {
                    entity.awaitingMotion = false;
                    entity.anchorPos = pos;
                    entity.idleFor = 0f;
                    entity.SetTimeRate(1f);
                    return;
                }
                if (dist > entity.lastDist + 0.0001f)
                {
                    // 还在动（位移逐帧变大）→ 让时间继续走
                    entity.lastDist = dist;
                    entity.SetTimeRate(1f);
                    return;
                }
                // 位移不再变大（被挡住 / 停下）→ 等待结束，进入正常静止计时
                entity.awaitingMotion = false;
                entity.anchorPos = pos;
                entity.idleFor = 0f;
                entity.SetTimeRate(1f);
                return;
            }

            if (dist > precision)
            {
                entity.anchorPos = pos;
                entity.idleFor = 0f;
                entity.SetTimeRate(1f);
                return;
            }

            entity.idleFor += rawDelta;
            float delay = Math.Max(0, settings.StopDelayMs) / 1000f;
            if (entity.idleFor < delay)
            {
                entity.SetTimeRate(1f);
                return;
            }

            float ramp = Math.Max(0, settings.RampMs) / 1000f;
            entity.SetTimeRate(ramp <= 0f ? 0f : Math.Max(0f, entity.CurrentTimeRate - rawDelta / ramp));
        }

        /// <summary>关卡 / 玩家的大状态是否允许停时间。</summary>
        private static bool CanStop(Level level, Player player)
        {
            if (level.Paused || level.Transitioning || level.InCutscene || level.Frozen || level.Completed || level.InCredits)
                return false;
            if (level.Overlay != null || level.Wipe != null)
                return false;
            if (player.Dead || !player.InControl || player.IsIntroState)
                return false;
            return true;
        }

        /// <summary>主动输入：方向 / 跳 / 冲刺 / 冲刺跳（按住或按下都算）。</summary>
        private static bool HasActiveInput()
        {
            return Input.MoveX.Value != 0 || Input.MoveY.Value != 0
                || Input.Jump.Check || Input.Dash.Check || Input.CrouchDash.Check
                || Input.Jump.Pressed || Input.Dash.Pressed || Input.CrouchDash.Pressed;
        }

        /// <summary>
        /// 老模式用的「主动输入」：跳/冲刺永远算；方向输入在开启 IgnoreBlockedInput 时，
        /// 若被障碍完全挡住（对着墙走 / 按着下顶住地面）就不算 —— 防止"对着墙走路让时间流动"。
        /// </summary>
        private static bool HasActiveInput(Player player, SuperHotStopSettings settings)
        {
            if (Input.Jump.Check || Input.Dash.Check || Input.CrouchDash.Check)
                return true;
            if (Input.Jump.Pressed || Input.Dash.Pressed || Input.CrouchDash.Pressed)
                return true;
            if (Input.MoveX.Value == 0 && Input.MoveY.Value == 0)
                return false;
            if (settings.IgnoreBlockedInput && IsDirectionalInputBlocked(player))
                return false;
            return true;
        }

        /// <summary>按着的方向是否全被 Solid 挡住（方向键对应的位置探 1px 做碰撞检测）。</summary>
        private static bool IsDirectionalInputBlocked(Player player)
        {
            int mx = Input.MoveX.Value;
            int my = Input.MoveY.Value;
            if (mx == 0 && my == 0)
                return false;
            if (mx != 0 && !player.CollideCheck<Solid>(player.Position + new Vector2(mx, 0)))
                return false;
            if (my != 0 && !player.CollideCheck<Solid>(player.Position + new Vector2(0, my)))
                return false;
            return true;
        }

        /// <summary>进入停止前判定：无主动输入 + 速度 ≤ 阈值 + 站在地上。</summary>
        private static bool IsRestingOnGround(Player player, SuperHotStopSettings settings)
        {
            return !HasActiveInput(player, settings)
                && player.Speed.Length() <= settings.SpeedThreshold
                && IsOnGround(player);
        }

        private static readonly FieldInfo onGroundField =
            typeof(Player).GetField("onGround", BindingFlags.Instance | BindingFlags.NonPublic);

        /// <summary>原版 onGround 是私有字段（已含 Solid/JumpThru 判断），反射读；读不到就退回碰撞检测。</summary>
        private static bool IsOnGround(Player player)
        {
            if (onGroundField != null)
            {
                try { return (bool)onGroundField.GetValue(player); } catch { /* fall through */ }
            }
            return player.OnSafeGround || player.CollideCheck<Solid>(player.Position + Vector2.UnitY);
        }
    }

    /// <summary>mod 设置（主菜单 Options → Mod Options，或游戏内暂停菜单的 Mod Options）。</summary>
    public class SuperHotStopSettings : EverestModuleSettings
    {
        /// <summary>总开关。</summary>
        public bool Enabled { get; set; } = true;

        /// <summary>连续静止多久后才停时间（毫秒）。</summary>
        [SettingRange(0, 1000)]
        public int StopDelayMs { get; set; } = 100;

        /// <summary>从 1x 压到 0 的渐变（毫秒）；0 = 立刻归零。有输入时不管它，直接回 1x。</summary>
        [SettingRange(0, 500)]
        public int RampMs { get; set; } = 50;

        /// <summary>判定"速度为零"的阈值（像素/秒）。</summary>
        [SettingRange(0, 90)]
        public int SpeedThreshold { get; set; } = 8;

        /// <summary>
        /// 坐标模式：开启后按"玩家坐标（ExactPosition，含亚像素）相对锚点位移 ≤ Precision"判静止，
        /// 不看输入方向/速度/是否踩地；关闭 = 老判定（默认）。
        /// </summary>
        public bool PositionMode { get; set; } = false;

        /// <summary>坐标模式下「位移 ≤ 这个值就算没动」的精度。</summary>
        public PositionPrecision Precision { get; set; } = PositionPrecision.Px1;

        /// <summary>
        /// 忽略被挡住的移动输入：方向键按着但被墙/地面完全挡住（对着墙走）时不当作"在动" —— 时间保持停止。
        /// 默认关（旧行为：按着方向就算动）。
        /// </summary>
        public bool IgnoreBlockedInput { get; set; } = false;
    }

    /// <summary>坐标模式的精度（"没动"的容差）。</summary>
    public enum PositionPrecision
    {
        Px2 = 0,
        Px1 = 1,
        Px05 = 2,
        Px01 = 3
    }

    /// <summary>关卡里常驻的载体（跨房间保留，带着 TimeRateModifier 组件和静止计时）。</summary>
    [Tracked]
    public class IdleTimeStopEntity : Entity
    {
        private readonly TimeRateModifier modifier;

        internal float idleFor;          // 连续静止了多久（真实秒）
        internal float CurrentTimeRate = 1f;

        // —— 坐标模式用 ——
        internal Vector2 anchorPos;        // 参照坐标
        internal bool hasAnchor;           // 锚点是否有效
        internal int prevMoveX, prevMoveY; // 上一帧的方向输入（判"新输入"边沿）
        internal bool hasPrevInput;
        internal bool awaitingMotion;  // 刚被输入唤醒：等位移不再变大才算静止
        internal float lastDist;       // awaitingMotion 期间上一帧的位移

        public IdleTimeStopEntity()
        {
            Tag = (int)(Tags.Persistent | Tags.Global);
            Depth = -1000000;
            Add(modifier = new TimeRateModifier(1f, enabled: false));
        }

        internal void SetTimeRate(float value)
        {
            if (value < 0f) value = 0f;
            if (value > 1f) value = 1f;
            CurrentTimeRate = value;
            modifier.Multiplier = value;
            modifier.Enabled = value < 1f;
        }

        internal void ResetIdle()
        {
            idleFor = 0f;
        }

        internal void ResetAll()
        {
            idleFor = 0f;
            hasAnchor = false;
            hasPrevInput = false;
            awaitingMotion = false;
            lastDist = 0f;
        }
    }
}
