---
name: meeting-minutes
description: |
  自动整理会议纪要：将会议原始材料（录音转写文本、速记、聊天记录、粘贴文本）整理为结构化 Markdown 纪要，提取结论（决策）与待办事项（负责人、截止时间、优先级），支持批量处理并导出 CSV。
  适用于：拿到会议转写/笔记需要输出正式纪要、需要从会议内容中提取 action items、需要批量整理多场会议材料的场景。
  触发词：会议纪要、整理会议、会议总结、提取待办、提取结论、action items。
allowed-tools: Bash(python3:*)
---

# meeting-minutes — 会议纪要整理

> 将杂乱的会议原始材料转化为结构清晰、权责分明、可执行的会议纪要。语义理解交给模型，确定性操作交给脚本。

## 能力边界

- **不做**语音转写：输入必须是文本（不处理 mp3/mp4 等音视频文件）
- **不虚构**：负责人、日期、结论只能来自原始材料；信息缺失时填 `null` 并标记"未指派/待确认"
- **不写入**外部系统（日历、IM、任务平台）；只产出本地文件

## 工作流

### Phase 1: 收集输入

- 用户提供：文件路径（txt/md/log/vtt/srt）、目录、或直接粘贴的文本
- 输入为空或只有音视频文件 → 告知用户本 Skill 只处理文本，请先转写

### Phase 2: 预处理（脚本）

```bash
python3 <skill_dir>/scripts/prepare_input.py --input <文件|目录|-> --output-dir <work目录> [--chunk-size 6000] [--force]
```

- 输出 `manifest.json` + 带来源标记的分块文件（`chunks/chunk-001.md`…）
- 短文本（< 一个分块）仍执行统一清洗，保证流程一致
- stdout 返回 JSON 状态，失败时非零退出码

### Phase 3: 语义提取（模型）

逐块阅读材料，按 `references/extraction-rules.md` 的规则提取，按 `references/output-schema.md` 的格式为**每场会议**产出一个 `minutes.json`：

1. 识别元信息（标题/日期/参会人）与议题分段
2. 区分"讨论中"与"已定结论"，提炼决策
3. 提取待办：负责人无法确定 → `owner: null`；日期是相对表述且无法推算 → `due_date: null, due_date_confident: false`
4. 无法解决的问题写入 `unresolved`
5. 将 minutes.json 写入工作目录

### Phase 4: 校验（脚本）

```bash
python3 <skill_dir>/scripts/validate_minutes.py --input <minutes.json> [--strict]
```

- 修复所有 errors 后重跑；warnings（未指派、低置信日期）保留，进入交付说明
- 不允许跳过校验直接渲染

### Phase 5: 渲染交付（脚本）

```bash
python3 <skill_dir>/scripts/render_minutes.py --input <minutes.json|目录> --output-dir <交付目录> --formats md,csv[,index] [--overwrite]
```

- `md`：每场会议一份 Markdown 纪要；`csv`：全部待办汇总表（Excel 友好）；`index`：多场会议索引
- 输入目录校验失败会整体失败 → 先完成 Phase 4

### Phase 6: 汇报与人工确认

向用户交付文件路径，并明确列出：未指派负责人的待办、低置信/缺失的截止时间、未决问题，请用户确认补充。

## 工具使用规则

| 任务 | 执行方式 |
|------|----------|
| 文本清洗、分块、来源追踪 | prepare_input.py |
| 判断议题边界、结论 vs 讨论、负责人归属 | 模型 |
| 字段/格式/枚举校验、ID 查重 | validate_minutes.py |
| Markdown/CSV 渲染、批量索引 | render_minutes.py |
| 改写语气、补充背景 | 禁止（纪要内容必须源于材料） |

## 资源导航

| 资源 | 路径 | 用途 |
|------|------|------|
| 输出 JSON 规范 | references/output-schema.md | minutes.json 字段定义与完整示例 |
| 提取规则 | references/extraction-rules.md | 决策/待办判定规则、日期推算、禁止虚构 |

## 安全约束

- **禁止**虚构负责人、日期、参会人、结论——宁缺勿造
- **禁止**把材料中没有的"潜台词"写成结论；推测必须显式标注并放入 `unresolved`
- 待办 ID 必须唯一（`A-001` 起连续编号）
- 输出目录非空时脚本会拒绝写入（需 `--force`/`--overwrite`），不得静默覆盖用户文件
