# 可复现案例材料 · `tianji-storyboard-director`（「天机」AI 漫剧与短视频分镜导演）

- **参赛赛道**：赛道一 · Agent Card 共创（自主命题，附 17 条规则确定性质检脚本）
- **复用开源资产**：[`fatedawn/ai-video-prompt-hub`](https://github.com/fatedawn/ai-video-prompt-hub)（★6，Apache-2.0，`docs/skill/SKILL.md`）
- **开源仓库（含一键复现测试）**：https://github.com/fatedawn/qwenpaw-plugins-2026

## 自动化复现命令
```bash
git clone https://github.com/fatedawn/qwenpaw-plugins-2026.git
cd qwenpaw-plugins-2026
pytest -v tests/test_all_agent_cards.py -k card3
```

---

## 案例 1：Seedance 2.5 · 15 秒 9:16 竖屏 3D 国漫仙侠反转分镜

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 生成可直接粘入 Seedance 2.5 的 15 秒竖屏 3D 国漫分镜，避免时长错乱、画风漂成真人、自动长出乱码字幕。 |
| **输入** | 剧情梗概：外门弟子林渊在藏经阁举起残玉触发古阵觉醒（Seedance 2.5, 15 秒, 9:16, 漫剧）。 |
| **操作步骤** | 生成 10 段骨架分镜后运行：`python skills/tianji-storyboard-prompt/scripts/lint_storyboard.py --model seedance-2.5 --duration 15 --aspect 9:16 --medium 漫剧`。 |
| **预期结果** | 4 个整数秒段 `[0-3秒]`→`[3-7秒]`→`[7-11秒]`→`[11-15秒]` 首尾相接总和=15秒，含角色锁脸、漫剧排他项、9:16 无字幕声明与 `[负面]` 块；脚本返回退出码 `0`, `passed=true, score=100, error_count=0`。 |
| **实际运行结果** | 实测 `passed=true, score=100, segment_count=4, error_count=0`。 |

---

## 案例 2：Seedance 2.0 · 4:3 MiniDV 纪实真人短片（按镜头编号，零秒数违规）

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | Seedance 2.0 官方只稳定响应「镜头1 / 镜头2」编号，写死秒数或把 MiniDV 与「4K 电影级」混写会导致废片。 |
| **输入** | 2000 年代初校园午后走廊偶遇（Seedance 2.0, 12 秒, 4:3, 真人 MiniDV）。 |
| **操作步骤** | 生成按镜头编号的分镜后运行：`lint_storyboard.py --model seedance-2.0 --duration 12 --aspect 4:3 --medium 真人`。 |
| **预期结果** | 全部采用 `镜头1 / 镜头2 / 镜头3`，不含秒数时间戳、无「4K/电影级」冲突，退出码 `0`, `passed=true, error_count=0`。 |
| **实际运行结果** | 实测 `passed=true, segment_count=3, error_count=0`。 |

---

## 案例 3：缺陷分镜 7 项废片规则确定性拦截

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 验证质量门能在交付前自动拦截人工/模型易漏的典型废片错误。 |
| **输入** | 故意混入 7 项错误的分镜：缺 `[负面]` 块、时间段 `[0-4秒]` 后跳至 `[6-12秒]` 断档、总时长 12s≠15s、单句台词 24 字（>12 字）、同时写「固定机位」与「动态视角环绕」、缺漫剧画风排他、9:16 缺无字幕声明。 |
| **操作步骤** | 运行 `lint_storyboard.py --model seedance-2.5 --duration 15 --aspect 9:16 --medium 漫剧`。 |
| **预期结果** | 返回退出码 `2`，`violations` 精准命中全部 7 条规则：`R01_SKELETON`, `R02_GAP_OR_OVERLAP`, `R02_DURATION_MISMATCH`, `R07_DIALOGUE_TOO_LONG`, `R09_CAMERA_CONTRADICTION`, `R13_ANIME_STYLE_GUARD`, `R14_VERTICAL_NO_SUBTITLE`。 |
| **实际运行结果** | 实测 7/7 违规全部精准捕获（退出码 `2`），可确定性驱动 Agent 自动修订至 0 错误。 |
