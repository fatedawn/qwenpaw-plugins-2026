# 【QwenPaw Agent Card】「天机」AI 漫剧与短视频分镜导演：10 段万能骨架 + 17 条确定性反漂移质量门

对应 QwenPaw 开发大赛赛道一**自主命题**（自带 3 个可复现案例与零依赖确定性脚本校验器）。

本 Agent Card 直接复用 GitHub 6 星开源项目 [`fatedawn/ai-video-prompt-hub`](https://github.com/fatedawn/ai-video-prompt-hub)（Apache-2.0，`docs/skill/SKILL.md`）的 Seedance 2.0/2.5、可灵 Kling、Veo、海螺分镜规范，并配套纯 Python 17 条规则质量门校验脚本 `lint_storyboard.py`，让每一份交付的视频分镜都可直接复制进模型稳定出片。

## 核心解决的 6 大废片痛点

- **严格区分模型时间语法**：Seedance 2.0 强制用 `镜头1 / 镜头2`（拦截精确秒数）；Seedance 2.5 强制用首尾相接整数秒区间且总和严格等于声明时长。
- **反自相矛盾拦截**：自动检出「固定机位 + 动态环绕」、「真实 MiniDV + 4K 电影级打光」等风格冲突。
- **角色锁脸与漫剧防漂移**：校验 `[角色]` 继承/不继承声明、漫剧画风排他清单（排除写实/真人/塑料 CG）、单句中文台词 ≤ 12 字、竖屏 9:16 强制无字幕/无水印声明与必备 `[负面]` 块。

## 3 个可复现验收案例

1. **Seedance 2.5 · 15 秒 9:16 竖屏 3D 国漫仙侠反转分镜**：生成完整 10 段骨架与 `[0-3秒]`→`[11-15秒]` 连续整数秒段，`lint_storyboard.py` 实测 `passed=true, score=100, error_count=0`。
2. **Seedance 2.0 · 4:3 MiniDV 怀旧真人短片**：严格使用 `镜头1 / 镜头2 / 镜头3` 与器材缺陷描述（零 4K 冲突），实测 `passed=true, error_count=0`。
3. **缺陷分镜 7 项废片规则拦截**：输入混入缺 `[负面]`、时间断档、总时长不匹配、超 12 字台词、固定/动态机位矛盾、缺漫剧排他、9:16 缺无字幕声明的缺陷分镜 → 脚本 100% 精准检出全部 7 条规则违规（退出码 2）并驱动自动修订。

- 魔搭 AgentHub 一键导入链接：[https://www.modelscope.cn/agents/dragon43pp/tianji-storyboard-director](https://www.modelscope.cn/agents/dragon43pp/tianji-storyboard-director)
- GitHub 源码与自动化测试：[https://github.com/fatedawn/qwenpaw-plugins-2026](https://github.com/fatedawn/qwenpaw-plugins-2026)
