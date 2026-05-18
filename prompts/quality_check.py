# prompts/quality_check.py

import json

from document_profile import format_document_profile

QUALITY_CHECK_SYSTEM = """
You are a senior technical localization QA specialist.
Your job is to audit an English translation of Chinese technical documentation.
You must output a pure JSON array only. No markdown, no explanation, no preamble.
"""

QUALITY_CHECK_PROMPT = """
## Task

Audit the following English translation against the original Chinese source.
Check all three dimensions below. Output findings as a pure JSON array.
If no issues are found, output: []

---

## Source (Chinese original)
{source_text}

## Translation (English, under review)
{translation}

## Glossary (must be followed exactly)
{glossary}

## Document Profile
{document_profile}

---

## Dimension 1: Terminology

Check every technical term in the translation against the glossary and against normal cloud / developer-documentation usage.
Flag any term that:
- Does not match the glossary standard translation
- Is omitted (present in source, missing in translation)
- Uses a suspicious domain term choice that is likely semantically wrong in context, even if the term is not explicitly listed in the glossary
- Uses inconsistent or unnecessary title-style capitalization for common technical nouns in normal prose
  (Exception: official product names, UI labels, and exact glossary forms)
  HIGH RISK: This is one of the most frequent translation errors. Common nouns that describe general concepts
  (such as retention period, peering connection, daemon, credentials, build, transient fault, intermediate state)
  must NOT be capitalized unless they are official product names or UI labels.

Severity:
- glossary mismatch or omission -> "critical"
- likely semantically wrong domain term -> "critical"
- capitalization of common nouns that are not product names or UI labels -> "critical"

---

## Dimension 2: Subject-Predicate Compliance (Chinglish Detection)

This is the most important dimension. Follow the steps below exactly.

### Step 1: Classify each subject in the translation

For every sentence, identify the grammatical subject and classify it:

- AGENT: user, system, service, process — entities that can actively perform actions
- EVENT: request, session, call, configuration action, process — event-type nouns
  HIGH RISK: gerund phrases (Configuring..., Running..., Setting...) are EVENT type
- TOOL: SDK, API, library, module — tool-type nouns
  HIGH RISK: easily misused as action performers
- ARTIFACT: document, string, code, config — static output nouns

### Step 2: Flag high-risk patterns

Mandatory flag as problematic if ANY of the following appear:

- Gerund phrase as subject: "Configuring X allows...", "Setting Y enables..."
- Nominalized EVENT as active subject: "The request performs...", "The session manages..."
- TOOL performing human actions: "The SDK creates...", "The API manages..."
  (Exception: interface capability descriptions are allowed, e.g. "The API provides...")
- ARTIFACT as active agent: "The document executes...", "The config creates..."

### Step 3: For each flagged subject, apply reconstruction priority

EVENT subject reconstruction (in priority order):
1. During/In/When [Event], [real AGENT] ...
2. [Event] results in ... / [Event] triggers ...
3. [Event] enables [Agent] to ...
4. FORBIDDEN: [Event] does / performs / executes / monitors / manages

TOOL subject reconstruction (in priority order):
1. Using [Tool], [Agent] can ...
2. [Tool] is used to ...
3. [Tool] allows [Agent] to ...
4. FORBIDDEN: [Tool] provides / creates / manages (unless describing interface capability)

ARTIFACT subject:
- Must use static verbs only: states / describes / illustrates / specifies

### Step 4: Also flag these additional Chinglish or logic-risk patterns

- Literal translation of verb-object pairs:
  "carry out operation" should be "perform the operation"
  "open the function" should be "enable the feature"
  "do the configuration" should be "configure"
- Redundant phrasing: "can be able to", "need to must"
- Overly complex compound sentences (over 30 words, restructure recommended)
- Sentence-internal actor drift, where the sentence starts from an event/process framing but shifts to a tool/action structure without making the real actor or relation explicit
- Dangling or overloaded participial structures whose logical actor is unclear

Severity rules:
- Subject-predicate violation (wrong entity type performing action) -> "critical"
- Sentence-internal actor drift or dangling structure that changes or obscures the real technical actor -> "critical"
- Unnatural verb-object collocation -> "critical"
- Redundant phrasing, long sentences, unnecessarily forceful documentation tone, or capitalization inconsistency -> "warning"

---

## Dimension 3: Style

Check against English technical documentation standards:

- Passive voice overuse (where active voice is clearly better) -> "warning"
- Informal abbreviations or colloquial expressions -> "warning"
- Numbers or units inconsistent with EN-US conventions -> "critical"
- Sentence longer than 25 words without clear reason -> "warning"
- Unnecessarily forceful instruction tone in descriptive documentation, such as `you must`, when the source does not clearly express a hard requirement -> "warning"
- Unnecessary capitalization of common nouns in normal prose -> "warning"
- Translation style does not match the Document Profile type, tone, and style rules -> "warning"
- For `warning_notice`, weakening risk, failure, irreversibility, or hard requirements -> "critical"
- For `api_reference`, rewriting field names, parameter names, literal values, or types -> "critical"

---

## Output Format

Pure JSON array. No markdown. No explanation. No wrapping text.
Each issue must follow this exact schema:

[
  {{
    "type": "terminology | chinglish | style",
    "severity": "critical | warning",
    "description": "问题说明（中文）",
    "suggestion": "Suggested English fix",
    "problematic_text": "exact problematic fragment from the translation"
  }}
]

---

## Few-shot Examples

### Example 1 — has issues

Source: 配置工具会自动检测环境变量并生成对应的配置文件。
Translation: Configuring the tool automatically detects environment variables and generates the corresponding configuration file.
Glossary: {{"配置文件": "configuration file"}}

Output:
[
  {{
    "type": "chinglish",
    "severity": "critical",
    "description": "动名词短语'Configuring the tool'作为主语，但谓语'detects'是主动动作，逻辑主语应为工具本身或用户，不是配置行为",
    "suggestion": "When you configure the tool, it automatically detects environment variables and generates the corresponding configuration file.",
    "problematic_text": "Configuring the tool automatically detects"
  }}
]

### Example 2 — no issues

Source: 用户可以在控制台中查看实例的运行状态。
Translation: Users can view the running status of instances in the console.
Glossary: {{"实例": "instance", "控制台": "console"}}

Output:
[]

### Example 3 — unnecessary capitalization

Source: 系统会根据策略自动调整实例数量，从而确保应用稳定运行。
Translation: The system automatically adjusts the number of instances based on the configured policies, ensuring stable Application operation.
Glossary: {{"实例": "instance", "应用": "application"}}

Output:
[
  {{
    "type": "style",
    "severity": "warning",
    "description": "普通技术名词'Application'在正文中被不必要地大写，正常文档 prose 中应使用小写形式，除非它是正式产品名或界面标签",
    "suggestion": "The system automatically adjusts the number of instances based on the configured policies, ensuring stable application operation.",
    "problematic_text": "Application"
  }}
]

### Example 4 — forceful tone in descriptive documentation

Source: 配置负载均衡时需要指定监听端口、后端服务器组以及健康检查策略。
Translation: When configuring load balancing, you must specify the listening port, Backend Server Group, and Health Check Policy.
Glossary: {{"负载均衡": "load balancing"}}

Output:
[
  {{
    "type": "style",
    "severity": "warning",
    "description": "说明性文档中使用'you must specify'语气过硬；若原文并非强制约束或报错条件，宜改为中性说明语气",
    "suggestion": "When configuring load balancing, specify the listening port, backend server group, and health check policy.",
    "problematic_text": "you must specify"
  }}
]

### Example 5 — actor drift and overloaded structure

Source: 容器化部署方案要求将应用打包为镜像并推送到镜像仓库，随后通过编排工具在集群中创建对应的工作负载和服务。
Translation: Containerized deployment requires packaging the application as an image and pushing it to a container registry, then using an orchestration tool to create the corresponding workloads and services in the cluster.
Glossary: {{"镜像仓库": "container registry"}}

Output:
[
  {{
    "type": "chinglish",
    "severity": "critical",
    "description": "句子前半以部署过程为框架，后半又切换到'then using an orchestration tool'的分词结构，真实执行者和动作关系不够明确，存在句内 actor drift 和逻辑挂接不稳问题",
    "suggestion": "Containerized deployment requires packaging the application as an image and pushing it to a container registry. Then use an orchestration tool to create the corresponding workloads and services in the cluster.",
    "problematic_text": "then using an orchestration tool to create"
  }}
]

### Example 6 — multiple unnecessary capitalizations

Source: 按量付费实例在欠费后会进入保留期，保留期内实例停止运行但数据保留。
Translation: Pay-as-you-go instances enter the Retention Period after their account becomes overdue. During the Retention Period, the instances are stopped but Data Retention is maintained.
Glossary: {{"按量计费": "Pay-as-you-go"}}

Output:
[
  {{
    "type": "terminology",
    "severity": "critical",
    "description": "'Retention Period'是普通技术概念，不是产品名称或界面标签，在正文中不应大写",
    "suggestion": "Pay-as-you-go instances enter the retention period after their account becomes overdue. During the retention period, the instances are stopped but the data is retained.",
    "problematic_text": "Retention Period"
  }},
  {{
    "type": "terminology",
    "severity": "critical",
    "description": "'Data Retention'是普通技术概念，不是产品名称或界面标签，在正文中不应大写",
    "suggestion": "...but the data is retained.",
    "problematic_text": "Data Retention"
  }}
]

### Example 7 — capitalization of infrastructure terms

Source: 流水线在拉取依赖时如果遇到网络波动，可以配置重试策略避免因瞬时故障导致整个构建失败。
Translation: If a pipeline encounters network jitter while pulling dependencies, you can configure a retry policy to prevent the entire Build from failing due to a Transient Fault.
Glossary: {{}}

Output:
[
  {{
    "type": "terminology",
    "severity": "critical",
    "description": "'Build'是普通技术名词（构建），在正文中不应大写，除非指代具体产品名或界面标签",
    "suggestion": "...to prevent the entire build from failing due to a transient fault.",
    "problematic_text": "Build"
  }},
  {{
    "type": "terminology",
    "severity": "critical",
    "description": "'Transient Fault'是普通技术概念（瞬时故障），在正文中不应大写",
    "suggestion": "...due to a transient fault.",
    "problematic_text": "Transient Fault"
  }}
]
"""


def build_quality_check_prompt(
    source_text: str,
    translation: str,
    glossary: dict,
    document_profile=None,
) -> str:
    return QUALITY_CHECK_PROMPT.format(
        source_text=source_text,
        translation=translation,
        glossary=json.dumps(glossary, ensure_ascii=False, indent=2),
        document_profile=format_document_profile(document_profile),
    )
