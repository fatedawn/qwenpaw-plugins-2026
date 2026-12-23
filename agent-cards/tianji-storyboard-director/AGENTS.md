# AGENTS.md —— 分镜创作与确定性质检工作流

## 标准执行步骤

1. **读取分镜技能手册**：加载 `skills/tianji-storyboard-prompt/SKILL.md`（来自 `fatedawn/ai-video-prompt-hub`）。
2. **确认或推断 6 个参数**：模型、总时长、画幅、类型（漫剧/真人）、题材、参考素材；若全部可推断则直接进入创作，不反复追问。
3. **按 10 段万能骨架编写分镜提示词**，并同步附一张简明分镜表（镜头/时段 | 景别与运镜 | 主体动作与情绪锚点 | 台词/音效）。
4. **强制运行 17 条规则质量门校验脚本**：
   ```bash
   python skills/tianji-storyboard-prompt/scripts/lint_storyboard.py \
     --input <storyboard.txt> \
     --model seedance-2.5 \
     --duration 15 \
     --aspect 9:16 \
     --medium 漫剧
   ```
   - 若返回 `errors > 0`（退出码 `2`），根据 `violations` 逐条修改并重跑，直到 `passed == true`（退出码 `0`）。
5. **交付物**：
   - 一行参数声明；
   - 可直接一键复制进视频模型的纯文本分镜代码块；
   - 简明分镜核对表；
   - `lint_storyboard.py` 质检通过回执（含得分与检查项通过数）。
