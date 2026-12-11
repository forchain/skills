---
name: autonomous-delivery-loop
description: "Use when the user wants an unattended delivery loop that turns assigned issues and QA feedback into fixes, live draft PRs, real-database regression, squash merges, and verified deployments; triggers include 无人值守交付闭环, 自动巡检 issue, QA 反馈自动修复, 自动开 PR 并合并部署, and turning an existing feedback-to-deploy workflow into a reusable skill."
summary: "Run a recurring, role-based loop from assigned issues and QA feedback to live draft PRs, real-database regression, squash merges, and verified deployments, remembering the project's configuration across runs."
---

# 无人值守交付闭环

把「发现 → 修复 → 验收 → 合并 → 部署」做成一个按固定节奏巡检、角色分工、卡点自愈的闭环。项目配置是事实源，对话历史不是。

## 语言

- **工作项（Work Item）**：一个 issue 或一条实测反馈，对应一个分支和一个 PR。
- **巡检（Patrol）**：按间隔读取 issue 与反馈评论的 tick。
- **门禁（Gate）**：必须有当前提交上的证据才能通过的检查。
- **卡点（Blocker）**：需要自愈或上报的阻塞。
- **自愈（Self-heal）**：卡点的默认处理阶梯。

## 角色

| 角色 | 职责 | 写边界 |
| --- | --- | --- |
| **调度员（Orchestrator）** | 当前 agent。加载配置、汇报计划、巡检、分类、派发、监督、维护状态、向用户汇报。 | 只写配置和状态，不改产品代码 |
| **巡检员（Scout）** | 每个 tick 发现新 issue/评论，去重，分类为 bug、feature、汇总、忽略或待澄清。 | 只读 |
| **修复者（Fixer）** | 每个工作项一个独立 worktree；按 bug/feature 技能修复；尽早提交、推送、开草稿 PR。 | 产品代码 |
| **验收者（Verifier）** | 静态检查、真实数据库页面回归、全量回归；判定「未修复/未完成/回归」；维护回归用例库。 | 测试与回归用例 |
| **发布者（Releaser）** | PR 转正、squash 合并、评论/关闭 issue、部署 alpha/test 并验证。 | 合并与部署 |

巡检员和发布者可以内联执行；修复者和验收者各自在独立 worktree 中执行。只有需要并行或隔离时才派发独立 agent，不要为了角色而角色。

默认派发顺序：Orca Codex（Medium）→ Claude Code 子 agent（独立 worktree）→ 当前 agent 内联。见 `references/dispatch.md`。

## 硬规则

1. **先配置，后执行。** 先读项目配置和全局默认；只问缺失项；确认后写入；后续运行直接复用。
2. **先审计划，再开跑。** 每次新会话或配置变化，先向用户汇报执行计划并等待明确确认。批准后无人值守运行，直到用户停止或所有工作项结束。
3. **一个工作项 = 一个分支 = 一个草稿 PR。** 第一次本地提交就推送并开草稿 PR；之后每次提交都推到同一个 PR。
4. **能关闭的才关闭。** 非汇总 issue 在 PR 正文写 `Closes #N`；合并后自动关闭并评论 PR 号。汇总/反馈 issue 保持打开，只评论本次修复项。
5. **门禁要有当前提交上的证据。** 静态检查、真实数据库页面回归、全量回归；证据包含命令、结果、环境、PR head SHA。过期、跳过、禁用的检查不算绿。
6. **页面回归用真库。** 页面测试连接真实测试数据库，不用 mock；本地端口从固定池 `10001–10010` 分配，避免随机端口反复授权。
7. **QA 说回归，就沉淀回归用例。** 对「未修复/未完成/回归」的反馈，先写失败回归用例（红），再修到绿，用例随 PR 入库。
8. **卡点先自愈，不阻塞其他工作项。** 按自愈阶梯处理；只有确实无法自动解决时才上报，同时继续推进其他工作项。
9. **测试库边界。** 允许 truncate；禁止 drop 数据库、修改共享或生产数据、在临时 DDL 库之外改 schema。

## 0. 读取或生成配置

配置路径：

- 项目配置：`.claude/pipelines/delivery-loop/config.json`
- 运行状态：`.claude/pipelines/delivery-loop/state.json`（加入 `.gitignore`）
- 全局默认：`~/.claude/pipelines/delivery-loop/defaults.json`

优先级：项目配置 > 全局默认 > 内置默认。密钥只放环境变量，不写进配置、任务提示或提交。

运行：

```bash
python3 <skill-dir>/scripts/check_config.py <project-root>
```

如果文件缺失或不完整：

1. 自动探测并提议：仓库、默认分支、静态/回归命令、浏览器、数据库环境变量、部署候选、可用的派发引擎。
2. 用一条消息给出**推荐默认**和需要用户确认的少量未知项。最小必填只有四项：`branches.target`、触发源（分配 issue 和/或反馈 issue）、`testing.commands.static`、`testing.commands.regression`；没有部署时让用户明确同意跳过。
3. 只把用户确认的值写入项目配置，重跑检查直到退出 0。需要逐字段说明时读 `references/configuration.md`。
4. 明确拒绝 GitHub/`gh` 之外且没有适配器的 tracker：停下来问用户，不要静默假设。

后续运行只做漂移检查：分支不存在、命令失效、`gh` 未登录、端口被占用等；只为漂移项提问，不重复问已确认的配置。

**完成条件：** `check_config.py` 退出 0，并已说明配置来源。

## 1. 计划审阅门

在启动巡检或派发任何角色之前，发送一条计划消息并等待明确批准。计划包含：

- 配置路径、来源和关键值；
- 每个角色的执行引擎、模型、effort，以及预检结果；
- 分支和 PR 流程：`target`、工作分支前缀、草稿 PR、关闭规则；
- 巡检源和间隔；
- 测试方案：静态命令、真实数据库环境变量、浏览器、端口池、回归命令和目录；
- 合并与部署：环境列表、命令、验证方式；
- 需要的权限，以及当前缺失的权限；
- 本轮预计处理的工作项和并发上限；
- 风险和未验证项。

请用户选择「确认执行」「修改计划」或「只生成配置、不启动」。把修改写回配置，重跑检查和预检，再发一次。

计划哈希写入状态；同一计划恢复运行时不重复询问；配置、权限或计划变化时重新过门。

**完成条件：** 用户在当前会话中明确批准。

## 2. 巡检

按 `triggers.patrolIntervalMinutes`（默认 10 分钟）常驻运行，直到用户停止。

每个 tick：

1. 读取分配给我的 open issues：

```bash
gh issue list --assignee @me --state open --limit 100 \
  --json number,title,body,labels,updatedAt,url
```

2. 读取反馈 issue 的新评论：

```bash
gh issue view <feedbackIssue> --comments \
  --json number,title,comments
```

3. 与状态比较：新 issue 号、比 `lastSeenCommentId` 更新的评论、变化的 `updatedAt`。
4. 分类：
   - **bug** → 修复者，按 bug 技能；
   - **feature/spec** → 修复者，按 feature 技能；
   - **汇总/反馈线程** → 可拆成多个工作项，永不写 `Closes`；
   - **忽略**（`ignoreLabels` 中的 needs-info、wontfix、duplicate）→ 记录原因并跳过；
   - **待澄清** → 放入摘要，不阻塞其他项。
5. 先写状态再派发，保证 tick 幂等：记录来源、工作项 id、状态、分支、PR、worktree、尝试次数。
6. 监督运行中的 worker：读取输出；停在确认/提问超过 10 分钟，或连续两个 tick 无新输出且无活动迹象，就提醒；仍无进展则按 `maxAutofixAttempts` 暂停/上报。

安静 tick 不发消息，保持节奏。只在有新工作项、PR 打开、门禁转绿、合并、部署或升级时汇报。

**完成条件：** 每个新条目都有状态记录，并已进入工作项或写明忽略原因。

## 3. 派发修复者

每个工作项：

- 从最新 `origin/<target>` 新建分支：`fix/<issue>-<slug>` 或 `feat/<issue>-<slug>`（`branches.workPrefix`）；
- 使用全新的 worktree，不复用其他工作项的目录；
- 按 `references/dispatch.md` 解析引擎并派发；
- 任务包含：issue/反馈原文、分类、要加载的技能、base 分支、工作分支、PR 规则、门禁分工、卡点政策、证据格式；
- 第一次提交后立即：

```bash
git push -u origin <branch>
gh pr create --draft --base <target> --head <branch> \
  --title "<type>: <summary> (#<issue>)" \
  --body "<非汇总 issue 写 Closes #N；汇总 issue 只写关联>"
```

- 后续每次提交都推送到同一分支，PR 实时更新；
- 修复者只跑证明本次改动的窄检查；E2E、页面回归、全量回归、静态检查归验收者；
- 修复者不得通过跳过、删除或禁用测试来让门禁变绿。

**完成条件：** 草稿 PR 已存在并显示首次推送的提交；或工作项已带明确卡点暂停。

## 4. 验收

验收者在自己的 worktree 中，针对 PR head 依次运行：

1. **静态检查**：`testing.commands.static`；记录命令和结果。
2. **定向页面回归**：用真实测试数据库启动应用，从端口池分配 `10001–10010` 中的一个端口；用 `testing.browser`（默认 `ego-browser`）复现问题并验证修复；保存控制台错误和截图。
3. **全量回归**：合并前运行 `testing.commands.regression`；项目有单次预算时拆成批次，汇总证据。
4. **QA 反馈判定**：对每条「未修复/未完成/回归」：
   - 用真库和浏览器复现；
   - 找到根因；
   - 在 `testing.regressionDir` 新增失败回归用例；
   - 把红色用例推到 PR；
   - 把确切的失败命令交给修复者；
   - 修复后重跑，确认转绿。
5. **证据**：命令、通过/失败数、环境（数据库模式、端口、浏览器）、PR head SHA。最后一次提交之前的运行、`skipped`、`not run` 都不算证据。

端口池：每个 worktree 从状态中租一个端口，结束后释放；不要随机端口，不要两个工作项共用端口。池耗尽时等待或降低并发。

外部缺口只指两类：远程服务不可达或返回终止错误；按项目文档路径仍缺失的用户/项目凭证。记录为 gap，不算通过。缺少本地包、工具、PATH 或测试环境变量时，先安装/定位/设置再重跑。

**完成条件：** 每个门禁都在当前 head 上有证据并通过；或工作项带着确切失败证据暂停。

## 5. 发布

验收全绿后：

1. 确认 PR head 包含最新 `origin/<target>`；target 已前进时先同步并重跑受影响门禁。落后 target 的绿色结果无效。
2. 转正式：`gh pr ready <n>`。
3. squash 合并：`gh pr merge <n> --squash --delete-branch`（按配置）。
4. issue 记账：非汇总 issue 由 `Closes #N` 自动关闭，并评论 PR 号和摘要；汇总/反馈 issue 评论本次修复项和 PR 链接，保持打开。
5. 按 `deploy.environments` 顺序部署（默认 alpha、test）：运行命令 → 等待完成 → 验证部署 SHA 或健康探针 → 记录命令、版本、结果。没有配置环境时，只有用户明确同意才能跳过，并记为 gap。
6. 合并/部署失败回到修复者或发布者，带确切错误重试；直到转绿或升级。

**完成条件：** 合并提交已在 `<target>` 上，且每个环境已验证（或用户明确豁免）。

## 6. 卡点自愈与上报

按顺序：

1. **查文档**：项目文档、ADR、历史 PR；有 `grill-with-docs` 或等效决策技能时，采用其推荐方案。
2. **缺数值 → 配置化 + 行业默认**：范围、上限、阈值做成配置或常量，取有依据的默认值，在 PR 中写明假设，继续交付。
3. **基线测试失效 → 修测试**：测试断言旧文案或已删除行为时，确认失效后在同一个 PR 修测试，重跑；不跳过、不删除、不 `skip`。
4. **同一错误三遍 → 上报**：没有新信息、缺少权限/凭证、破坏性数据风险、需要产品决策时，升级给用户。

上报格式：工作项和角色、确切命令和完整错误、尝试过什么、可选方案和推荐、其他工作项仍在推进。

被卡住的工作项进入 parked 状态，不阻塞其他项；阻塞解除后重试。不得静默跳过门禁，也不得为了推进而降低门禁。

## 7. 汇报与停止

汇报时机：新工作项、PR 打开、门禁转绿、合并、部署、升级。每个间隔最多一条摘要；安静 tick 保持安静。

每条汇报包含：工作项、状态、PR 链接、门禁证据、下一步。

停止条件：用户说停止；所有工作项已合并部署或已带原因暂停；缺少必要权限且用户未提供。停止时汇总已合并 PR、已部署环境、暂停项和残余风险。

## 快速参考

| 阶段 | 证据 |
| --- | --- |
| 配置 | `check_config.py` 退出 0，配置来源已说明 |
| 计划 | 用户明确批准；计划哈希已记录 |
| 巡检 | 每个新条目有状态记录；安静 tick 不刷屏 |
| 派发 | 独立 worktree；首次提交即推送并开草稿 PR |
| 修复 | 只跑窄检查；提交实时推送同一 PR |
| 验收 | 静态 + 真库页面 + 全量回归；当前 head 的命令、计数、环境 |
| 回归反馈 | 红色回归用例已入库并随 PR 推送 |
| 合并 | squash；`Closes #N` 仅用于非汇总 issue |
| 部署 | 每个环境已验证 SHA 或健康探针 |
| 卡点 | 已按自愈阶梯处理；无法解决的有证据上报 |

## 红线

- 没有配置就开跑，或反复询问已确认的值。
- 没有用户批准的计划就开始巡检或派发。
- 为每个新问题另开 PR，而不是推送到同一工作项的分支。
- 在最后一次提交之前跑门禁，或拿过期证据合并。
- 用 mock 做页面回归，或用随机端口绕过固定池。
- QA 说回归却不加回归用例。
- 通过跳过、删除、禁用测试让门禁变绿。
- 一个工作项卡住就停掉整个闭环。
- 把卡点留在角色输出里不上报，或静默降低门禁。
- 在配置、任务或提交里写密钥。
- 删除数据库、修改共享/生产数据，或在临时 DDL 库之外改 schema。
