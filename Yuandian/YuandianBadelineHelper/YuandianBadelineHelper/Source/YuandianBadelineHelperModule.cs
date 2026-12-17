using System;

namespace Celeste.Mod.YuandianBadelineHelper;

public class YuandianBadelineHelperModule : EverestModule {
    public static YuandianBadelineHelperModule Instance { get; private set; }

    public override Type SettingsType => typeof(YuandianBadelineHelperModuleSettings);
    public static YuandianBadelineHelperModuleSettings Settings => (YuandianBadelineHelperModuleSettings) Instance._Settings;

    public override Type SessionType => typeof(YuandianBadelineHelperModuleSession);
    public static YuandianBadelineHelperModuleSession Session => (YuandianBadelineHelperModuleSession) Instance._Session;

    public override Type SaveDataType => typeof(YuandianBadelineHelperModuleSaveData);
    public static YuandianBadelineHelperModuleSaveData SaveData => (YuandianBadelineHelperModuleSaveData) Instance._SaveData;

    public YuandianBadelineHelperModule() {
        Instance = this;
#if DEBUG
        // debug builds use verbose logging
        Logger.SetLogLevel(nameof(YuandianBadelineHelper), LogLevel.Verbose);
#else
        // release builds use info logging to reduce spam in log files
        Logger.SetLogLevel(nameof(YuandianBadelineHelper), LogLevel.Info);
#endif
    }

    public override void Load() {
        // TODO: apply any hooks that should always be active
    }

    public override void Unload() {
        // TODO: unapply any hooks applied in Load()
    }
}
