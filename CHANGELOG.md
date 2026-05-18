# 变更记录

本文件记录 `translation-agent` 的架构和代码层变更。

Prompt 迭代、指标变化和问题分析记录在 [optimization-log.md](optimization-log.md)。

---

## 记录格式

每条记录说明一次变更：

- **变更内容**：新增、修改或删除了哪些文件
- **变更原因**：为什么要这样改
- **运行影响**：运行时行为发生了什么变化

---

## 2026-05-18 — 风格规则配置化与离线评估

### 变更内容

**新增文件**

- `config/style_profiles.json`：配置文档类型关键词、语气、风险级别和风格规则
- `input/style_profile_cases.csv`：15 条文档类型识别测试样本
- `eval_style_profiles.py`：`DocumentProfile` 离线评估脚本
- `eval/style-profile-report.md`：生成的评估报告
- `tests/test_eval_style_profiles.py`：评估脚本回归测试

**修改文件**

- `document_profile.py`：改为从配置文件读取风格规则，并增加配置校验和默认兜底规则
- `README.md`：增加文档类型识别评估流程说明
- `tests/test_document_profile.py`：增加配置加载测试

### 变更原因

文档类型规则原本写在 Python 代码里，不方便审查和调整。迁移到配置文件后，后续修改关键词、语气和风格规则不需要改代码。

### 运行影响

- `DocumentProfile` 与现有流水线保持兼容
- 风格规则可直接在 `config/style_profiles.json` 中调整
- 可在不调用模型的情况下评估文档类型识别准确率
- 当前小样本评估结果：**15/15 命中，准确率 100.0%**

---

## 2026-05-15 — 文档类型识别节点：让翻译和 QA 感知文档类型

### 变更内容

**新增文件**

- `document_profile.py`：`DocumentProfile` 数据结构和规则分类器
- `tests/test_document_profile.py`：文档类型识别和 prompt 注入测试

**修改文件**

- `agent.py`：在检索 TM / 术语前生成 `DocumentProfile`，并返回 `doc_type`、`tone`、`profile_confidence`、`profile_source`
- `prompts/translate.py`：将 Document Profile 注入翻译 prompt
- `prompts/quality_check.py`：将 Document Profile 注入 QA prompt，并增加风格不匹配检查
- `main.py`、`eval_holdout.py`、`document_translate.py`：输出文档类型相关字段；Markdown 翻译支持 `--doc-type`
- `README.md`：工作流增加 Document Profiling 节点

### 变更原因

同一句中文在不同文档类型下需要不同英文表达方式：

- 操作指南应更直接、动作导向
- 概念说明应更偏解释
- API 文档应简短、精确，并保留字段名
- 警告说明不能弱化风险语气

### 运行影响

- 翻译生成前会先根据文档类型注入风格约束
- QA 可以根据文档类型判断译文风格是否合适
- 输出 CSV 和 Markdown block 日志会记录文档类型识别结果
- 集成后测试结果：**21 passed**

---

## 2026-05-14 — 结构化术语资产与人工确认队列

### 变更内容

**新增文件**

- `tools/term_assets.py`：术语资产合并、校验和写入工具
- `build_termbase.py`：生成 `config/structured_termbase.json` 和 `data/term_review_queue.csv`
- `config/structured_termbase.json`：合并后的结构化术语资产
- `data/term_review_queue.csv`：待人工确认术语队列
- `tests/test_term_assets.py`：术语合并和队列去重测试

**修改文件**

- `tools/term_lookup.py`：中低置信度自动术语查询结果会进入人工确认队列
- `README.md`、`docs/business-roadmap.md`：增加术语资产工作流说明

### 变更原因

项目原来有两个术语来源：

- `data/glossary.json`：翻译时注入术语
- `config/termbase.json`：QA 时检查 preferred / forbidden 术语

这两个文件用途不同，但缺少统一的确认状态、来源和审核队列。结构化后，术语是否可信、是否待确认会更清楚。

### 运行影响

- 生成结构化术语资产：**133 个术语**
- 生成待确认术语队列：**7 个术语**
- `后端服务器组`、`召回质量`、`网络波动` 等不再只是混在 `[待确认]` 文本里，而是进入明确的人工确认队列
- 集成后测试结果：**15 passed**

---

## 2026-05-14 — 文档级翻译与 ROI 报告

### 变更内容

**新增文件**

- `document_translate.py`：Markdown block 级翻译，保护不可翻译结构
- `roi_report.py`：基于人工审校 CSV 估算 ROI
- `docs/business-roadmap.md`：产品化路线图
- `eval/roi-report.md`：生成的 ROI 示例报告
- `tests/test_document_translate.py`、`tests/test_roi_report.py`

**修改文件**

- `README.md`：增加 Markdown 文档翻译和 ROI 评估使用说明

### 变更原因

项目需要从“句子级 demo”升级为更接近真实业务场景的工作流：

- 能处理真实 Markdown 技术文档
- 能用成本、节省金额和 ROI 说明业务价值

### 运行影响

- Markdown 翻译会保护代码块、表格、图片、链接引用和基础 HTML 行
- ROI 报告可估算人工基线成本、AI 工作流成本、节省金额和 ROI
- 当前示例假设下：月节省 **$1,382.61**，ROI **85.5%**
- 集成后测试结果：**12 passed**

---

## 2026-04-15 — QAGuard 修复：按原文范围检查禁用译法、词干匹配、单词边界

### 变更内容

**修改文件**

- `qa_rules.py`：修复 `_check_forbidden` 和 `_check_terminology` 中的三个问题
- `agent.py`：传给 QAGuard 前移除术语里的 `[待确认]` 后缀
- `config/termbase.json`：删除或替换过宽的 forbidden 术语

### 变更原因

第一次真实批次运行 `python3 main.py` 后，10 条样本里有 4 条被强制送审。分析 id 2、5、8、9 后发现以下根因：

| id | 根因 | 触发规则 |
|----|------|----------|
| 2 | `glossary.json` 中存的是 `Backend Server Group [待确认]`，QAGuard 要求译文包含完整字符串，导致永远无法通过 | `_check_terminology` |
| 5 | `部署` 的 preferred 是名词 `deployment`，但原文语境是 `可部署状态`，正确译文是 `deployable state`，普通字符串匹配会失败 | `_check_terminology` |
| 8 | `_check_forbidden` 没有单词边界，导致 `AI app` 错误匹配到 `AI applications` | `_check_forbidden` |
| 9 | `elastic IP` 会匹配到正确译法 `Elastic IP Addresses` 的前缀，仅靠 `\b` 不够 | `_check_forbidden` |

此外，`config/termbase.json` 中原有一些 forbidden 词过宽，例如 `group`、`deploy`、`dashboard`、`ingress rule` 等，容易造成误报。

### 修复细节

**修复 1：`agent.py` 中的 `_retrieve_assets()`**

传给 QAGuard 之前，移除所有 `glossary_hits` 值里的 ` [待确认]` 后缀。磁盘上的 `glossary.json` 不变，仍保留人工提示信息。

**修复 2：`qa_rules.py` 中的 `_check_terminology()` 词干匹配**

把精确字符串包含检查改为词干正则：

```text
\b{stem}\w*
```

其中 `stem = preferred[:5]`。可覆盖常见变体：

- `deployment` → `deploy`、`deployable`、`deployed`、`deployments`
- `instance` → `instances`
- `configuration` → `configuring`、`configured`

**修复 3：`qa_rules.py` 中的 `_check_forbidden()` 单词边界和负向前瞻**

两层修复：

- 增加 `\b...\b`，避免 `AI app` 匹配到 `AI applications`
- 当 forbidden 是 preferred 的前缀时，增加负向前瞻，避免把正确 preferred 形式误判为 forbidden

### 运行影响

| 指标 | 修复前 | 修复后 |
|------|--------|--------|
| 10 条样本通过数 | 6 | **9** |
| force_submitted | 4 | **1** |
| 平均规则 QA 重试次数 | 1.2 | **0.3** |
| QA 测试集 30 条 | 30/30 | **30/30，无回归** |

剩余 1 条 force_submitted 是 `glossary_lookup` 把短词 `服务` 误匹配到长词 `后端服务器组` 里，根因在 `glossary_lookup`，不是 QAGuard。

---

## 2026-04-14 — Pipeline v2：规则 QA gate、PipelineContext、S6 反馈闭环

### 变更内容

**新增文件**

- `qa_rules.py`：`QAGuard` 规则质检类和 `QAResult` 数据结构
- `config/termbase.json`：37 条术语规则，包含 preferred 和 forbidden
- `tests/test_smoke.py`：8 条 smoke tests，覆盖 QAGuard、PipelineContext 和日志工具

**修改文件**

- `agent.py`：用 `PipelineContext` 数据结构替代 `self.state` 字典；集成 QAGuard 外层重试；规则失败时把约束注入下一轮翻译 prompt
- `prompts/translate.py`：`build_translate_prompt()` 增加可选 `qa_constraints` 参数
- `main.py`：输出 CSV 增加 `force_submitted` 字段
- `review.py`：增加 `append_prompt_diff_log()` 和 `append_qa_missed_log()`；审校后写入 prompt 差异日志和 QA 漏检日志

### 变更原因

将流水线调整为更可复现、可审计的结构：

- S4 规则 QA 使用确定性规则，而不是完全依赖 LLM
- QA 失败原因会前置注入下一轮翻译，而不是只在后处理阶段优化
- 人工审校结果除了回写 TM，还会产生 prompt 差异日志和 QA 漏检日志

### 运行影响

| 模块 | 之前 | 之后 |
|------|------|------|
| 状态管理 | 每句重置 dict | `PipelineContext` 数据结构 |
| 重试驱动 | LLM QA 的 critical 数量 | QAGuard 规则检查 |
| 约束注入 | 无 | `last_qa_constraints` 注入下一轮翻译 |
| 强制送审 | 仅标记 `needs_review` | 输出 `force_submitted=True` |
| S6 反馈 | 只回写 TM | TM 回写 + prompt 差异日志 + QA 漏检日志 |

---

## 2026-03-31 — Pipeline v1：初始工作流

### 变更内容

**新增文件**

- `agent.py`、`main.py`、`review.py`、`audit.py`、`app.py`
- `prompts/translate.py`、`prompts/quality_check.py`、`prompts/optimize.py`
- `tools/tm_search.py`、`tools/glossary_lookup.py`、`tools/term_lookup.py`
- `data/glossary.json`、`input/source.csv`

### 变更原因

实现中译英技术文档翻译工作流的基础版本，包含术语注入、LLM QA、人审和 TM 回写。

### 运行影响

端到端流水线可运行。10 条基线样本指标：

- 零修改率：20.0%
- 可接受率：70.0%
- 需返工率：30.0%
