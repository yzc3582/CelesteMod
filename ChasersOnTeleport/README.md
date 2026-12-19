# EVM 追逐者传送修复

（其实没想写）

AI 负责了查看 EVM 源码的工作，代码是参考 AI 实现（[GitHub](https://github.com/std-external/ChasersOnTeleport)）的手写代码。（）

EVM 只在 `LoadLevel(非 Transition)` 和 `TransitionRoutine` 里注入 Chaser，正好目前大多数的传送是 `LoadLevel(Transition)`，于是直接寄。
