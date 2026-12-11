# 配置

项目配置是事实源。首次运行生成，之后复用；只为缺失或漂移的值提问。

## 文件与优先级

| 文件 | 用途 | 是否提交 |
| --- | --- | --- |
| `.claude/pipelines/delivery-loop/config.json` | 项目配置 | 可提交（不含密钥） |
| `.claude/pipelines/delivery-loop/state.json` | 巡检游标、工作项、端口租约、计划哈希 | 不提交 |
| `~/.claude/pipelines/delivery-loop/defaults.json` | 跨项目默认（引擎、模型、间隔、端口池等） | 不提交 |

优先级：项目配置 > 全局默认 > 内置默认。密钥只从环境变量读取。

## 推荐默认

如果用户不想逐项配置，采用这套默认，只确认四项：`branches.target`、触发源、静态命令、回归命令；没有部署时明确同意跳过。

| 字段 | 默认 |
| --- | --- |
| `triggers.patrolIntervalMinutes` | `10` |
| `triggers.assignee` | `@me` |
| `triggers.ignoreLabels` | `["needs-info", "wontfix", "duplicate"]` |
| `roles.fixer.engine` | `auto`（Orca Codex → Claude 子 agent → 内联） |
| `roles.fixer.harness` | `codex` |
| `roles.fixer.model` | `auto`（预检时解析为宿主当前 medium 模型） |
| `roles.fixer.effort` | `medium` |
| `roles.fixer.skills.bug` | `systematic-debugging` |
| `roles.fixer.skills.feature` | `implement-spec` |
| `testing.database` | `real` |
| `testing.browser` | `ego-browser` |
| `testing.portRange` | `[10001, 10010]` |
| `testing.regressionDir` | `tests/regression` |
| `pr.draft` | `true` |
| `pr.deleteBranch` | `true` |
| `guardrails.maxConcurrentWorkItems` | `3` |
| `guardrails.maxAutofixAttempts` | `3` |
| `guardrails.confirmEachRun` | `true` |

`model: auto` 不是猜测：派发前必须用宿主的 agent/model catalog 解析出具体模型和 effort，并在计划里展示；解析失败就停下来问用户。`effort: medium` 对应原工作流的 Codex Medium。

## Schema

| 字段 | 必填 | 含义 |
| --- | --- | --- |
| `version` | no | 配置版本，当前 `1`。 |
| `project.owner` / `project.repo` | no | 自动探测；用于校验当前仓库。 |
| `branches.target` | yes | PR 的 base 分支，也是合并和部署的目标分支。 |
| `branches.workPrefix.fix` | no | 修复分支前缀，默认 `fix/`。 |
| `branches.workPrefix.feature` | no | 需求分支前缀，默认 `feat/`。 |
| `triggers.patrolIntervalMinutes` | no | 巡检间隔，默认 `10`。 |
| `triggers.assignedIssues` | no | 是否巡检 `--assignee @me` 的 open issues，默认 `true`。 |
| `triggers.assignee` | no | 分配人，默认 `@me`。 |
| `triggers.feedbackIssue` | no | 收集 QA/实测反馈评论的 issue 号；没有则 `null`。 |
| `triggers.ignoreLabels` | no | 跳过的标签，默认 `needs-info`、`wontfix`、`duplicate`。 |
| `triggers.rollupIssues` | no | 汇总型 issue 号；这些 issue 永不写 `Closes`，合并后只评论。 |
| `roles.fixer.engine` | no | `auto`、`orca`、`claude` 或 `inline`，默认 `auto`。 |
| `roles.fixer.harness` | yes（非 inline） | 运行器，例如 `codex`。 |
| `roles.fixer.model` | no | 模型；`auto` 表示由宿主 catalog 解析。 |
| `roles.fixer.effort` | yes（非 inline） | 推理强度，默认 `medium`。 |
| `roles.fixer.skills.bug` | no | 修 bug 时加载的技能，默认 `systematic-debugging`。 |
| `roles.fixer.skills.feature` | no | 做需求时加载的技能，默认 `implement-spec`。 |
| `roles.verifier.engine` | no | 验收者引擎，默认 `auto`。 |
| `roles.releaser.engine` | no | 发布者引擎，默认 `inline`。 |
| `testing.database` | yes | 必须是 `real`；页面回归禁用 mock。 |
| `testing.databaseUrlEnv` | no | 测试数据库 URL 的环境变量名，默认 `TEST_DATABASE_URL`。 |
| `testing.browser` | yes | 页面回归工具，默认 `ego-browser`；可换 `playwright`。 |
| `testing.portRange` | no | 固定端口池，默认 `[10001, 10010]`。 |
| `testing.commands.install` | no | 新 worktree 安装/链接依赖的命令。 |
| `testing.commands.static` | yes | lint/typecheck/build 等静态检查命令。 |
| `testing.commands.regression` | yes | 全量回归命令。 |
| `testing.regressionDir` | yes | 回归用例目录，默认 `tests/regression`。 |
| `pr.draft` | no | 首次 PR 是否草稿，默认 `true`。 |
| `pr.deleteBranch` | no | 合并后是否删除分支，默认 `true`。 |
| `deploy.environments` | yes | 环境数组；每项含 `name`、`command`、`verify`。空数组表示跳过部署，但计划里必须有用户明确同意。 |
| `guardrails.maxConcurrentWorkItems` | no | 并发工作项上限，默认 `3`。 |
| `guardrails.maxAutofixAttempts` | no | 同一工作项自愈尝试上限，默认 `3`。 |
| `guardrails.confirmEachRun` | no | 每次运行前是否过计划审阅门，默认 `true`。 |

## 自动探测

先探测，再把结果作为提议给用户确认；不要把探测值直接当成已确认配置。

```bash
git config remote.origin.url
git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null || true
gh repo view --json nameWithOwner,defaultBranchRef
gh auth status
```

- **命令**：读 `package.json` 的 `scripts`、`Makefile`、`pyproject.toml`、`composer.json`、`.github/workflows/*.yml`。`static` 优先取 lint/typecheck/build；`regression` 优先取 test/e2e；`install` 按锁文件选择包管理器。
- **浏览器**：检测 `ego-browser` 是否可用；否则提议 `playwright`。
- **数据库**：查找 `TEST_DATABASE_URL`、`.env.test`、测试库文档；没有就询问。
- **部署**：查找 `vercel.json`、`fly.toml`、`render.yaml`、`Dockerfile`、部署 workflow 或 Makefile target；只提议候选，命令和验证方式要用户确认。
- **派发引擎**：`TERM_PROGRAM=Orca` 或任一 `ORCA_*` 变量 → Orca；否则 → Claude Code 子 agent；仍不可用 → 内联。
- **tracker**：默认 GitHub + `gh`。其他 tracker 没有适配器时停下来问用户，不要静默替换。

## 首次询问

一次问完，不要逐字段打断。推荐消息形状：

> 我已经探测到以下配置，准备用推荐默认：
>
> - 目标分支：`<target>`；工作分支：`fix/`、`feat/`
> - 触发源：分配给我的 open issues；反馈 issue：`<number 或 无>`
> - 巡检间隔：10 分钟
> - 修复者：Orca Codex（Medium），不可用时 Claude 子 agent
> - 验收：真实测试数据库 + `ego-browser`，端口 `10001–10010`
> - 静态检查：`<command>`；全量回归：`<command>`
> - 部署：`<alpha/test 命令与验证方式，或 无>`
>
> 需要你确认：1) 目标分支；2) 反馈 issue 号（没有就说无）；3) 静态和回归命令是否可用；4) 部署环境，或明确同意跳过。其余用默认。

只写用户确认的值。所有字段都有默认或探测来源时，不要为了“完整”而逐项追问。

## 状态

`state.json` 不提交，结构示例：

```json
{
  "approvedPlanHash": "sha256:...",
  "lastPatrolAt": "2026-12-11T16:00:00Z",
  "feedbackCursor": {
    "681": {"lastCommentId": "IC_kwDO...", "lastSeenAt": "2026-12-11T15:50:00Z"}
  },
  "items": {
    "issue-123": {
      "source": "assigned",
      "kind": "bug",
      "status": "dispatched",
      "branch": "fix/123-login-error",
      "pr": 45,
      "worktree": "/abs/path",
      "attempts": 1,
      "reason": ""
    }
  },
  "portLeases": {"10001": "issue-123"}
}
```

状态值：`new`、`dispatched`、`pr_open`、`verifying`、`blocked`、`merged`、`deployed`、`ignored`。写状态在派发之前完成，保证同一 tick 重跑不会重复派发。

`approvedPlanHash` 是对用户批准的计划文本做 SHA-256 的结果；计划变化时更新哈希并重新过计划审阅门。同一哈希恢复运行时不重复询问。

## 漂移检查

后续运行只检查这些，并只为失败项提问：

- 配置能解析，必填项齐全；
- `origin/<target>` 存在；
- 静态/回归命令的首个可执行文件在 `PATH`；
- `gh auth status` 通过；
- 端口租约没有过期或冲突；
- 记录的工作项 worktree 仍然存在；不存在时重建，不重用旧目录。

## 密钥与数据边界

- 配置只存环境变量名，例如 `TEST_DATABASE_URL`；值在派发时注入角色会话。
- 测试数据库允许 truncate；禁止 drop 数据库、修改共享/生产数据、在临时 DDL 库之外改 schema。
- 仓库受保护分支不能被绕过；遇到保护规则时上报，不 force push 到受保护分支。

## 示例

```json
{
  "version": 1,
  "project": {"owner": "acme", "repo": "shop"},
  "branches": {
    "target": "main",
    "workPrefix": {"fix": "fix/", "feature": "feat/"}
  },
  "triggers": {
    "patrolIntervalMinutes": 10,
    "assignedIssues": true,
    "assignee": "@me",
    "feedbackIssue": 681,
    "ignoreLabels": ["needs-info", "wontfix", "duplicate"],
    "rollupIssues": [681]
  },
  "roles": {
    "fixer": {
      "engine": "auto",
      "harness": "codex",
      "model": "auto",
      "effort": "medium",
      "skills": {"bug": "systematic-debugging", "feature": "implement-spec"}
    },
    "verifier": {"engine": "auto", "harness": "claude", "model": "auto", "effort": "medium"},
    "releaser": {"engine": "inline"}
  },
  "testing": {
    "database": "real",
    "databaseUrlEnv": "TEST_DATABASE_URL",
    "browser": "ego-browser",
    "portRange": [10001, 10010],
    "commands": {
      "install": "pnpm install --frozen-lockfile",
      "static": "pnpm lint && pnpm typecheck && pnpm build",
      "regression": "pnpm test:e2e && pnpm test"
    },
    "regressionDir": "tests/regression"
  },
  "pr": {"draft": true, "deleteBranch": true},
  "deploy": {
    "environments": [
      {"name": "alpha", "command": "pnpm deploy:alpha", "verify": "pnpm verify:alpha"},
      {"name": "test", "command": "pnpm deploy:test", "verify": "pnpm verify:test"}
    ]
  },
  "guardrails": {
    "maxConcurrentWorkItems": 3,
    "maxAutofixAttempts": 3,
    "confirmEachRun": true
  }
}
```
