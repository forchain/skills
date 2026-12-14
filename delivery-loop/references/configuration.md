# 配置

项目配置是事实源。首次运行生成，之后复用；只为缺失或漂移的值提问。

## 文件与优先级

| 文件 | 用途 | 是否提交 |
| --- | --- | --- |
| `.claude/pipelines/<workflow>/config.json` | 项目配置 | 可提交（不含密钥） |
| `.claude/pipelines/<workflow>/state.json` | 巡检游标、分支基线、工作项、端口租约、计划哈希 | 不提交 |
| `~/.claude/pipelines/<workflow>/defaults.json` | 跨项目默认（引擎、模型、间隔、端口池等） | 不提交 |

`<workflow>` 默认 `delivery-loop`。优先级：项目配置 > 全局默认 > 内置默认。密钥只从环境变量读取。

## 推荐默认

如果用户不想逐项配置，采用这套默认，只确认四项：`branches.target`、启用的任务源及其参数、静态命令、回归命令；没有部署时明确同意跳过。

| 字段 | 默认 |
| --- | --- |
| `workbench` | `orca`（仅当环境检测不到时使用） |
| `branches.workPrefix.fix` | `fix/` |
| `branches.workPrefix.feature` | `feat/` |
| `branches.integrationPrefix` | `ci-` |
| `sources[].intervalMinutes` | `assigned-issues` / `issue-comments` 为 `10`，`branch-sync` 为 `60` |
| `sources[assigned-issues].assignee` | `@me` |
| `sources[assigned-issues].ignoreLabels` | `["needs-info", "wontfix", "duplicate"]` |
| `sources[branch-sync].apiIntegration` | `required` |
| `roles.orchestrator.engine` | `inline` |
| `roles.inspector.engine` | `auto` |
| `roles.inspector.keepOpen` | `true` |
| `roles.implementer.engine` | `auto`（Orca → Herdr → Claude 子 agent → 内联） |
| `roles.implementer.harness` | `codex` |
| `roles.implementer.model` | `auto`（预检时解析为宿主当前 medium 模型） |
| `roles.implementer.effort` | `medium` |
| `roles.implementer.skills.bug` | `systematic-debugging` |
| `roles.implementer.skills.feature` | `implement-spec` |
| `roles.verifier.engine` | `auto` |
| `roles.verifier.harness` | `claude` |
| `roles.releaser.engine` | `inline` |
| `roles.deployer.engine` | `inline` |
| `testing.database` | `real` |
| `testing.browser` | `ego-browser` |
| `testing.maxRunSeconds` | `0`（不限；项目文档有时按文档设置） |
| `testing.portRange` | `[10001, 10010]` |
| `testing.regressionDir` | `tests/regression` |
| `testing.commands.preflight` | `""`（无预检命令；仍手工验证 DB URL/运行时/工具） |
| `testing.commands.targeted` | `""`（未命中全量路径时跑受影响测试） |
| `testing.fullRegressionPaths` | `[]`（总是全量；配置后只在命中路径时全量） |
| `pr.draft` | `true` |
| `deploy.perItem` | `true`（每个工作项合并后立即部署） |
| `pr.deleteBranch` | `true` |
| `guardrails.maxConcurrentWorkItems` | `3` |
| `guardrails.maxAutofixAttempts` | `3` |
| `guardrails.confirmEachRun` | `true` |
| `guardrails.supervisionPollMinutes` | `10` |

`model: auto` 不是猜测：派发前必须用宿主的 agent/model catalog 解析出具体模型和 effort，并在计划里展示；解析失败就停下来问用户。

## Schema

| 字段 | 必填 | 含义 |
| --- | --- | --- |
| `version` | no | 配置版本，当前 `2`。 |
| `project.owner` / `project.repo` | no | 自动探测；用于校验当前仓库。 |
| `workbench` | no | 环境检测不到时的回退适配器：`orca` 或 `herdr`。 |
| `branches.target` | yes | PR 的 base 分支，也是合并和部署的目标分支。 |
| `branches.workPrefix.fix` | no | 修复分支前缀，默认 `fix/`。 |
| `branches.workPrefix.feature` | no | 需求分支前缀，默认 `feat/`。 |
| `branches.integrationPrefix` | no | 集成分支前缀，默认 `ci-`。 |
| `sources` | yes | 任务源数组，至少一个 `enabled: true`。 |
| `sources[].type` | yes | `assigned-issues`、`issue-comments` 或 `branch-sync`。 |
| `sources[].enabled` | no | 默认 `true`。 |
| `sources[].intervalMinutes` | no | 该源的巡检间隔。 |
| `sources[assigned-issues].assignee` | no | 分配人，默认 `@me`。 |
| `sources[assigned-issues].ignoreLabels` | no | 跳过的标签。 |
| `sources[assigned-issues].rollupIssues` | no | 汇总型 issue 号；这些 issue 永不写 `Closes`。 |
| `sources[issue-comments].issues` | yes（启用时） | 监视评论的 issue 号数组。 |
| `sources[issue-comments].ignoreAuthors` | no | 跳过的评论作者，例如机器人。 |
| `sources[branch-sync].source` | yes（启用时） | 需要持续集成进来的源分支。 |
| `sources[branch-sync].apiIntegration` | no | `required`（默认）或 `skip`。 |
| `roles` | yes | 六个角色对象都必须存在：`orchestrator`、`inspector`、`implementer`、`verifier`、`releaser`、`deployer`。 |
| `roles.orchestrator.engine` | no | 默认 `inline`。 |
| `roles.inspector.engine` | no | 默认 `auto`；必须常驻。 |
| `roles.inspector.harness / model / effort` | yes（非 inline） | 与实现者相同；巡检者必须 `keepOpen`。 |
| `roles.inspector.keepOpen` | no | 默认 `true`；巡检与监督会话保持打开。 |
| `roles.implementer.engine` | no | `auto`（默认）、`orca`、`herdr`、`claude` 或 `inline`。 |
| `roles.implementer.harness` | yes（非 inline） | 运行器，例如 `codex`。 |
| `roles.implementer.model` | no | 模型；`auto` 表示由宿主 catalog 解析。 |
| `roles.implementer.effort` | yes（非 inline） | 推理强度，默认 `medium`。 |
| `roles.implementer.skills.bug` | no | 修 bug 时加载的技能。 |
| `roles.implementer.skills.feature` | no | 做需求时加载的技能。 |
| `roles.verifier.*` | yes（非 inline） | 与实现者相同的字段；默认 `harness: claude`。 |
| `roles.releaser.*` / `roles.deployer.*` | yes（对象） | 角色对象必须存在；`engine` 默认 `inline`；需要隔离时配置 `harness`、`model`、`effort`。 |
| `testing.database` | yes | 必须是 `real`；页面回归禁用 mock。 |
| `testing.databaseUrlEnv` | no | 测试数据库 URL 的环境变量名，默认 `TEST_DATABASE_URL`。 |
| `testing.browser` | yes | 页面回归工具，默认 `ego-browser`；可换 `playwright`。 |
| `testing.pageRegression` | no | 是否需要页面回归，默认 `true`；无页面项目可明确设为 `false`。 |
| `testing.portRange` | no | 固定端口池，默认 `[10001, 10010]`。 |
| `testing.commands.install` | no | 新 worktree 安装/链接依赖的命令。 |
| `testing.commands.static` | yes | lint/typecheck/build 等静态检查命令。 |
| `testing.commands.regression` | yes | 全量回归命令。 |
| `testing.commands.preflight` | no | 环境预检命令：DB URL 形态、运行时版本、工具/PATH。 |
| `testing.commands.targeted` | no | 未命中全量路径时的定向测试命令。 |
| `testing.fullRegressionPaths` | no | 命中这些路径才跑全量回归；默认 `[]` 表示总是全量。 |
| `testing.maxRunSeconds` | no | 单次测试/回归的时间预算（秒）；`0` 表示不限。预计超过时先分批或记 gap。 |
| `testing.regressionDir` | yes | 回归用例目录，默认 `tests/regression`。 |
| `pr.draft` | no | 首次 PR 是否草稿，默认 `true`。 |
| `pr.deleteBranch` | no | 合并后是否删除分支，默认 `true`。 |
| `deploy.environments` | yes | 环境数组；每项含 `name`、`command`、`verify`。空数组表示跳过部署，须有用户明确同意并记录 `deploy.skipApproved=true`。 |
| `deploy.perItem` | no | 默认 `true`：每个工作项合并后立即部署；`false` 表示按轮次批量部署。 |
| `guardrails.maxConcurrentWorkItems` | no | 并发工作项上限，默认 `3`。 |
| `guardrails.maxAutofixAttempts` | no | 同一工作项自愈尝试上限，默认 `3`。 |
| `guardrails.confirmEachRun` | no | 旧配置兼容字段；不得因此扩大授权，已批准且有效的范围恢复时无需重批。 |
| `guardrails.supervisionPollMinutes` | no | 运行中角色的监督间隔，默认 `10`。 |

## 自动探测

先探测，再把结果作为提议给用户确认；不要把探测值直接当成已确认配置。

```bash
git config remote.origin.url
git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null || true
gh repo view --json nameWithOwner,defaultBranchRef
gh auth status
```

- **身份**：只从 `gh auth status` 和 `git config remote.origin.url` 读取；不要把项目文档里的名字、作者过滤或负责人当成当前操作者。`assignee` 默认 `@me`，需要固定账号时由用户明确配置。
- **环境**：先跑 `testing.commands.preflight`（若有）；否则验证 DB URL 能被项目自身的派生逻辑解析、运行时版本满足 `engines`、测试工具在 `PATH`。一次性实例准备写成脚本或配置命令，不靠手工。
- **命令**：读 `package.json` 的 `scripts`、`Makefile`、`pyproject.toml`、`composer.json`、`.github/workflows/*.yml`。`static` 优先取 lint/typecheck/build；`regression` 优先取 test/e2e；`install` 按锁文件选择包管理器。
- **浏览器**：检测 `ego-browser` 是否可用；否则提议 `playwright`。
- **数据库**：查找 `TEST_DATABASE_URL`、`.env.test`、测试库文档；没有就询问。
- **部署**：查找 `vercel.json`、`fly.toml`、`render.yaml`、`Dockerfile`、部署 workflow 或 Makefile target；只提议候选，命令和验证方式要用户确认。
- **任务源**：读 `AGENTS.md`/`CLAUDE.md`、issue 模板、分支约定；默认提议 `assigned-issues`，用户明确提到反馈 issue 时加 `issue-comments`，项目有长期原型分支时加 `branch-sync`。
- **workbench**：`HERDR_ENV=1` → Herdr；`TERM_PROGRAM=Orca` 或任一 `ORCA_*` 变量 → Orca；否则用配置或默认 Orca。
- **tracker**：默认 GitHub + `gh`。其他 tracker 没有适配器时停下来问用户，不要静默替换。

## 旧配置迁移

默认标识下先同时探测两个配置路径；仅存在一个时原地复用其配置与状态，不按目录名判断 schema。两者并存时展示差异并暂停，待用户选择，禁止静默覆盖。旧 schema 按映射预览并确认后迁移；保留全局默认、自定义标识、游标和在途工作项。

| 旧位置 | 新位置 |
| --- | --- |
| `.claude/pipelines/autonomous-delivery-loop/config.json` 或早期同名配置 | 原位复用，必要时确认迁移 |
| `workflows/<name>/roles.json` | `.claude/pipelines/<workflow>/config.json` |

| 旧字段 | 新字段 |
| --- | --- |
| `triggers.patrolIntervalMinutes` | 各 source 的 `intervalMinutes` |
| `triggers.assignedIssues` / `assignee` / `ignoreLabels` / `rollupIssues` | `sources[]` 中 `type: assigned-issues` 的对应字段 |
| `triggers.feedbackIssue` | `sources[]` 中 `type: issue-comments` 的 `issues: [<number>]` |
| `branches.source` + `pipeline.apiIntegration` | `sources[]` 中 `type: branch-sync` 的 `source` 和 `apiIntegration` |
| `branches.target` | `branches.target` |
| `roles.fixer` | `roles.implementer` |
| `roles.verifier` | `roles.verifier` |
| `roles.releaser` | `roles.releaser` |
| CAI `developer` | `roles.implementer` |
| CAI `tester_pr` | 门禁部分归 `roles.verifier`，PR/合并部分归 `roles.releaser` |
| CAI `devops` | `roles.deployer` |
| CAI `inspector` | `roles.inspector` |
| `workbench` | `workbench` |
| `state.baselineFile` | 折叠进 `state.json` 的 `sources["branch-sync:<source>"].baseline` |
| `testing`、`pr`、`deploy`、`guardrails` | 原样保留 |

迁移只写用户确认后的结果，不静默覆盖旧文件；旧文件保留，由用户决定何时删除。

## 首次询问

一次问完，不要逐字段打断。推荐消息形状：

> 我已经探测到以下配置，准备用推荐默认：
>
> - 目标分支：`<target>`；工作分支：`fix/`、`feat/`；集成分支：`ci-<target>`
> - 任务源：分配给我的 open issues；反馈 issue：`<numbers 或 无>`；分支持续集成：`<source 或 无>`
> - 巡检间隔：issue/评论 10 分钟，分支 60 分钟
> - 实现者：Orca Codex（Medium），不可用时 Claude 子 agent
> - 验收：真实测试数据库 + `ego-browser`，端口 `10001–10010`
> - 静态检查：`<command>`；全量回归：`<command>`
> - 部署：`<环境命令与验证方式，或 无>`
>
> 需要你确认：1) 目标分支；2) 启用哪些任务源及参数；3) 静态和回归命令是否可用；4) 部署环境，或明确同意跳过。其余用默认。

只写用户确认的值。所有字段都有默认或探测来源时，不要为了“完整”而逐项追问。有安全推荐默认时直接采用并继续；拿不准先查项目文档/ADR；只有确实需要用户决策的值才问。

## 状态

`state.json` 不提交，结构示例：

```json
{
  "approvedPlanHash": "sha256:...",
  "policy": {
    "deployPerItem": true,
    "maxRunSeconds": 0,
    "treeRoot": "<orchestrator workspace>"
  },
  "sources": {
    "branch-sync:prototype": {
      "lastPatrolAt": "2026-12-11T16:00:00Z",
      "baseline": {"source": "3f2a1c", "target": "9b7d4e"},
      "integratedSource": "<sha>"
    },
    "assigned-issues": {
      "lastPatrolAt": "2026-12-11T16:00:00Z",
      "seen": {"123": "2026-12-11T15:40:00Z"}
    },
    "issue-comments:123": {
      "processedCommentIds": ["IC_kwDO..."],
      "lastSeenAt": "2026-12-11T15:50:00Z"
    }
  },
  "items": {
    "assigned:123": {
      "source": "assigned-issues",
      "kind": "bug",
      "lifecycle": "ephemeral",
      "status": "dispatched",
      "branch": "fix/123-login-error",
      "pr": 45,
      "worktree": "/abs/path",
      "attempts": 1,
      "reason": ""
    },
    "branch:prototype": {
      "source": "branch-sync",
      "kind": "integration",
      "lifecycle": "persistent",
      "status": "pr_open",
      "branch": "ci-main",
      "pr": 46,
      "worktree": "/abs/path",
      "attempts": 0,
      "reason": ""
    }
  },
  "portLeases": {"10001": "assigned:123"}
}
```

状态值：`new`、`dispatched`、`pr_open`、`verifying`、`blocked`、`merged`、`deployed`、`ignored`。写状态在派发之前完成，保证同一 tick 重跑不会重复派发。

状态可以记录本轮生效的策略快照（例如 `deployPerItem`、`maxRunSeconds`、解析后的模型和树根），用于恢复和漂移检查；不要把密钥或凭证写进状态。

`approvedPlanHash` 是对用户批准的计划文本做 SHA-256 的结果；授权范围实质变化时重新批准；同一有效授权恢复时不重复询问。还须记录身份、项目、权限、环境、风险边界与期限，核验撤销及过期。

## 漂移检查

后续运行只检查这些，并只为失败项提问：

- 配置能解析，必填项齐全；
- `origin/<target>` 和已启用的源分支存在；
- 静态/回归命令的首个可执行文件在 `PATH`；
- `gh auth status` 通过；
- workbench 适配器可用；角色 harness/model 在 catalog 中；
- 端口租约没有过期或冲突；
- 记录的工作项 worktree 仍然存在；不存在时重建，不重用旧目录。

## 密钥与数据边界

- 配置只存环境变量名，例如 `TEST_DATABASE_URL`；值在派发时注入角色会话。
- 测试数据库允许 truncate；禁止 drop 数据库、修改共享/生产数据、在临时 DDL 库之外改 schema。
- 仓库受保护分支不能被绕过；遇到保护规则时上报，不 force push 到受保护分支。

## 示例

```json
{
  "version": 2,
  "project": {"owner": "<owner>", "repo": "<repo>"},
  "workbench": "orca",
  "branches": {
    "target": "main",
    "workPrefix": {"fix": "fix/", "feature": "feat/"},
    "integrationPrefix": "ci-"
  },
  "sources": [
    {
      "type": "assigned-issues",
      "enabled": true,
      "intervalMinutes": 10,
      "assignee": "@me",
      "ignoreLabels": ["needs-info", "wontfix", "duplicate"],
      "rollupIssues": [123]
    },
    {
      "type": "issue-comments",
      "enabled": true,
      "intervalMinutes": 10,
      "issues": [123],
      "ignoreAuthors": ["github-actions[bot]"]
    },
    {
      "type": "branch-sync",
      "enabled": true,
      "intervalMinutes": 60,
      "source": "prototype",
      "apiIntegration": "required"
    }
  ],
  "roles": {
    "orchestrator": {"engine": "inline"},
    "inspector": {
      "engine": "auto",
      "host": "local",
      "harness": "codebuddy",
      "model": "default",
      "effort": "medium",
      "keepOpen": true
    },
    "implementer": {
      "engine": "auto",
      "host": "local",
      "harness": "codex",
      "model": "auto",
      "effort": "medium",
      "skills": {"bug": "systematic-debugging", "feature": "implement-spec"}
    },
    "verifier": {
      "engine": "auto",
      "host": "local",
      "harness": "claude",
      "model": "auto",
      "effort": "medium"
    },
    "releaser": {"engine": "inline"},
    "deployer": {"engine": "inline"}
  },
  "testing": {
    "database": "real",
    "databaseUrlEnv": "TEST_DATABASE_URL",
    "browser": "ego-browser",
    "portRange": [10001, 10010],
    "commands": {
      "install": "pnpm install --frozen-lockfile",
      "preflight": "",
      "static": "pnpm lint && pnpm typecheck && pnpm build",
      "targeted": "",
      "regression": "pnpm test:e2e && pnpm test"
    },
    "fullRegressionPaths": [],
    "maxRunSeconds": 0,
    "regressionDir": "tests/regression"
  },
  "pr": {"draft": true, "deleteBranch": true},
  "deploy": {
    "perItem": true,
    "environments": [
      {"name": "alpha", "command": "pnpm deploy:alpha", "verify": "pnpm verify:alpha"},
      {"name": "test", "command": "pnpm deploy:test", "verify": "pnpm verify:test"}
    ]
  },
  "guardrails": {
    "maxConcurrentWorkItems": 3,
    "maxAutofixAttempts": 3,
    "confirmEachRun": true,
    "supervisionPollMinutes": 10
  }
}
```
