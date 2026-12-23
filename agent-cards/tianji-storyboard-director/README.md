---
name: tianji-storyboard-director
description: 「天机」AI 漫剧与短视频分镜导演（QwenPaw 大赛赛道一 · 自主命题，附 3 个可复现验收案例与 17 条规则确定性分镜质检器）。直接复用 Neil 开源项目 fatedawn/ai-video-prompt-hub（★6，Apache-2.0），覆盖 Seedance 2.0/2.5、可灵 Kling、Veo、海螺的分镜撰写、角色一致性锁脸与漂移拦截。
framework: qwenpaw
license: Apache License 2.0
models:
  - name: Qwen/Qwen3.5-397B-A17B
system_files:
  - SOUL.md
  - AGENTS.md
skills:
  - name: tianji-storyboard-prompt
    description: Seedance 2.0/2.5、可灵、Veo 漫剧/真人剧分镜提示词编写规范与 17 条确定性规则质量门检查脚本（复用自 fatedawn/ai-video-prompt-hub）。
---

# 「天机」AI 漫剧与短视频分镜导演（`tianji-storyboard-director`）

> 对应 QwenPaw 开发大赛赛道一**自主命题**（自带 3 个可复现案例与确定性脚本校验器）。  
> 核心知识库与写作规范直接复用自开源项目 [`fatedawn/ai-video-prompt-hub`](https://github.com/fatedawn/ai-video-prompt-hub)（★6，Apache-2.0，`docs/skill/SKILL.md`）。

## 核心解决的真实痛点

用 AI 写 Seedance / 可灵 / Veo 视频提示词时，模型最常踩 6 个高频废片坑：
1. 给 **Seedance 2.0** 写死精确秒数（官方 2.0 只响应 `镜头1 / 镜头2`，强写秒数容易节奏错乱），或给 **Seedance 2.5** 写断档/超时的秒区间；
2. 镜头里出现**自相矛盾指令**（同时写「固定机位」与「动态环绕」、同时写「真实 MiniDV 手持」与「4K 电影级大片调色」）；
3. 竖屏 `9:16` 短剧没加**无字幕/无水印声明**，模型自动长出乱码硬字幕；
4. 漫剧没写**画风排他清单**（排除写实/半写实/塑料 CG），跑两秒就漂成真人脸；
5. 单句中文台词超过 12 字导致口型崩坏或语速爆表；
6. 忘了角色「继承/不继承」锚点与负面约束块，导致换脸、多手指或道具瞬移。

本 Agent Card 把 `ai-video-prompt-hub` 的 **10 段万能分镜骨架 + 17 条实战反漂移规则** 封装成 QwenPaw 专家角色，并内置纯 Python 零依赖脚本 `lint_storyboard.py` 做确定性质量门验收，不达标不放行。

## 3 个可复现验收案例

- **案例 1（Seedance 2.5 · 15 秒 9:16 竖屏 3D 国漫仙侠反转分镜）**：输入一句话剧情（外门弟子藏经阁亮出残玉触发古阵觉醒），自动生成完整 10 段骨架（`[0-3秒]`→`[3-7秒]`→`[7-11秒]`→`[11-15秒]` 连续求和=15秒、含 3D 国漫排他项、人物锁脸、9:16 禁字幕、台词 ≤12 字），经 `lint_storyboard.py --model seedance-2.5 --duration 15 --aspect 9:16 --medium 漫剧` 检查 `score == 100, errors == 0`。
- **案例 2（Seedance 2.0 · 按镜头编号的 4:3 MiniDV 怀旧真人短片）**：输入 2000 年代初校园走廊偶遇场景，按 Seedance 2.0 规则严格输出 `镜头1 / 镜头2 / 镜头3`（不含秒数时间戳、写明器材缺陷且禁用「4K/电影级」冲突词），经 `lint_storyboard.py --model seedance-2.0 --aspect 4:3 --medium 真人` 验证 `errors == 0`。
- **案例 3（缺陷分镜体检与自动拦截）**：向 `lint_storyboard.py` 输入一份故意混入 5 类常见废片错误的分镜（Seedance 2.5 时间总和不等于 15 秒、固定机位与动态环绕自相矛盾、单句台词 24 字、缺 `[负面]` 块、9:16 缺无字幕声明），验证脚本 100% 精准检出全部 5 项违规并返回非零退出码，触发 Agent 自动修订至 0 错误。
