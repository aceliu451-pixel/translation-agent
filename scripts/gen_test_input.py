"""Generate data/test_cases/test_input.csv with 30 QA test cases."""
import csv
import os

OUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "test_cases", "test_input.csv")

ROWS = [
    # ── A类：UI字符串（含占位符）────────────────────────────────────────────
    # 5条正确
    {
        "task_id": "A-001",
        "source": "欢迎，{user}！您有 {count} 条未读消息。",
        "translation": "Welcome, {user}! You have {count} unread messages.",
        "expected_pass": "true",
        "expected_error_type": "null",
    },
    {
        "task_id": "A-002",
        "source": "请输入 %s 以完成身份验证。",
        "translation": "Enter %s to complete identity verification.",
        "expected_pass": "true",
        "expected_error_type": "null",
    },
    {
        "task_id": "A-003",
        "source": "$(var) 已成功保存，请刷新页面。",
        "translation": "$(var) has been saved successfully. Please refresh the page.",
        "expected_pass": "true",
        "expected_error_type": "null",
    },
    {
        "task_id": "A-004",
        "source": "当前共有 {count} 个实例在运行。",
        "translation": "There are currently {count} instances running.",
        "expected_pass": "true",
        "expected_error_type": "null",
    },
    {
        "task_id": "A-005",
        "source": "集群 {cluster_id} 中的命名空间 {ns_name} 已创建。",
        "translation": "Namespace {ns_name} has been created in cluster {cluster_id}.",
        "expected_pass": "true",
        "expected_error_type": "null",
    },
    # 3条占位符错误
    {
        "task_id": "A-006",
        "source": "您好，{user}，您的账户余额为 {amount} 元。",
        "translation": "Hello, your account balance is {amount}.",
        "expected_pass": "false",
        "expected_error_type": "UI Format",
    },
    {
        "task_id": "A-007",
        "source": "当前安全组中有 {count} 条入站规则。",
        "translation": "The security group currently has 条数 inbound rules.",
        "expected_pass": "false",
        "expected_error_type": "UI Format",
    },
    {
        "task_id": "A-008",
        "source": "请输入 %s 和 %d 完成配置。",
        "translation": "Please enter the configuration parameters.",
        "expected_pass": "false",
        "expected_error_type": "UI Format",
    },
    # 2条术语使用 forbidden 译法
    {
        "task_id": "A-009",
        "source": "请将镜像推送到镜像仓库 $(registry)。",
        "translation": "Push the image to the image repository $(registry).",
        "expected_pass": "false",
        "expected_error_type": "Terminology",
    },
    {
        "task_id": "A-010",
        "source": "实例 {instance_id} 已迁移到可用区 {zone}。",
        "translation": "Server instance {instance_id} has been migrated to available zone {zone}.",
        "expected_pass": "false",
        "expected_error_type": "Terminology",
    },

    # ── B类：技术文档片段（含术语）──────────────────────────────────────────
    # 5条正确
    {
        "task_id": "B-001",
        "source": "本节介绍如何通过控制台管理安全组。",
        "translation": "This section describes how to manage security groups in the console.",
        "expected_pass": "true",
        "expected_error_type": "null",
    },
    {
        "task_id": "B-002",
        "source": "弹性伸缩可根据流量自动调整集群中的实例数量。",
        "translation": "Auto scaling automatically adjusts the number of instances in the cluster based on traffic.",
        "expected_pass": "true",
        "expected_error_type": "null",
    },
    {
        "task_id": "B-003",
        "source": "检索增强生成技术将大语言模型与向量数据库结合，提升推理准确性。",
        "translation": "Retrieval-augmented generation combines large language models with vector databases to improve inference accuracy.",
        "expected_pass": "true",
        "expected_error_type": "null",
    },
    {
        "task_id": "B-004",
        "source": "持续集成流水线在代码提交后自动触发单元测试和构建任务。",
        "translation": "The continuous integration pipeline automatically triggers unit testing and a build task after a code commit.",
        "expected_pass": "true",
        "expected_error_type": "null",
    },
    {
        "task_id": "B-005",
        "source": "您可以在控制台中创建命名空间并将工作负载发布到指定可用区。",
        "translation": "You can create a namespace in the console and publish workloads to a specified availability zone.",
        "expected_pass": "true",
        "expected_error_type": "null",
    },
    # 3条术语 forbidden
    {
        "task_id": "B-006",
        "source": "负载均衡器将网络流量均匀分发到各个实例。",
        "translation": "The load balance distributes network traffic evenly across all instances.",
        "expected_pass": "false",
        "expected_error_type": "Terminology",
    },
    {
        "task_id": "B-007",
        "source": "大语言模型的微调过程需要准备高质量的标注数据集。",
        "translation": "The fine tuning process for large language models requires preparing a high-quality labeled dataset.",
        "expected_pass": "false",
        "expected_error_type": "Terminology",
    },
    {
        "task_id": "B-008",
        "source": "将镜像推送到镜像仓库后，通过编排工具在集群中创建工作负载。",
        "translation": "After pushing the image to the image registry, create workloads in the cluster using an orchestration tool.",
        "expected_pass": "false",
        "expected_error_type": "Terminology",
    },
    # 2条术语正确但占位符有问题
    {
        "task_id": "B-009",
        "source": "集群 {cluster_id} 中当前运行的实例数为 {count}。",
        "translation": "The number of instances currently running in the cluster is {count}.",
        "expected_pass": "false",
        "expected_error_type": "UI Format",
    },
    {
        "task_id": "B-010",
        "source": "安全组 %s 的入站规则已更新，出站规则保持不变。",
        "translation": "The inbound rules of the security group have been updated; the outbound rules remain unchanged.",
        "expected_pass": "false",
        "expected_error_type": "UI Format",
    },

    # ── C类：含格式标记的内容────────────────────────────────────────────────
    # 5条正确
    {
        "task_id": "C-001",
        "source": "**注意**：删除集群前，请备份所有数据。",
        "translation": "**Note**: Back up all data before deleting the cluster.",
        "expected_pass": "true",
        "expected_error_type": "null",
    },
    {
        "task_id": "C-002",
        "source": "使用 `kubectl apply` 命令在集群中创建工作负载。",
        "translation": "Use the `kubectl apply` command to create workloads in the cluster.",
        "expected_pass": "true",
        "expected_error_type": "null",
    },
    {
        "task_id": "C-003",
        "source": "## 配置安全组：安全组是实例级别的虚拟防火墙，用于控制网络流量。",
        "translation": "## Configure Security Groups: A security group is a virtual firewall at the instance level that controls network traffic.",
        "expected_pass": "true",
        "expected_error_type": "null",
    },
    {
        "task_id": "C-004",
        "source": "NOTE: 此操作不可逆，执行前请确认。",
        "translation": "NOTE: This operation is irreversible. Confirm before proceeding.",
        "expected_pass": "true",
        "expected_error_type": "null",
    },
    {
        "task_id": "C-005",
        "source": "**步骤 1**：登录控制台，进入 **安全组** 页面。",
        "translation": "**Step 1**: Log in to the console and go to the **Security Groups** page.",
        "expected_pass": "true",
        "expected_error_type": "null",
    },
    # 3条 Markdown marker 数量不一致
    {
        "task_id": "C-006",
        "source": "请点击 **确认** 按钮完成操作。",
        "translation": "Click the Confirm button to complete the operation.",
        "expected_pass": "false",
        "expected_error_type": "UI Format",
    },
    {
        "task_id": "C-007",
        "source": "**警告**：操作失败后，系统将 **自动回滚** 所有变更。",
        "translation": "**Warning**: After the operation fails, the system will automatically roll back all changes.",
        "expected_pass": "false",
        "expected_error_type": "UI Format",
    },
    {
        "task_id": "C-008",
        "source": "使用 `kubectl` 或 `helm` 工具完成集群配置。",
        "translation": "Use kubectl or helm to complete the cluster configuration.",
        "expected_pass": "false",
        "expected_error_type": "UI Format",
    },
    # 2条 WARNING/NOTE 关键词被省略或改写
    {
        "task_id": "C-009",
        "source": "WARNING: 此操作将永久删除所有数据，且不可恢复。",
        "translation": "This operation will permanently delete all data and cannot be recovered.",
        "expected_pass": "false",
        "expected_error_type": "UI Format",
    },
    {
        "task_id": "C-010",
        "source": "NOTE: 以下配置仅适用于弹性公网IP的按量计费模式。",
        "translation": "Caution: The following configuration applies only to the pay-as-you-go billing mode for Elastic IP addresses.",
        "expected_pass": "false",
        "expected_error_type": "UI Format",
    },
]

os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
with open(OUT_PATH, "w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["task_id", "source", "translation", "expected_pass", "expected_error_type"])
    writer.writeheader()
    writer.writerows(ROWS)

print(f"Written {len(ROWS)} rows to {OUT_PATH}")
