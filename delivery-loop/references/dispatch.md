# 派发、隔离与监督

平台细节（Orca、Herdr、其他 workbench）见 `references/workbenches.md`。本文件只写与平台无关的规则和任务模板。

## 引擎解析

顺序：

1. **环境检测**：`HERDR_ENV=1` → Herdr；`TERM_PROGRAM=Orca` 或任一 `ORCA_*` 变量 → Orca。环境检测优先于配置。
2. **配置回退**：`workbench` 字段指定的适配器。
3. **Claude Code 子 agent**：使用 Agent 工具，`isolation: "worktree"`，`subagent_type: "general-purpose"`；任务提示就是角色提示。
4. **内联**：当前 agent 在独立 worktree 中执行；只在没有派发设施时使用，并在计划里说明。

`roles.<role>.engine` 可强制 `orca`、`herdr`、`claude` 或 `inline`；`auto` 按上述顺序解析。解析结果、harness、model、effort 必须出现在计划里并预检；不匹配就停下来问，不要静默替换。显式配置了未知 workbench 时，这是停止条件，不是回退到 Orca 的理由。

**Orca 是强制编排路径。** 只要环境检测到 Orca，所有派发都必须通过 `/orchestration`；整轮闭环共享一个 Run/Task 树，角色 worker 一律用 `--worktree new-child` 挂成调度者的后代，禁止 `new-top-level`，禁止平铺成同级顶层 worker。`/orchestration` 不可用时停止并报告，不退回裸 CLI。

## 预检

- **Orca**：用派发时相同的 worktree selector（本机通常 `--worktree path:<project-root>`，不要用 `active`）：

  ```bash
  orca agent installed --worktree <selector> --json
  orca agent models --agent <harness> --worktree <selector> --json
  ```

  `harness` 取 `result.agents[].id`；`model` 取 `result.models[].id`；`effort` 取该模型的 `efforts[].value`。`model_catalog_unavailable` 表示无法验证，报告并让用户确认。

- **Herdr**：`herdr agent` 列出已安装 kind；Herdr 没有统一 model catalog，用 harness CLI 能验证的就验证，验证不了的报告给用户，不猜。

- **Claude 子 agent / 内联**：没有 catalog；在计划里说明引擎和模型，让用户确认。

目录证明值存在，不证明启动后的进程使用了它。启动后、发第一个任务前，读终端状态栏，确认模型、effort 和 full-access 模式与配置一致；回退到默认模型或停在审批模式，说明启动没吃到配置，要重新启动。

模型/effort 的变更在派发前解决；运行中不要为换模型停掉在途验收。模型细节只出现在计划/预检，以及状态栏与配置不匹配的报告里，不要塞进每次进度汇报。

**环境预检（派发前）：** 运行 `testing.commands.preflight`（若有）；否则验证 DB URL 形态能被项目自身的派生逻辑解析、运行时版本满足 `engines`、测试工具在 `PATH`。一次性实例准备写成脚本或配置命令；结果写回配置并注入角色会话。环境不对时先修，不要靠猜。

## 任务下发

每个任务开头都带这段指令，它是任务的一部分，不是建议：

> 立即向上汇报。被阻塞、失败、门禁红、缺少必要工具/包/权限、超时，或 10 分钟没有进展：立刻停下并向调度者报告，说明角色、确切命令、完整错误、尝试过什么、需要什么。失败不是停止条件：诊断、修复、推送到 PR 分支，并在同一任务里继续。不要在诊断出失败后停在输入框。任务结束时报告改了什么、跑过的命令和结果、还剩什么。

上行命令按 workbench 适配器执行（见 `references/workbenches.md`）：Orca worker 用 `orca orchestration ask`，Orca 终端角色用 `orca orchestration send --to <orchestrator handle>`，Herdr 用提示调度者的 role 或窗格。`<orchestrator handle>` 必须是真实的终端 handle 或 dispatch ID。

`<orchestrator handle>` 必须是调度者真实的终端 handle（例如 `term_…`）或 dispatch ID。禁止用字面占位符。另设状态收件箱时，按 [工作台适配](workbenches.md) 验证实际路由。角色没有可用的上行通道是派发缺陷，先修通道再发任务。

长提示通过文件传递，避免多行引号被 shell 破坏：

```bash
orca terminal send --terminal <handle> --text "$(cat <task-file>)" --enter --wait-submit 30 --json
```

没有 `--enter` 文本只停在输入框。发送后读终端，确认进入 `Working`，而不是只确认“已投递”。

PR 正文、邮件正文、任务文本一律先写文件；用 `--body-file` 或 `"$(cat <file>)"` 传入。含反引号、引号或 `$` 的长文本不要直接放进 shell 双引号参数，否则会被当命令执行。

## 上下文压缩

长会话会积累过期转录。每个巡检 tick 前、以及角色第一次接流水线任务前，发送这条压缩指令；10 分钟监督轮询不压缩。

> 立即压缩上下文。只保留已批准的计划、已解析的角色设置、基线提交 hash、打开的 PR 及其门禁状态、未解决的失败。丢弃转录、工具输出和已解决的细节。

## Worktree 隔离

- 只为当前工作项创建角色和 worktree；不要预建未使用的角色。派发前先读任务状态、PR 和运行中角色的最新输出，已完成的部分不重复派发。
- 每个工作项一个全新 worktree，路径写入 state；结束后按配置清理。Orca 下用 `new-child` 创建，挂到调度者工作区下，不建顶层平铺工作区。
- **收拢不是清理。** 「收拢/整理」= 把工作区挂回同一棵树（Orca 用 `--parent-worktree path:<orchestrator workspace>`），不是删除；只有工作项交付或终止时才回收 worktree、终端和端口。
- 实现者和验收者不共用 worktree；验收者测试的是已推送的 PR head，不是实现者本地未推送的改动。
- 新 worktree 只有被跟踪文件；先按项目文档安装/链接依赖（例如 `node_modules`、`.venv`），再跑检查。
- 测试环境变量在派发时注入角色会话，不写进配置、任务文件或提交。
- 不 checkout 目标分支本身；从 `origin/<target>` 建工作分支，避免 Git 同一分支多 worktree 冲突。
- 验收者要改回归用例时，使用自己的 worktree，并把改动 push 到同一 PR 分支；不要和实现者同时写同一文件。需要串行时，先让实现者停止，再让验收者推用例。
- `branch-sync` 的持久工作项复用同一 worktree 和分支；源更新时在同一个 worktree 内同步，不另建目录。

## 实现者任务模板

```text
角色：实现者（Implementer）
工作项：<id、原文链接与摘要>
任务源：<assigned-issues | issue-comments | branch-sync>
分类：bug | feature | feedback | integration
必须加载：<systematic-debugging | implement-spec 或项目等效技能>
工作目录：<worktree>
base：origin/<target>
工作分支：<branch>
PR：草稿，base=<target>；<Closes #N | 只关联，不关闭>
任务源特有指令：
- assigned-issues：从最新 origin/<target> 建分支；可关闭时 PR 写 Closes #N。
- issue-comments：PR 永不写 Closes；反馈声称回归时先补失败回归用例。
- branch-sync：直接解决所有冲突；同步后 push 到集成分支并首笔开草稿 PR；目标分支只经 PR 合并；apiIntegration=<required|skip>；复用同一 PR。
规则：
- 第一次可提交的改动立即 commit + push 工作分支 + 开草稿 PR；之后每次提交都推到同一 PR。目标分支只经 PR 合并，不要直接 push <target>。
- 只跑证明本次改动的窄检查；E2E、页面回归、全量回归、静态检查归验收者。
- 不通过跳过/删除/禁用测试让门禁变绿。
- 遇到冲突、缺包、缺环境变量先自行解决；按自愈阶梯处理。
- 卡点：同一错误三遍、缺权限/凭证、破坏性数据风险、需要产品决策 → 带命令、错误、尝试记录上报。
完成时报告：改了什么、命令与结果、PR 链接、剩余风险。
```

## 验收者任务模板

```text
角色：验收者（Verifier）
工作项：<id、原文链接>
任务源：<assigned-issues | issue-comments | branch-sync>
PR：<n>，先拉取并确认 head <sha>
工作目录：<独立 worktree>
环境预检：先跑 <testing.commands.preflight>（若有）；否则验证 DB URL/运行时/工具。
按 diff 定范围：git diff --name-only origin/<target>...HEAD；命中 <testing.fullRegressionPaths> 才跑全量，否则跑 <testing.commands.targeted>。
先估时：预计全量回归超过 <testing.maxRunSeconds> 秒时，不直接开跑；分批或记 gap 并上报。
门禁：
1. 静态：<command>
2. 真库页面回归：<browser>，端口从 [10001,10010] 租用，数据库 <env var>
3. 回归：命中全量路径时 <testing.commands.regression>，否则 <testing.commands.targeted>
4. 任务源特有：
   - branch-sync：确认 head 含最新 origin/<source> 和 origin/<target>；落后则要求先同步。
   - issue-comments：对「未修复/未完成/回归」先在 <regressionDir> 写失败用例，推到 PR，再交给实现者。issue/PR 的「已修复」状态不覆盖 QA 的回归报告；以可复现失败为准。
证据格式：命令、通过/失败数、环境、head SHA
规则：过期/跳过/禁用不算绿；外部缺口只限远程终止错误或缺失的凭证；本地缺工具先装。
完成时报告：每个门禁的证据、失败的精确命令、下一步交给谁。
```

## 发布者任务模板

```text
角色：发布者（Releaser）
工作项：<id>
PR：<n>
步骤：
1. 确认 head 含最新 origin/<target>，否则先同步并重跑受影响门禁。
2. gh pr ready <n>
3. gh pr merge <n> --squash --delete-branch（按配置）；该工作项门禁全绿即可合并，不等其他工作项。
4. 按任务源记账：
   - assigned-issues：可关闭 issue 评论 PR 号和摘要；汇总 issue 只评论。
   - issue-comments：只评论，不关闭 issue。
   - branch-sync：只评论合并结果和 PR 链接。
失败：带确切错误回到实现者/验收者重试；无法解决则上报。
完成时报告：合并提交、每个门禁的证据摘要、记账结果。
```

## 部署者任务模板

```text
角色：部署者（Deployer）
工作项：<id>
目标分支：<target>，合并提交 <sha>
步骤：
1. deploy.perItem=true 时，该工作项合并后立即部署；false 时按轮次批量部署。
2. 按顺序部署：<env: command -> verify>
3. 等待完成，验证部署 SHA 或健康探针。
4. 记录每个环境的命令、部署版本、结果。
失败：带确切错误诊断、重试；无法解决则上报。不要在没有用户同意时把部署缺口记为通过。
完成时报告：每个环境的命令、部署 SHA/版本、验证结果、残余风险。
```

## 监督

- 巡检者是单个常驻会话，复用同一会话；不要每个 tick 新开 session，也不要留下旧会话耗资源。
- 每个 tick 读取运行中 worker 的输出；保存 cursor，只看新增。
- 停住判定：停在确认/提问超过 10 分钟；连续两轮无新输出且无活动迹象（状态栏静止、无工具调用、无 token 增长）。读 tail 快照做 diff；仅 cursor 不变不算停住，因为本机 cursor 可能不动。
- 从输出内容判断，不要只看 cursor。Claude TUI 可能在思考、流式输出或跑工具时保持 cursor 静止；那是进展。
- 提醒一次；仍无进展则按 `maxAutofixAttempts` 暂停并上报。
- 角色交接按 [唯一写入者](supervision.md) 冻结旧写入、保存现场、确认新角色后更新 handle。资源保留至交付或终止，按下节回收。新角色仍用 `new-child` 挂在同一棵树下，不另开顶层。
- 安静轮次按已批准的汇报节奏处理。
- 监督在合并、失败或安静 tick 后都不结束；只切换阶段（监督或巡检），不改变节奏。

## 清理

运行结束或工作项终止时：移除 worktree、释放端口、按配置删除已合并分支。不要删除用户或其他工作项的资源。

回收前确认：工作已推送到远端、PR/合并记录已写入状态；向用户说明删了什么、留了什么，不要声称会「自动消失」。

「收拢」不是清理：收拢只把工作区挂回树上，不删除、不释放端口。只有交付或终止才执行本节。

## 门槛

合并门槛只由用户或配置决定。协调者不得用临时协调消息、临时豁免或降低门槛来推进；门槛冲突上报用户裁定，不自行降级。
