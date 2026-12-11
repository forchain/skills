# 派发、隔离与监督

## 引擎解析

顺序：

1. **Orca**：检测 `TERM_PROGRAM=Orca` 或任一 `ORCA_*` 环境变量。用 `orchestration` / `orca-cli` 技能获取当前版本的准确命令。
2. **Claude Code 子 agent**：使用 Agent 工具，`isolation: "worktree"`，`subagent_type: "general-purpose"`；任务提示就是角色提示。
3. **内联**：当前 agent 在独立 worktree 中执行；只在没有派发设施时使用，并在计划里说明。

`roles.fixer.engine` 可强制 `orca`、`claude` 或 `inline`。`auto` 按上述顺序解析。解析出的引擎、harness、model、effort 必须出现在计划里并预检；不匹配就停下来问，不要静默替换。

## Orca 预检与派发

预检用派发时相同的 worktree selector；本机通常用 `--worktree path:<project-root>`，不要用 `active`（在工作区外可能返回 `selector_not_found`）：

```bash
orca agent installed --worktree <selector> --json
orca agent models --agent <harness> --worktree <selector> --json
```

目录是权威：`harness` 取 `result.agents[].id`，`model` 取 `result.models[].id`，`effort` 取该模型的 `efforts[].value`。`model: auto` 解析为当前 medium 档；把解析结果写进计划让用户确认。`model_catalog_unavailable` 表示无法验证，报告并让用户确认。

启动后、发第一个任务前，读终端状态栏，确认模型、effort 和 full-access 模式与配置一致；回退到默认模型或停在审批模式，说明启动没吃到配置，要重新启动。

任务通过文件传递，避免多行引号被 shell 破坏：

```bash
orca terminal send --terminal <handle> --text "$(cat <task-file>)" --enter --wait-submit 30 --json
```

没有 `--enter` 文本只停在输入框。发送后读终端，确认进入 `Working`，而不是只确认“已投递”。

## Worktree 隔离

- 每个工作项一个全新 worktree，路径写入 state；结束后按配置清理。
- 修复者和验收者不共用 worktree；验收者测试的是已推送的 PR head，不是修复者本地未推送的改动。
- 新 worktree 只有被跟踪文件；先按项目文档安装/链接依赖（例如 `node_modules`、`.venv`），再跑检查。
- 测试环境变量在派发时注入角色会话，不写进配置、任务文件或提交。
- 不 checkout 目标分支本身；从 `origin/<target>` 建工作分支，避免 Git 同一分支多 worktree 冲突。
- 验收者如果要改回归用例，使用自己的 worktree，并把改动 push 到同一 PR 分支；不要和修复者同时写同一文件。需要串行时，先让修复者停止，再让验收者推用例。

## 修复者任务模板

```text
角色：修复者（Fixer）
工作项：<issue/反馈链接与摘要>
分类：bug | feature
必须加载：<systematic-debugging | implement-spec 或项目等效技能>
工作目录：<worktree>
base：origin/<target>
工作分支：<branch>
PR：草稿，base=<target>；非汇总 issue 正文含 Closes #N
规则：
- 第一次可提交的改动立即 commit + push + 开草稿 PR；之后每次提交都推到同一 PR。
- 只跑证明本次改动的窄检查；E2E、页面回归、全量回归、静态检查归验收者。
- 不通过跳过/删除/禁用测试让门禁变绿。
- 遇到冲突、缺包、缺环境变量先自行解决；按自愈阶梯处理。
- 卡点：同一错误三遍、缺权限/凭证、破坏性数据风险、需要产品决策 → 带命令、错误、尝试记录上报。
完成时报告：改了什么、命令与结果、PR 链接、剩余风险。
```

## 验收者任务模板

```text
角色：验收者（Verifier）
工作项：<issue/反馈链接>
PR：<n>，先拉取并确认 head <sha>
工作目录：<独立 worktree>
门禁：
1. 静态：<command>
2. 真库页面回归：<browser>，端口从 [10001,10010] 租用，数据库 <env var>
3. 全量回归：<command>
4. QA 反馈：对「未修复/未完成/回归」先在 <regressionDir> 写失败用例，推到 PR，再交给修复者
证据格式：命令、通过/失败数、环境、head SHA
规则：过期/跳过/禁用不算绿；外部缺口只限远程终止错误或缺失的凭证；本地缺工具先装。
完成时报告：每个门禁的证据、失败的精确命令、下一步交给谁。
```

## 发布者任务模板

```text
角色：发布者（Releaser）
PR：<n>
步骤：
1. 确认 head 含最新 origin/<target>，否则先同步并重跑受影响门禁。
2. gh pr ready <n>
3. gh pr merge <n> --squash --delete-branch（按配置）
4. 非汇总 issue 评论 PR 号与摘要；汇总 issue 只评论，不关闭。
5. 按顺序部署：<env: command -> verify>
6. 记录每个环境的命令、部署版本、验证结果。
失败：带确切错误回到修复者/发布者重试；无法解决则上报。
```

## 监督

- 每个 tick 读取运行中 worker 的输出；保存 cursor，只看新增。
- 停住判定：停在确认/提问超过 10 分钟；连续两个 tick 无新输出且无活动迹象（状态栏静止、无工具调用、无 token 增长）。仅 cursor 不变不算停住。
- 提醒一次；仍无进展则按 `maxAutofixAttempts` 暂停并上报。
- 角色交接时更新 handle；只监督新角色，不再轮询旧角色。
- 安静 tick 不汇报。

## 清理

运行结束或工作项终止时：移除 worktree、释放端口、按配置删除已合并分支。不要删除用户或其他工作项的资源。
