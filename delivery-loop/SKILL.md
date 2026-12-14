---
name: delivery-loop
description: "Use when the user wants an unattended, recurring delivery loop with configurable task sources: assigned issues, new comments on watched issues, and continuous source-branch integration with API co-validation. It takes work items through isolated implementation, a live draft PR, real-database regression, squash merge, and verified deployment. Triggers include 无人值守交付闭环, 自动巡检 issue, QA 反馈自动修复, 分支持续集成, API 联调, 自动开 PR 并合并部署, and adding another task source to an existing delivery workflow."
summary: "Run one recurring delivery pipeline fed by configurable task sources — assigned issues, issue-comment feedback, or source-to-target branch integration — with role-based dispatch, live draft PRs, real-database regression, squash merges, and verified deployments, remembering the project's configuration across runs."
---

# 无人值守交付闭环（多任务源）

一条流水线，多个任务源。任务源只负责「发现并归一化工作项」；之后的实现、验收、合并、部署、监督完全共用。项目配置是事实源，对话历史不是。


## 首次执行前的可信更新

在任何项目操作之前，从已验证的安装记录或明确配置取得可信 Git 来源、已合并跟踪分支、已安装提交、实际安装根目录与本会话唯一 ID。首次调用本技能时运行：

```bash
python3 <skill-dir>/scripts/update_skills.py --remote <trusted-remote> --branch <merged-branch> --revision <installed-commit> --install-root <install-root> --session <session-id> --entry delivery-loop --state-dir <private-state-dir>
```

若返回 `needs-confirmation`（退出码 2），停止业务操作。读取返回的 `entry_path` 下完整新版 `SKILL.md` 和本次需要的全部资源，核对该目录内容的 `entry_digest`；不能读取或验证时保持阻断。实际读入后，以相同参数重新运行并附 `--confirm <entry_digest>`；只有 `confirmed` 后才从新版入口重新开始，不再次触发更新。确认是 Agent 对实际读取的声明，脚本无法证明理解或读取，不得仅复制输出冒充读取。更新期间不得切换在途任务；失败可用相同参数加 `--abort` 恢复旧版。

如本会话已实际加载并独立核验相同目录摘要，可首次传入 `--loaded-digest <digest>`；无更新且匹配时无需确认步骤。宿主有真实重载接口时可用 `--reload-command <host-command>`，仅在宿主已加载请求的版本时返回 `LOADED <revision>`。各入口首次调用分别检查，同一入口同会话可复用成功结果；新会话重新检查。来源或基线不可信、校验失败、冲突或无法加载时暂停，不能静默使用旧版；检查不扩大授权。提案须先合并到可信分支才能采用。


## 授权、恢复和经验

- 首次批准记录项目、身份、任务源、允许操作、合并和部署策略、环境、风险边界及有效期；旧配置不自动获得授权。每次受控操作前核验有效性和实际范围；撤销、过期、无法验证或实质变化时暂停对应操作，说明差异并等待批准。重启、压缩和换会话本身不触发重批。
- 空队列继续按节奏巡检；单项阻塞不影响独立工作。停止或授权到期后停止调度，汇报在途状态；宿主无法持续唤醒时明确报告。
- 恢复时先核对实际工作项、分支、PR、当前提交证据和部署结果，决定续跑、补记或暂停；外部写入结果不明时不得盲目重放。当前 head 变化使旧证据失效。
- 分支集成在 PR 开放时更新同一轮；合并后记录已交付源版本。只有新源变更才开启下一轮，目标分支因本次合并前进不得触发空 PR。
- 每次用户介入记录工作项、触发条件、当时规则和技能版本、行为、纠正与结果；仅保留必要、脱敏证据，供用户调用 improvement-loop 复盘，不自动发布。


## 语言

- **任务源（Source）**：把外部事件变成工作项的适配器。内置三类：`assigned-issues`、`issue-comments`、`branch-sync`。
- **工作项（Work Item）**：归一化后的一个可交付单元，对应一个分支和一个 PR。
- **一次性 / 持久（ephemeral / persistent）**：一次性工作项交付后结束；持久工作项（分支集成）随源分支更新复用同一分支和 PR。
- **巡检（Patrol）**：按各任务源的间隔读取外部状态的 tick。
- **门禁（Gate）**：必须有当前提交上证据才能通过的检查。
- **卡点（Blocker）**：需要自愈或上报的阻塞。
- **自愈（Self-heal）**：卡点的默认处理阶梯。
- **分支优先（Branch priority）**：源分支或目标分支前进时，先同步再继续任何门禁。

## 角色

| 角色 | 职责 | 写边界 |
| --- | --- | --- |
| **调度者（Orchestrator）** | 当前 agent。加载配置、解析 workbench、汇报计划、派发、维护状态、向用户汇报。 | 只写配置和状态，不改产品代码 |
| **巡检者（Inspector）** | 常驻会话。按各任务源节奏巡检、去重、分类、写基线，并每 10 分钟监督运行中的角色。 | 只读 |
| **实现者（Implementer）** | 每个工作项一个独立 worktree：按任务源做分支同步、API 联调、修复或实现；尽早提交、推送、开草稿 PR。 | 产品代码 |
| **验收者（Verifier）** | 静态检查、真实数据库页面回归、全量回归；反馈类问题先补失败回归用例；在独立 worktree 中验证已推送的 PR head。 | 测试与回归用例 |
| **发布者（Releaser）** | PR 转正、squash 合并、按任务源做 issue 记账。 | 合并操作 |
| **部署者（Deployer）** | 合并后部署并验证部署 SHA 或健康探针。 | 部署环境 |

巡检者通常作为常驻会话；发布者和部署者可以内联执行；实现者和验收者各自在独立 worktree 中执行。只有需要并行或隔离时才派发独立 agent，不要为了角色而角色。默认派发顺序：环境检测到的 workbench（Herdr/Orca）→ 配置的回退 workbench → Claude Code 子 agent → 当前 agent 内联。见 `references/dispatch.md`。

**Orca 编排树。** 环境是 Orca 时，所有派发必须走 `/orchestration`；整轮闭环共享一个 Run/Task 树，角色一律用 `--worktree new-child` 挂成调度者的后代，禁止 `new-top-level` 或平铺同级 worker。需要子 worker 的角色继续用 `new-child` 挂在自己下面。

## 任务源

| 任务源 | 触发 | 工作项 | 分支与关闭规则 |
| --- | --- | --- | --- |
| `branch-sync` | `origin/<source>` 或 `origin/<target>` 前进，或存在 `CONFLICTING` 的 PR | 持久集成工作项，随源更新复用同一 PR | 从 `origin/<target>` 建集成分支；永不写 `Closes` |
| `assigned-issues` | 分配给我的 open issue 新增或 `updatedAt` 变化 | 每个 issue 一个一次性工作项 | `fix/<n>-<slug>` 或 `feat/<n>-<slug>`；非汇总 issue 写 `Closes #N` |
| `issue-comments` | 指定 issue 出现新评论 | 每条可执行评论一个一次性工作项 | `fix/<issue>-c<commentId>-<slug>`；永不关闭，只评论 |

任务源可以同时启用多个。新增任务类型只加一个适配器：在 `references/sources.md` 定义发现、归一化、派发指令和合并后记账，不改主流程。任务源的具体查询、分类规则和扩展清单见 `references/sources.md`。

## 工作项契约

每个任务源产出的工作项必须归一化成同一形状：

| 字段 | 含义 |
| --- | --- |
| `id` | 源内唯一，例如 `assigned:123`、`comments:123:c_456`、`branch:prototype` |
| `source` | 产生它的任务源类型和实例 |
| `kind` | `bug`、`feature`、`feedback` 或 `integration` |
| `lifecycle` | `ephemeral` 或 `persistent` |
| `base` / `branch` | PR base 与工作分支 |
| `closable` / `closes` | 是否关闭 issue，以及 `Closes #N` 引用 |
| `requires` | `sync`、`apiIntegration`、`regressionCase` 等该源特有的派发要求 |
| `status` | `new`、`dispatched`、`pr_open`、`verifying`、`blocked`、`merged`、`deployed`、`ignored` |

先写状态再派发，保证同一 tick 重跑不会重复派发。状态结构见 `references/configuration.md`。

## 硬规则

1. **先配置，后执行。** 先读项目配置和全局默认；只问缺失项；确认后写入；后续运行直接复用。
2. **先审计划，再开跑。** 首次或授权范围实质变化时，向用户汇报执行计划并等待明确确认。授权有效时跨会话恢复无需重新批准；空队列进入 Idle Patrol，直到用户停止或批准期限届满。
3. **一个工作项 = 一个工作分支 = 一个草稿 PR。** 第一次本地提交就推送工作分支并开草稿 PR；之后每次提交都推到同一个 PR。持久工作项在源更新后复用同一分支和 PR。目标分支只经 PR 合并；先推工作分支（含 `branch-sync` 的 `<integrationPrefix><target>`），禁止直接 push 目标分支。
4. **关闭规则按任务源。** 只有可关闭的一次性 issue 写 `Closes #N`；汇总 issue、评论反馈和分支集成都保持打开或只评论。
5. **门禁要有当前提交上的证据。** 静态检查、真实数据库页面回归、全量回归；证据包含命令、结果、环境、PR head SHA。过期、跳过、禁用的检查不算绿。
6. **页面回归用真库。** 页面测试连接真实测试数据库，不用 mock；本地端口从配置的 `testing.portRange` 分配，避免随机端口反复授权。
7. **QA 说回归，就沉淀回归用例。** 对「未修复/未完成/回归」的反馈，先写失败回归用例（红），再修到绿，用例随 PR 入库。issue/PR 的「已修复」状态不能覆盖 QA 的回归报告；以可复现的失败为准。
8. **分支优先。** `origin/<source>` 或 `origin/<target>` 前进时，暂停受影响工作项的写入，确认唯一写入者，先同步并推送，再重跑受影响门禁；落后任一分支的绿色结果无效。
9. **失败是流水线工作，不是停止条件。** 冲突、红灯、合并阻塞带确切错误回到实现者或验收者，循环到绿或升级。
10. **卡点先自愈，不阻塞其他工作项。** 按自愈阶梯处理；只有确实无法自动解决时才上报，同时继续推进其他工作项。
11. **测试库边界。** 允许 truncate；禁止 drop 数据库、修改共享或生产数据、在临时 DDL 库之外改 schema。
12. **密钥只进环境变量。** 配置只存环境变量名；值在派发时注入角色会话，不写进配置、任务提示或提交。
13. **身份从环境读取。** `gh auth status` 和 `remote.origin.url` 是身份事实源；触发源用 `@me` 或配置，不把账号名、作者过滤写死进流程。
14. **角色固定，模型是配置。** 角色集合固定；harness/model/effort 只在预检和计划门确定；不在运行中为换模型中断在途门禁，也不把模型细节塞进每次汇报。
15. **先绿先合并部署。** 每个工作项独立验收；`deploy.perItem=true`（默认）时，该工作项门禁全绿就合并并部署，不等其他工作项。

## 0. 读取或生成配置

配置路径：

- 项目配置：`.claude/pipelines/<workflow>/config.json`（`<workflow>` 默认 `delivery-loop`）
- 运行状态：同目录 `state.json`（加入 `.gitignore`）
- 全局默认：`~/.claude/pipelines/<workflow>/defaults.json`

优先级：项目配置 > 全局默认 > 内置默认。

运行：

```bash
python3 <skill-dir>/scripts/check_config.py <project-root> --workflow <workflow>
python3 <skill-dir>/scripts/detect_workbench.py <project-root> --workflow <workflow>
```

如果文件缺失或不完整：

1. 自动探测并提议：仓库、默认分支、静态/回归命令、浏览器、数据库环境变量、测试命令、部署候选、可用 workbench，以及**已存在的旧配置**（`.claude/pipelines/autonomous-delivery-loop/config.json`、历史同名配置或 `workflows/<name>/roles.json`）。
2. 发现旧配置时，按 `references/configuration.md` 的迁移表映射，把映射结果放进计划里让用户确认；不要静默写入。
3. 用一条消息给出**推荐默认**和需要用户确认的少量未知项。最小必填只有四项：`branches.target`、至少一个启用的任务源及其参数、`testing.commands.static`、`testing.commands.regression`；没有部署时让用户明确同意跳过并记录 `deploy.skipApproved=true`。
4. 只把用户确认的值写入项目配置，重跑检查直到退出 0。需要逐字段说明时读 `references/configuration.md`。
5. 明确拒绝 GitHub/`gh` 之外且没有适配器的 tracker：停下来问用户，不要静默假设。

后续运行只做漂移检查：分支不存在、命令失效、`gh` 未登录、workbench 不可用、端口被占用等；只为漂移项提问，不重复问已确认的配置。

**完成条件：** `check_config.py` 退出 0，workbench 和角色预检结果已说明，配置来源已说明。

## 1. 计划审阅门

首次或授权范围实质变化时，在启动巡检或派发角色前发送计划并等待明确批准；有效授权恢复时核验范围，无需重批。计划包含：

- 配置路径、来源和关键值；发现旧配置时的迁移结果；
- 启用了哪些任务源、各自间隔和参数；
- workbench 与适配器；每个角色的引擎、host、harness、model、effort，以及预检结果；
- 分支和 PR 流程：`target`、工作分支前缀、集成分支前缀、草稿 PR、按源的关闭规则；
- 测试方案：静态命令、真实数据库环境变量、浏览器、端口池、回归命令和目录、单次测试预算；
- 合并与部署：环境列表、命令、验证方式；没有部署时明确记录跳过；
- 需要的权限（数据库、API、远程主机、密钥文件），以及当前缺失的权限；
- 本轮预计处理的工作项和并发上限；
- 风险和未验证项。

请用户选择「确认执行」「修改计划」或「只生成配置、不启动」。把修改写回配置，重跑检查和预检，再发一次。

计划哈希写入状态；同一计划恢复运行时不重复询问；配置、权限、任务源或计划变化时重新过门。

**完成条件：** 存在可验证且覆盖当前范围的有效授权。

## 2. 巡检与任务接入

巡检者是**一个常驻会话**，按各任务源的 `intervalMinutes` 运行；默认 10 分钟，`branch-sync` 通常 60 分钟。每个 tick 复用同一会话，不按 tick 新建 agent/session。每个 tick：

1. 每次唤醒先按 [监督与恢复](references/supervision.md) 的巡检步骤核对调度历史、授权和各源覆盖点。对每个到期或漏跑的任务源运行发现查询（见 `references/sources.md`）：分配 issue、反馈评论、分支 hash 与冲突 PR。
2. 与状态比较：新 issue 号、以稳定身份去重的评论（分页重叠与同时间戳均需覆盖）、变化的 `updatedAt`、前进的分支 hash。判定集成是否最新用 `integratedSource` 或 `git merge-base --is-ancestor`，不要直接比较 PR head 和 source hash（squash 后永远不相等）。
3. 分类并归一化为工作项：
   - **bug** → 实现者，按 bug 技能；
   - **feature/spec** → 实现者，按 feature 技能；
   - **feedback** → 实现者，必要时先补回归用例；
   - **integration** → 实现者，先同步再联调；
   - **忽略**（`ignoreLabels` 中的标签、机器人评论、重复项）→ 记录原因并跳过；
   - **待澄清** → 放入摘要，不阻塞其他项。
4. 先写状态再派发，保证 tick 幂等：记录来源、工作项 id、状态、分支、PR、worktree、尝试次数。
5. 分支前进或 PR 冲突时，先写新基线，再通知调度者，并把本轮标记为 sync-first：暂停受影响项的写入，核实唯一写入者后同步，再重跑受影响流程。
6. 监督运行中的 worker：读 tail 快照做 diff，停在确认/提问超过 `supervisionPollMinutes`（默认 10 分钟），或连续两轮无新输出且无活动迹象，就提醒；仍无进展则按 `maxAutofixAttempts` 暂停/上报。不要只依赖 cursor 移动判断停顿（本机 cursor 可能不动）。

按第 8 节回报。每个源完整扫描并持久化处理记录后才能推进其覆盖点。

**完成条件：** 每个新条目都有状态记录，并已进入工作项或写明忽略原因。

## 3. 派发实现者

每个工作项：

- 派发、恢复、交接及受控写入前，按 [阶段依赖和唯一写入者](references/supervision.md) 核对当前阶段、权限、工作区与写入者。
- 只为当前工作项创建所需角色和 worktree；不要预建未使用的角色。派发前先读任务状态、PR 和运行中角色的最新输出，已完成的部分不重复派发。
- 新建或复用工作分支，使用全新的 worktree，不复用其他工作项的目录：
  - `assigned-issues`：从最新 `origin/<target>` 新建 `fix/<issue>-<slug>` 或 `feat/<issue>-<slug>`；
  - `issue-comments`：从最新 `origin/<target>` 新建 `fix/<issue>-c<commentId>-<slug>`；
  - `branch-sync`：在集成分支上工作，按**分支优先**同步 `origin/<target>` 和 `origin/<source>`。
- 按 `references/dispatch.md` 解析引擎并派发；任务包含：工作项原文、分类、要加载的技能、base 分支、工作分支、PR 规则、门禁分工、任务源特有指令、卡点政策、证据格式。
- 第一次提交后立即：

```bash
git push -u origin <branch>
gh pr create --draft --base <target> --head <branch> \
  --title "<type>: <summary>" \
  --body "<按任务源写 Closes #N 或只写关联>"
```

- 后续每次提交都推送到同一分支，PR 实时更新；持久工作项在源更新后同步并复用同一 PR。
- 实现者只跑证明本次改动的窄检查；E2E、页面回归、全量回归、静态检查归验收者。
- 实现者不得通过跳过、删除或禁用测试来让门禁变绿。

**完成条件：** 草稿 PR 已存在并显示首次推送的提交；或工作项已带明确卡点暂停。

## 4. 验收

验收者在自己的 worktree 中，针对 PR head 依次运行：

1. **静态检查**：`testing.commands.static`；记录命令和结果。
2. **定向页面回归**（仅 `testing.pageRegression=true`）：用真实测试数据库启动应用，从配置的 `testing.portRange` 分配一个端口；用 `testing.browser`（默认 `ego-browser`）复现问题并验证修复；保存控制台错误和截图。
3. **回归**：命中 `testing.fullRegressionPaths` 时运行 `testing.commands.regression`；否则运行 `testing.commands.targeted` 或受影响测试。项目有单次预算时拆成批次，汇总证据。
4. **任务源特有判定**：
   - `branch-sync`：确认 PR head 包含最新 `origin/<source>` 和 `origin/<target>`；任一前进则先同步再重跑。
   - `issue-comments`：对每条「未修复/未完成/回归」用真库和浏览器复现，找到根因，在 `testing.regressionDir` 新增失败回归用例，把红色用例推到 PR，再把确切失败命令交给实现者，修复后重跑确认转绿。
5. **证据**：命令、通过/失败数、环境（数据库模式、端口、浏览器）、PR head SHA。最后一次提交之前的运行、`skipped`、`not run` 都不算证据。

**按 diff 定范围。** 合并前先看 `git diff --name-only origin/<target>...HEAD`；只有命中 `testing.fullRegressionPaths` 才跑全量回归，否则跑 `testing.commands.targeted` 或受影响测试；合并阶段也用同一口径。

**环境预检。** 跑之前验证 DB URL 形态、运行时版本/`engines`、工具/PATH；有 `testing.commands.preflight` 就先跑它；一次性环境准备写成脚本或配置命令。

**先估时。** 在跑全量回归前估算耗时；预计超过 `testing.maxRunSeconds`（`0` 表示不限）时，不直接开跑，改为分批或记 gap 并上报。

端口池：每个 worktree 从状态中租一个端口，结束后释放；不要随机端口，不要两个工作项共用端口。池耗尽时等待或降低并发。

外部缺口只指两类：远程服务不可达或返回终止错误；按项目文档路径仍缺失的用户/项目凭证。记录为 gap，不算通过。缺少本地包、工具、PATH 或测试环境变量时，先安装/定位/设置再重跑。

**完成条件：** 每个门禁都在当前 head 上有证据并通过；或工作项带着确切失败证据暂停。

## 5. 发布

验收全绿后：

1. 确认 PR head 包含最新 `origin/<target>`；target 已前进时先同步并重跑受影响门禁。落后 target 的绿色结果无效。
2. 转正式：`gh pr ready <n>`。
3. squash 合并：`gh pr merge <n> --squash --delete-branch`（按配置）。该工作项门禁全绿即可合并，不等其他工作项。
4. 按任务源记账：
   - `assigned-issues`：非汇总 issue 由 `Closes #N` 自动关闭，并评论 PR 号和摘要；汇总 issue 只评论，保持打开。
   - `issue-comments`：评论本次修复项和 PR 链接，保持 issue 打开。
   - `branch-sync`：评论合并结果和 PR 链接，不关闭任何 issue。
5. 合并冲突或保护规则阻塞时，带确切错误回到实现者；不要绕过保护。

**完成条件：** 合并提交已在 `<target>` 上，且按任务源完成记账。

## 6. 部署

1. `deploy.perItem=true`（默认）时，每个工作项合并后立即部署并验证；`false` 时按轮次批量部署。
2. 按 `deploy.environments` 顺序部署（默认候选 alpha、test）：运行命令 → 等待完成 → 验证部署 SHA 或健康探针 → 记录命令、版本、结果。
3. 没有配置环境时，只有用户明确同意才能跳过，并记为 gap。
4. 部署失败回到部署者或实现者，带确切错误重试；直到转绿或升级。
5. 只有部署转绿或用户接受记录在案的部署缺口后，本轮才算 idle。

**完成条件：** 每个环境已验证（或用户明确豁免）。

## 7. 卡点自愈与上报

按顺序：

1. **查文档**：项目文档、ADR、历史 PR；有 `grill-with-docs` 或等效决策技能时，采用其推荐方案。
2. **缺数值 → 配置化 + 行业默认**：范围、上限、阈值做成配置或常量，取有依据的默认值，在 PR 中写明假设，继续交付。
3. **基线测试失效 → 修测试**：测试断言旧文案或已删除行为时，确认失效后在同一个 PR 修测试，重跑；不跳过、不删除、不 `skip`。
4. **同一错误三遍 → 上报**：没有新信息、缺少权限/凭证、破坏性数据风险、需要产品决策时，升级给用户。

上报格式：工作项和角色、脱敏命令和首错证据、尝试过什么、可选方案和推荐、其他工作项的实际状态。

先核实失败条件阻止哪一步，继续同项可独立完成的检查。没有可执行步骤时，标记 blocked，记录阻塞证据、恢复条件和负责人，再按已批准的并发策略处理其他项。依赖解除即复核授权、恢复并确认实际启动。不得静默跳过门禁，也不得为了推进而降低门禁。

**门槛只由用户或配置决定。** 协调者不得用临时豁免、协调消息或降低门槛来推进；门槛冲突直接上报用户裁定。

## 8. 汇报与停止

暂停、切换、失败、恢复、需要决策和交付完成立即按 [报告投递](references/supervision.md) 核验通知，不等下轮。其他进展（接单、PR 打开、门禁转绿、合并、部署）每间隔最多一条摘要。默认安静轮次不汇报，用户要求定时报告时按约定发送，即使无变化也写明持续时间。

每条汇报包含：工作项、任务源、状态、PR 链接、门禁证据、下一步。

停止条件：用户说停止或授权期限届满。空队列进入 Idle Patrol；权限缺口仅暂停受影响操作并汇报。停止时汇总已合并 PR、已部署环境、暂停项和残余风险。

## 快速参考

| 阶段 | 证据 |
| --- | --- |
| 配置 | `check_config.py` 退出 0，workbench 已解析，配置来源已说明 |
| 计划 | 用户明确批准；计划哈希已记录 |
| 巡检 | 每个新条目有状态记录；分支前进先写基线；漏跑已补查，事件已对账 |
| 派发 | 独立 worktree；首次提交即推送并开草稿 PR |
| Orca 编排 | 走 `/orchestration`；一个 Run/Task 树；角色用 `new-child`，无 `new-top-level` |
| 身份 | 从 `gh auth status` / `remote.origin.url` 读取；触发源用 `@me` |
| 模型 | 预检 + 计划门确定；不在运行中为换模型中断门禁 |
| PR 先行 | 首笔提交推工作分支并开草稿 PR；目标分支只经 PR 合并 |
| 实现 | 只跑窄检查；提交实时推送同一 PR；持久工作项复用同一 PR |
| 巡检 | 单会话复用；用 `integratedSource`/merge-base 判最新；tail diff 判停顿 |
| 验收 | 静态 + 真库页面 + 回归；按 diff 选定向/全量；先估时；当前 head 的命令、计数、环境 |
| 测试范围 | 命中 `testing.fullRegressionPaths` 才跑全量，否则跑定向 |
| 测试预算 | 预计超过 `testing.maxRunSeconds` 时分批或记 gap，不直接开跑 |
| 合并部署 | 每个工作项先绿先合并；`deploy.perItem=true` 时立即部署 |
| 门槛 | 只由用户/配置决定；协调者不擅自降级 |
| 清理 | 先确认已推送/PR 已记录；说明删了什么、留了什么 |
| 分支优先 | 门禁前确认 HEAD 含最新 source 和 target |
| 回归反馈 | 红色回归用例已入库并随 PR 推送 |
| 合并 | squash；关闭规则按任务源 |
| 部署 | 每个环境已验证 SHA 或健康探针 |
| 卡点 | 已按自愈阶梯处理；无法解决的有证据上报 |

## 红线

- 没有配置就开跑，或反复询问已确认的值。
- 没有用户批准的计划就开始巡检或派发。
- Orca 下绕过 `/orchestration` 直接拼 worker/terminal 命令，或手工 `terminal create` 后手敲 agent。
- 用 `new-top-level`、`--no-parent`、`--fresh-session` 或平级顶层 worker 平铺角色，而不是挂到同一棵编排树下。
- 直接 push 目标分支，事后再补 PR。
- 拿两个分支 hash 直接比相等来判断集成是否最新，或用 cursor 未移动判断停顿。
- 未确认已推送/PR 已记录就回收 worktree、终端或端口。
- 不预检 DB URL、运行时版本和工具就开跑。
- 不看 diff 就把全量回归全跑一遍。
- 每条批次或每次轮询都发用户简报。
- 用协调消息或临时豁免降低用户设定的合并门槛。
- 把含反引号、引号或 `$` 的长文本直接塞进 shell 双引号参数。
- 把「收拢」当成删除，回收在途的 worktree、终端或端口。
- 从项目文档反推账号身份，或把账号名、作者过滤写死进触发源。
- 为换模型中断在途验收，或反复纠结模型/effort。
- 看到「已修复」就跳过 QA 的回归复现。
- 不估时就开跑预计超过测试预算的回归。
- 等其他工作项都完成才合并/部署一个已经全绿的工作项。
- 为每个新问题另开 PR，而不是推送到同一工作项的分支。
- 开放 PR 尚未合并时为同一集成轮次另开 PR；合并后有新源变更才开启新轮次。
- 在最后一次提交之前跑门禁，或拿过期证据合并。
- 在 source 或 target 前进后、未同步就认证门禁。
- 用 mock 做页面回归，或用随机端口绕过固定池。
- QA 说回归却不加回归用例。
- 通过跳过、删除、禁用测试让门禁变绿。
- 一个工作项卡住就停掉整个闭环。
- 把卡点留在角色输出里不上报，或静默降低门禁。
- 在配置、任务或提交里写密钥。
- 删除数据库、修改共享/生产数据，或在临时 DDL 库之外改 schema。
- 新增任务类型时复制或改动主流程，而不是只加一个任务源适配器。
