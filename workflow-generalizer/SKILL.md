---
name: workflow-generalizer
description: "Use when the user has a workflow that is tightly bound to one project — a long prompt, runbook, CLAUDE.md/AGENTS.md section, script, or existing skill — and wants it turned into a reusable, configurable skill for any project; triggers include 工作流泛化, 把项目专用流程做成通用技能, 抽取绑定, 生成可配置 skill, and migrating an existing workflow to another project."
summary: "Turn a project-bound workflow into a reusable, configurable skill by separating invariants from bindings, naming roles, designing a config surface with defaults, and validating the result."
---

# 工作流泛化器

把一个跟项目绑定的工作流，变成任何项目都能配置执行的技能。核心动作是**分离**：保留流程的不变量，把项目细节移到配置面。

## 语言

- **绑定（Binding）**：只在当前项目成立的值或事实，例如仓库名、分支名、issue 号、环境名、命令、端口、模型 ID、主机名、凭证。
- **不变量（Invariant）**：换一个项目仍然成立的流程规则，例如「先审计划再执行」「门禁要有证据」「一个工作项一个 PR」。
- **角色（Role）**：承担一段职责的 agent 或逻辑执行者，例如调度员、巡检员、修复者、验收者、发布者。
- **配置面（Config Surface）**：所有绑定的集合，以及每个绑定的取得方式：自动探测、默认值、询问。
- **默认值（Default）**：用户不想逐项配置时采用的合理方案。
- **预览（Preview）**：写文件或执行前，把技能树、配置 schema、默认值、绑定映射给用户确认。

## 流程

### 0. 捕获源工作流

让用户给出原文或路径：长 prompt、runbook、CLAUDE.md/AGENTS.md 段落、脚本、已有 skill。读取相关项目文件（README、package 脚本、CI、部署配置）以获得真实命令，而不是猜测。

**完成条件：** 已拿到完整原文，并列出它引用的项目文件。

### 1. 抽取绑定与不变量

运行：

```bash
python3 <skill-dir>/scripts/scan_bindings.py <workflow-file>
```

把候选逐条放入表格：

| 原文 | 判定 | 泛化后 |
| --- | --- | --- |
| ... | 不变量 / 绑定 | 保留为步骤 / 配置键 + 取得方式 |

判定测试：**换一个项目，这句话还成立吗？** 提到具体仓库、分支、issue、环境、主机、端口、模型、路径、凭证的，都是绑定。

不要止于正则：脚本只是候选，逐条人工/agent 复核。

**完成条件：** 原文每一行都有判定；没有未解释的绑定。

### 2. 命名角色

把每个动作归给一个角色。角色表包含：职责、输入、输出、写边界、升级路径。至少区分调度者、执行者、验收者、发布者；巡检可以是调度者的子过程，也可以是独立角色。

**完成条件：** 每个步骤都有角色；没有无主步骤；写操作有隔离边界。

### 3. 设计配置面

对每个绑定选择取得方式，优先级：**自动探测 > 行业默认 > 询问**。

- 自动探测：从 git remote、默认分支、包脚本、CI、部署配置、环境检测中读取。
- 行业默认：端口池、巡检间隔、并发上限、重试次数、数据库模式等给合理默认。
- 询问：只问无法探测且没有安全默认的值；一次问完，不逐项打断。
- 密钥：只存环境变量名，不存值。
- 记忆：项目配置一次写入、后续复用；跨项目共性放全局默认；运行游标放本地状态。

输出一个配置模板，要求：在另一个项目里只改配置就能跑，不需要改技能正文。

**完成条件：** 配置 schema、默认值、探测命令、首次询问清单、状态文件齐备。

### 4. 设计闭环与门禁

把流程写成有完成条件的步骤；每个门禁写清证据（命令、结果、环境、提交）。定义：

- 卡点自愈阶梯；
- 非阻塞规则（一个工作项卡住，其他继续）；
- 计划审阅门（执行前给用户看，确认后才跑）；
- 停止条件与汇报节奏。

**完成条件：** 每个步骤有可判断的完成条件；每个门禁有证据格式；失败路径有归属。

### 5. 写技能

先加载 `writing-for-agents`（或等效的文档写作规范）。然后：

- 目录：`SKILL.md` + `references/` + `templates/` + 可选 `scripts/` + `agents/openai.yaml`；
- `description` 写触发分支，不写项目细节；
- 用角色和主导词组织正文；把只在部分分支需要的细节放到 `references/`；
- 配置 schema、默认值、探测命令放 `references/configuration.md`；
- 派发/隔离/监督等平台细节放 `references/dispatch.md`；
- 生成技能必须自带：配置记忆、计划审阅门、角色分工、门禁证据、卡点自愈。

**完成条件：** 技能目录完整；`python3 scripts/validate_skills.py` 通过；全文搜索源项目的仓库名、issue 号、分支名、主机名、端口、凭证，只允许出现在标注为「来源示例」的文档里。

### 6. 预览与确认

在写最终文件或安装前，向用户展示：

- 技能树；
- 角色表；
- 绑定映射表；
- 配置 schema 和推荐默认；
- 首次运行会问的少量问题；
- 验证结果和已知风险。

等待明确批准。用户改动后重新生成预览。

**完成条件：** 用户明确批准。

### 7. 试运行

用生成的技能对源项目做一次配置探测/检查，再对一个结构不同的项目（或 fixture）做一次。确认：

- 只问缺失项；
- 默认值合理；
- 同一项目第二次运行不重复问；
- 没有源项目的绑定泄漏。

**完成条件：** 两次试运行都通过；第二次不重复询问已确认配置。

### 8. 交付

写入技能仓库，补 `agents/openai.yaml`（含 `$<name>`），运行：

```bash
python3 scripts/validate_skills.py --sync
python3 scripts/validate_skills.py
```

只有用户要求时才提交/开 PR；提交遵循项目 `AGENTS.md` 的账号与分支规则。

**完成条件：** 校验通过，README 目录已同步，用户知道如何安装和首次运行。

## 规则

- **角色优先于产品名。** 写「修复者」，把 Codex/Claude 放在配置里；不要把某个 agent 的名字写进流程。
- **配置优先于硬编码。** 每个项目值都要有配置键、默认值或探测方式。
- **一次问完。** 首次配置用一条消息列出所有未知项，并给推荐默认。
- **默认要能跑。** 用户说「用默认」时，只确认最小必填项即可开始。
- **记忆要分层。** 项目配置、全局默认、运行状态分开；密钥只进环境变量。
- **执行前先预览。** 生成技能和运行工作流都要有确认门。
- **不复制，重写。** 不要用查找替换把原 prompt 变成模板；按不变量和角色重新组织。

## 反模式

- 生成一个 40 个空占位符的模板，用户仍然不知道从哪开始。
- 把原 prompt 原样复制，只把项目名换成 `<project>`。
- 把模型 ID、端口、路径、issue 号写死在技能正文。
- 配置项过多，把流程本身淹没。
- 首次运行逐项追问，用户不知道还要回答多少。
- 生成的技能没有计划审阅门，或没有配置记忆。
- 只在一个项目验证，没检查绑定泄漏。

## 参考

- `references/worked-example.md`：把一个「反馈→修复→验收→合并→部署」工作流泛化成 `autonomous-delivery-loop` 的完整映射。
- `templates/skill-outline.md`：生成技能的骨架。
