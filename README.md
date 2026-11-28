# meeting-minutes

自动整理会议纪要、提取结论和待办事项的 Skill。

输入会议记录或转写文本，输出结构化会议纪要（结论、待办事项含负责人 / 截止日期 / 优先级），并可批量处理多场会议，生成汇总 CSV / JSON。

## 目录结构

- `SKILL.md` — Skill 说明与工作流
- `scripts/prepare_input.py` — 输入预处理
- `scripts/validate_minutes.py` — 纪要校验
- `scripts/render_minutes.py` — 纪要渲染
- `references/output-schema.md` — 输出格式规范
- `references/extraction-rules.md` — 结论与待办提取规则

## 说明

- 负责人、日期只取自原文，未提及则标记“未指派 / 待确认”，不凭空编造
- 纯 Python 标准库实现，零第三方依赖
- 已在华为云 Skill 市场发布：meeting-minutes v1.0.0（效率工具、通用场景）
