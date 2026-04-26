# Translation Agent

AI 辅助的中译英技术文档翻译工作流，包含术语注入、QA 循环、人工审核和翻译记忆写回。

## 业务背景

技术文档翻译流程通常在以下几个环节容易出问题：

- 逐句手工翻译效率低
- 术语一致性过度依赖译者个人经验
- 不同人、不同审核轮次之间质量参差不齐
- 全人工审核成本高、难以规模化
- 审核结果通常不会回流为可复用的翻译资产

本项目的目标是把上述流程变成一个可重复执行的工作流，内置明确的质量检查、人工审核节点和翻译记忆反馈机制。

## 工作流

```text
原文 → TM 匹配 → 术语查找 → 初译 → QA → 优化 → 人工审核 → TM 写回
```

### 各步骤说明

1. **TM 匹配**  
   优先复用翻译记忆库中相似度高的已有译文。

2. **术语查找**  
   在生成初译前注入词汇表命中结果，并补查缺失术语。

3. **初译**  
   在 prompt 层面约束术语使用、逻辑准确性和技术写作风格，生成第一版英文译文。

4. **QA**  
   检查译文的术语问题、主谓逻辑 / 中式英语风险和文风问题。

5. **优化**  
   根据结构化 QA 结果对译文进行修订。

6. **人工审核**  
   对每条输出打标签：`publishable`（可直接发布）、`publishable_with_polish`（润色后可发布）或 `needs_fix`（需返工），并记录修改原因。

7. **TM 写回**  
   将审核通过的译文写回翻译记忆库，供后续复用。

## 技术实现

### 技术栈

- Python
- OpenAI API
- 分层 prompt（翻译 / QA / 优化）
- 词汇表查找 + 术语查找
- 翻译记忆检索
- 人工审核处理器 + 审核统计

### 核心文件

| 文件 | 功能 |
| ---- | ---- |
| `main.py` | 批量翻译入口 |
| `agent.py` | 工作流编排 |
| `review.py` | 人工审核处理 + TM 写回 |
| `prompts/translate.py` | 初译生成 prompt |
| `prompts/quality_check.py` | 结构化 QA prompt |
| `prompts/optimize.py` | 修订 prompt |
| `tools/` | TM 搜索、词汇表查找、术语查找 |
| `output/translated.csv` | 批量翻译结果 + 人工标签 |
| `output/review_stats.csv` | 批次级质量指标 |
| `optimization-log.md` | 迭代历史与指标变化记录 |

## 效果

经过 prompt 和 QA 迭代，审核样本批次的指标有明显提升：

| 指标 | 基准值 | 优化后 |
| ---- | ---- | ---- |
| 零修改率 | 20.0% | 80.0% |
| 可接受率 | 70.0% | 100.0% |
| 需返工率 | 30.0% | 0.0% |

### 主要改动

提升主要来自以下三点：

- 在翻译 prompt 中加强了逻辑准确性和文档语气的约束
- 在 QA prompt 中对大小写、强制语气、主语漂移和可疑术语的检查更严格
- 基于真实审核失败案例加入了 bad-vs-good 示例进行 few-shot anchoring

## 优化日志

本项目以工程日志的形式记录每轮 prompt 迭代，而不是把质量改善当作一次性的 prompt 调整。

详见：

- [optimization-log.md](optimization-log.md)

日志记录内容：

- 每轮改动了什么
- 为什么这样改
- 涉及哪些文件
- 每轮指标变化

## 目录结构

```text
translation-agent/
├── main.py
├── agent.py
├── review.py
├── app.py
├── audit.py
├── prompts/
├── tools/
├── data/
├── input/
├── output/
├── requirements.txt
├── README.md
└── optimization-log.md
```

## 使用方法

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置 API Key
cp .env.example .env
# 编辑 .env，填写 OPENAI_API_KEY

# 3. 运行批量翻译
python3 main.py

# 4. 审核 output/translated.csv
#    human_label: publishable / publishable_with_polish / needs_fix
#    edit_reason: terminology / style / clarity / consistency / logic / grammar
#    如有修改，填写 human_revised_translation

# 5. 生成审核统计并写回 TM
python3 review.py --input output/translated.csv --source input/source.csv
```

## 项目价值

这不只是一个翻译脚本，而是一套翻译质量工作流，设计目标是：

- 降低全人工审核成本
- 提高术语一致性
- 将审核结果转化为可复用资产
- 让翻译质量可量化、可迭代优化
