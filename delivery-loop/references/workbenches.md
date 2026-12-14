# Workbench 适配器

解析顺序：环境优先，配置其次，Orca 兜底。

1. `HERDR_ENV=1` → Herdr。
2. `TERM_PROGRAM=Orca` 或任一 `ORCA_*` 环境变量 → Orca。
3. 配置中的 `workbench` → 该适配器。
4. 否则 → Orca。

运行 `python3 scripts/detect_workbench.py <project-root> --workflow <workflow>` 应用这个顺序。结果既不是 `orca` 也不是 `herdr` 时，停下来问用户如何派发；不要静默替换成 Orca。

每个适配器必须支持：启动角色、下发任务、等待完成或阻塞、读取结果、接收运行中角色的上行报告、监督并报告停住、角色交接后重新指向、巡检者跨轮常驻、只清理自己创建的资源。

## Orca

- **预检（派发前）：** 读角色将运行的那台主机的 catalog，使用派发时相同的 worktree selector。本机通常是 `--worktree path:<project-root>`；`active`/`current` 依赖调用者所在工作区，在工作区外会返回 `selector_not_found`。远程主机传该工作区的显式 selector，配对服务器用 `--environment <id>`。

  ```bash
  orca agent installed --worktree <selector> --json
  orca agent models --agent <harness> --worktree <selector> --json
  ```

  `harness` 映射到 `result.agents[].id`，`model` 映射到 `result.models[].id`，`effort` 映射到 `result.models[].efforts[].value`。catalog 是权威：只有宿主列出的 provider 模型 ID 才合法，简写通常不是。catalog 没有的值要报告，不要近似。`model_catalog_unavailable` 表示 harness 没有 catalog；把 `model` 和 `effort` 报告为未验证，让用户确认。

  catalog 证明值存在，不证明启动后的进程使用了它。启动后读终端，确认状态栏显示配置的模型、effort 和 full-access 模式。Codex 可能静默忽略 `--model` 并回退到另一个模型；用配置覆盖传值（`-c model="..." -c model_reasoning_effort="..."`）并重新启动，直到状态栏匹配。

- **派发（必须走 `/orchestration`）：** Orca 下所有角色都通过 `/orchestration` 的 `worker-start` 启动成受管 worker，不绕过它直接拼裸 worker/terminal 命令。手工 `terminal create` 后手敲 agent 不算编排：没有 Task/Dispatch、没有技能、上行通道也不可靠。确保派发方 agent 能加载 `/orchestration` 和 `orca-cli`；缺失时先安装/链接再派发。用 `/orchestration` 的 Run/Task 作为编排树骨架：整轮闭环一个 Run，每个工作项或阶段建 Task，角色 worker 挂到对应 Task 下；每个 worker 用 `--worktree new-child --name <role>` 创建子工作区。调度者是根，所有角色都是同一棵树的后代。按需创建：只为当前工作项启动所需角色，不预建未使用的角色。禁止 `new-top-level` 和 `--no-parent`，禁止把角色平铺成同级顶层 worker/workspace；需要子 worker 的角色继续用 `new-child` 挂在自己下面。树的根是调度者当前工作区，不要把某个项目名写死成根。实现者和验收者仍是两个独立的子 worktree。已存在的 worktree 需要收拢时，用 `--parent-worktree path:<orchestrator workspace>` 挂回树，不删除；只有交付或终止才回收，回收前确认已推送且 PR/合并记录已写入状态。`/orchestration` 不可用或 `worker-start` 失败时，带 `failedStage` 停下来报告，不要退回裸 CLI 或平铺启动。

  终端角色用 full-access、非交互模式启动，避免 sandbox 或审批提示卡住；用户要求或 harness 支持时启用 yolo/no-approval（例如 Codex 的 `--dangerously-bypass-approvals-and-sandbox`）。

  终端角色把任务写到临时文件，用命令替换传入；内联多行提示含引号、反引号或 `$` 会被 shell 破坏：

  ```bash
  orca terminal send --terminal <handle> --text "$(cat <task-file>)" --enter --wait-submit 30 --json
  ```

  没有 `--enter` 文本只停在输入框，永远不会提交。回执显示仍在排队，或读终端看到任务停在输入行时，带 `--enter` 重发；不要等一个从未投递的任务自己开始。每次发送后重读终端，确认状态是 `Working`，不是只确认投递；停在 idle 提示符的提示从未开始。

  这些终端命令只适用于用 `--surface terminal` 启动的角色。chat surface 的角色通过 `/orchestration` dispatch 或 `orca orchestration send` 下发，不要往它的输入框打字。

- **角色设置：** 按角色应用 `host`、`harness`、`model`、`effort`、`skills`。
- **上行汇报：** worker 用 `orca orchestration ask --question "<blocker>"`（Orca 唤醒协调者）或 `orca orchestration send --type escalation --priority high`；终端角色用 `orca orchestration send --type escalation --priority high --to <orchestrator handle>`。handle 必须是调度者真实的终端 handle（`term_…`），不能用 `orchestrator` 字面占位符。回报给主对话时按下一条核对实际目标。只留在 scrollback 里的阻塞不算已汇报。
- **回报给主对话：** 预检真实收件端。终端地址可能被重定向到发送者所在 Run。若已有经确认的独立报告 Run，可用 `orca orchestration send --to run:<report-id>`，再用 `orca orchestration inbox --run <report-id> --full --json` 只读核对同一条消息的 ID 和 `to_handle`。不消费对方消息，不切换工作 Run，不把报告箱当第二棵派工树。
- **漏巡：** 用 `orca automations runs --id <automation-id> --json` 分页覆盖上次成功点以来的记录。区分手动与计划触发，忙会话跳过、调度完成但无覆盖证据均按 [监督与恢复](supervision.md) 对账。
- **巡检者：** 保持一个常驻 worker/会话打开，用 Orca 调度器或 harness 的 loop 设施驱动 tick，使用预检过的 selector。每个 tick 复用同一会话，不用 `--fresh-session`，也不每 tick 新开 worker；旧会话要显式替换并回收。循环跨合并常驻，只切换阶段（监督或巡检），不改变节奏。
- **监督：** 流水线运行时，每 10 分钟轮询每个 `implementer`/`verifier`，部署时加 `deployer`。通过 `/orchestration` 启动的 worker 用 `orca orchestration worker-read --dispatch <dispatch_id>` 读取；不要通过终端读 worker，它可能是 chat。只有明确以终端形式挂在同一棵编排树下的角色，才用 `orca terminal list --worktree <selector> --json` 找到并用 `orca terminal read --terminal <handle> --json`（或 `--screen`）读取；复用 `nextCursor` 作为 `--cursor` 只读新增。提示符、`exited` 状态，或连续轮询无新输出**且**无可见活动（状态栏静止、无思考、无工具调用、无 token 增长）是停住；仅 `nextCursor` 不变不算，因为 Claude TUI 可能保持 cursor 静止但仍在工作；读 tail 快照做 diff，本机 cursor 可能根本不动。交接时按 [监督与恢复](supervision.md) 确认旧写入已停止、接收方已确认，再切换 handle。不要提前清理工作区。worker 用 `orca orchestration send --to dispatch:<id>` 通知；终端角色用 `orca orchestration send --to <orchestrator handle>`。
- **远程主机：** 在配置的 `host` 上启动；不要把本地 worker 当作等价物。远程 `--worktree` 读该工作区运行 agent 的主机（其 SSH/WSL 主机）上的 catalog；配对服务器预检需要 `--environment <id>`，派发需要 `--on <server>`。

## Herdr

任何控制命令前先确认在 Herdr 管理窗格内：

```bash
test "${HERDR_ENV:-}" = 1
```

失败时说明当前不在 Herdr 管理的窗格内并停止。不要在外部检查或控制 Herdr。

已安装的二进制是语法的权威。先 `herdr --help`，再查看相关分组 `herdr agent`、`herdr pane`、`herdr worktree`。从 JSON 响应读 ID 和状态，不要预测。

1. **开同级窗格**，在当前 tab 和工作目录，不抢焦点：

   ```bash
   herdr pane split --current --direction right --cwd "$PWD" --no-focus
   ```

   窄或高的窗格用 `down`。从 `.result.pane.pane_id` 读新窗格 ID。

2. **预检角色。** 运行 `herdr agent` 获取已安装 kind 列表（例如 `claude`、`codex`、`gemini`、`agy`、`opencode`），把 `harness` 映射到 kind。Herdr 没有统一 model catalog：harness CLI 能验证的就验证，验证不了的报告给用户，不要猜。没有匹配的 kind 或 CLI 时问用户。

3. **启动并下发任务：**

   ```bash
   herdr agent start <role> --kind <kind> --pane <pane-id> -- <agent-args...>
   herdr agent prompt <role> "$(cat <task-file>)" --wait --timeout 120000
   ```

   在 `<agent-args...>` 里传 harness 的 full-access、非交互标志（用户要求或支持时加 yolo/no-approval），避免审批提示卡住角色；启动后在状态行确认模型和 effort；CLI 级检查不能证明进程吃到了这些值。长提示通过文件用 `"$(cat <task-file>)"` 传入；内联多行文本含引号、反引号或 `$` 会被 shell 破坏。下发后读 agent，确认进入工作状态，不是只确认提示已投递。

4. **读取结果和阻塞：**

   ```bash
   herdr agent get <role>
   herdr agent read <role> --source recent-unwrapped --lines 120
   herdr agent wait <role> --until blocked --timeout 120000
   ```

   超时或 `agent_prompt_stalled` 不能证明提示从未投递。先检查，不要盲目重发。回答审批或问题对话框前问用户。

5. **用 worktree 隔离**，使用 `herdr worktree create|open|list|remove`；不要用裸 `git worktree` 辅助命令。每个写入角色一个 worktree；实现者和验收者永不共用。

6. **巡检者常驻：** 保持巡检者的窗格和 agent 存活，用 harness 的 loop/调度器驱动 tick。循环跨合并常驻，只切换阶段（监督或巡检），不改变节奏。把用户焦点留在调用窗格（`--no-focus`）。

7. **监督：** 流水线运行时，每 10 分钟用 `herdr agent get <role>` 和 `herdr agent read <role> --source recent-unwrapped --lines 120` 轮询每个运行中的角色。阻塞的提示、退出的 agent，或连续轮询无新输出**且**无可见活动（状态行静止、无思考、无工具调用、无 token 增长）是停住；仅读 cursor 不变不算。交接时替换存储的 role/handle，只读/通知新角色，永不轮询或通知旧角色。角色通过提示调度者的 role 或窗格向上汇报；只留在自己输出里的阻塞不算已汇报。

8. **远程主机：** 在目标主机上用其显式会话运行控制命令。ID 和 agent 名只在单个 Herdr server 内有效。

## 其他 workbench

新增适配器：

1. 定义唯一的检测信号（环境变量，和/或 `workbench` 配置回退），按解析顺序加进 `scripts/detect_workbench.py`。
2. 在本文件记录适配器，覆盖上面六项能力：启动、下发、等待/读取、监督、保活、清理。
3. 更新 `SKILL.md` 的解析顺序说明。

适配器不存在时，显式配置的未知 workbench 是停止条件，不是回退到 Orca 的理由。
