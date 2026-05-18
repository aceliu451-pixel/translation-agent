# AI 辅助技术文档本地化质检工作流

AI 辅助的中译英技术文档本地化工作流，支持文档类型识别、术语注入、规则质检、LLM 质检优化、人工审校与翻译记忆回写。

## 业务背景

技术文档本地化工作流通常在以下环节出现问题：

- 逐句人工翻译效率低
- 术语一致性过度依赖译员个人经验
- 翻译质量因人而异，跨批次不稳定
- 全量人工审校成本高、难以规模化
- 人审结果无法系统回流为可复用的翻译资产

本项目旨在将上述流程转化为具备显式质检、人审闭环和翻译记忆回写的可重复工作流。

## 工作流

```text
Source → Document Profiling → TM Match → Term Lookup → Draft → QA → Optimize → Human Review → TM Writeback
```

### 各步骤说明

1. **文档类型识别**  
   判断输入属于 `concept`、`how_to_guide`、`api_reference`、`warning_notice` 或 `release_note`，并生成对应语气和风格约束。

2. **TM 匹配**  
   复用相似度达标的历史译文。

3. **术语查找**  
   翻译前注入术语表命中结果，自动查询未收录术语。

4. **初稿生成**  
   基于术语约束、文档类型、逻辑规范和技术写作风格生成英文译文。

5. **规则质检**  
   对占位符完整性、术语一致性、禁用词、格式保留四项进行确定性规则检查。

6. **优化**  
   基于质检问题结构化修订译文，约束前置注入下一轮翻译。

7. **人工审校**  
   标注为 `publishable`、`publishable_with_polish` 或 `needs_fix`，记录修改原因。

8. **TM 回写**  
   将审核通过的译文写回翻译记忆库，人审差异写入日志供后续优化。

## 实现

### 技术栈

- Python
- OpenAI API（兼容 DeepSeek 等第三方端点）
- 分层 prompt：译文生成 / LLM 质检 / 优化
- 术语表查询 + 自动术语补全
- 翻译记忆检索
- 人审处理器 + 批次质量统计

### 核心组件

| 文件 | 职责 |
| ---- | ---- |
| `main.py` | 批量翻译入口 |
| `agent.py` | 工作流编排与状态管理（PipelineContext） |
| `document_profile.py` | 文档类型识别与风格约束生成 |
| `config/style_profiles.json` | 文档类型识别关键词、语气和风格规则配置 |
| `eval_style_profiles.py` | 文档类型识别离线评估脚本 |
| `review.py` | 人审处理 + TM 回写 + 差异日志 |
| `review_feedback.py` | 从人审差异中生成规则改进建议 |
| `prompts/translate.py` | 译文生成 prompt |
| `prompts/quality_check.py` | LLM 质检 prompt |
| `prompts/optimize.py` | 优化 prompt |
| `qa_rules.py` | 规则机检（占位符 / 术语 / 格式） |
| `config/termbase.json` | QA 术语规则（preferred / forbidden） |
| `config/structured_termbase.json` | 合并后的术语资产 |
| `build_termbase.py` | 生成结构化术语资产和待确认队列 |
| `document_translate.py` | Markdown block 级文档翻译 |
| `roi_report.py` | ROI 估算报告生成 |
| `scripts/run_qa_test.py` | QA 规则回归测试执行器 |
| `optimization-log.md` | 迭代记录与指标变化 |

## 效果

> 指标说明：开发集指标来自 `input/source.csv` 的 10 条样本，该数据也参与了 prompt 迭代；独立 holdout 评估（n=25）显示零修改率 48.0%、可接受率 72.0%。详见 [`eval/holdout-baseline.md`](eval/holdout-baseline.md)。

经过 prompt 与 QA 迭代，开发集人审批次指标显著提升：

| 指标 | 基线 | 优化后 |
| ---- | ---- | ---- |
| 零修改率 | 20.0% | 80.0% |
| 可发布率 | 70.0% | 100.0% |
| 需修订率 | 30.0% | 0.0% |

Iteration 3-4（规则引擎优化）后：

| 指标 | 优化前 | 优化后 |
| ---- | ---- | ---- |
| 强制送审率 | 40.0% | 0.0% |
| 平均重试次数 | 1.2 | 0.0 |
| QA 规则测试集（30 条） | - | 零误报，零漏报 |

## 运行方式

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置 API Key
cp .env.example .env
# 编辑 .env，填写 OPENAI_API_KEY、OPENAI_BASE_URL、MODEL_NAME

# 3. 执行批量翻译
python3 main.py

# 4. 审校 output/translated.csv
#    human_label: publishable / publishable_with_polish / needs_fix
#    edit_reason: terminology / style / clarity / consistency / logic / grammar
#    如有修改，填写 human_revised_translation

# 5. 处理审校统计并回写 TM
python3 review.py --input output/translated.csv --source input/source.csv
```

## 文档级翻译

```bash
python3 document_translate.py docs/source.md --output docs/source.en.md --log output/document_blocks.jsonl
```

如需人工指定文档类型：

```bash
python3 document_translate.py docs/source.md --doc-type how_to_guide
```

## 术语资产管理

```bash
python3 build_termbase.py
```

该命令会生成：

- `config/structured_termbase.json`：合并后的术语资产，包含 `preferred`、`forbidden`、`domain`、`confidence`、`review_status`、`source`、`case_sensitive`
- `data/term_review_queue.csv`：所有 `pending_review` 术语的人工确认队列

## 文档类型识别评估

```bash
python3 eval_style_profiles.py
```

输入样本：

```text
input/style_profile_cases.csv
```

输出报告：

```text
eval/style-profile-report.md
```

该评估不调用模型，只验证 `DocumentProfile` 是否能把输入正确归类为 `concept`、`how_to_guide`、`api_reference`、`warning_notice` 或 `release_note`。

## ROI 评估

```bash
python3 roi_report.py \
  --input output/holdout_translated.csv \
  --monthly-units 10000 \
  --manual-cost-per-unit 0.30 \
  --ai-review-cost-per-unit 0.08 \
  --needs-fix-cost-per-unit 0.24 \
  --model-cost-per-unit 0.01 \
  --monthly-maintenance-cost 300 \
  --output eval/roi-report.md
```

核心公式：

```text
ROI = (人工基线成本 - AI 工作流成本) / AI 工作流成本
```

## 业务路线图

项目后续按四个方向产品化：

1. 文档级处理：支持真实 Markdown / 技术文档文件，而不是只处理句子样本。
2. 术语资产升级：将术语、禁用译法、领域、置信度和人工确认状态结构化。
3. 审校工作台：让 reviewer 在 UI 中查看 QA 问题、修改译文并结构化反馈。
4. 生产批次验证：用 50-100 条真实生产内容验证质量、耗时和 ROI。

详见 [docs/business-roadmap.md](docs/business-roadmap.md)。

## 项目定位

这不只是一个翻译脚本，而是一套面向本地化质量管理的工作流，旨在：

- 降低全量人工审校成本
- 提升术语一致性，建立可维护的术语资产
- 将人审结果转化为可复用的翻译记忆和规则改进依据
- 让翻译质量可量化、可追踪、可迭代优化
