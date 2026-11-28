# 会议纪要 JSON 输出规范

每场会议对应一个 `minutes.json` 文件（UTF-8，JSON 对象）。渲染脚本按本规范解析，字段缺失或格式错误会被 `validate_minutes.py` 拒绝。

## 顶层字段

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `schema_version` | string | 否 | 固定 `"1.0"` |
| `meeting` | object | 是 | 会议元信息 |
| `topics` | array | 否 | 议题列表（按讨论顺序） |
| `decisions` | array | 否 | 决策/结论汇总 |
| `action_items` | array | 否 | 待办事项 |
| `other_notes` | array<string> | 否 | 通知、闲聊之外的杂项信息 |
| `unresolved` | array<string> | 否 | 会上未达成一致、需后续跟进的问题 |

## meeting 对象

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `title` | string | 是 | 会议标题；材料中无明确标题时用主要议题概括 |
| `date` | string\|null | 否 | 会议日期 `YYYY-MM-DD`；无法确定 → `null` |
| `time` | string\|null | 否 | 时间段，如 `"14:00-15:30"` |
| `location` | string\|null | 否 | 地点 / 线上会议平台 |
| `attendees` | array<string> | 否 | 参会人姓名列表；材料未提及则留空数组 |
| `source_files` | array<string> | 否 | 来源材料文件名（来自 manifest.json） |

## topics[] 对象

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `title` | string | 是 | 议题名 |
| `discussion` | array<string> | 否 | 讨论要点（事实性陈述，不推测动机） |
| `conclusions` | array<string> | 否 | 本议题下已达成的结论 |

## decisions[] 对象

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `content` | string | 是 | 决策内容（完整、可独立理解的一句话） |
| `topic` | string\|null | 否 | 所属议题名 |
| `owner` | string\|null | 否 | 决策责任人（仅当材料明确时填写） |

## action_items[] 对象

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `id` | string | 是 | `A-001` 起连续编号，全文档唯一 |
| `content` | string | 是 | 待办内容（动词开头、可执行、含必要上下文） |
| `owner` | string\|null | 否 | 负责人；材料未明确指派 → `null`（渲染为"未指派"） |
| `due_date` | string\|null | 否 | 截止日期 `YYYY-MM-DD`；无法确定 → `null`（渲染为"待确认"） |
| `due_date_confident` | boolean | 否 | 截止日期能否从原文直接确定；推断/换算得来 → `false`。缺省 `true` |
| `priority` | string\|null | 否 | `high` / `medium` / `low` / `null`；仅当材料明确表达时填写 |
| `status` | string | 否 | `open`（默认）/ `in_progress` / `done` / `blocked` |
| `source_ref` | string | 否 | 来源分块 ID，如 `chunk-002` |

## 完整示例（结构示意，内容为测试数据）

```json
{
  "schema_version": "1.0",
  "meeting": {
    "title": "TEST DATA ONLY 示例会议",
    "date": "2026-11-20",
    "time": "14:00-15:00",
    "location": "会议室 A",
    "attendees": ["示例甲", "示例乙"],
    "source_files": ["sample-transcript.txt"]
  },
  "topics": [
    {
      "title": "示例议题",
      "discussion": ["示例讨论要点"],
      "conclusions": ["示例结论"]
    }
  ],
  "decisions": [
    {"content": "示例决策内容", "topic": "示例议题", "owner": "示例甲"}
  ],
  "action_items": [
    {
      "id": "A-001",
      "content": "示例待办内容",
      "owner": "示例甲",
      "due_date": "2026-11-30",
      "due_date_confident": true,
      "priority": "high",
      "status": "open",
      "source_ref": "chunk-001"
    }
  ],
  "other_notes": [],
  "unresolved": []
}
```

## 校验规则速查（validate_minutes.py）

- 必填：`meeting.title`、`topics[].title`、`decisions[].content`、`action_items[].id/content`
- 格式：所有日期 `YYYY-MM-DD`；`id` 匹配 `A-\d{3,}` 且不重复
- 枚举：`priority ∈ {high, medium, low, null}`；`status ∈ {open, in_progress, done, blocked}`
- 警告（不阻断）：`owner: null`、`due_date: null`、`due_date_confident: false`、未提取到任何决策或待办
