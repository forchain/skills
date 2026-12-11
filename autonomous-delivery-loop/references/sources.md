# 任务源适配器

任务源是唯一允许因任务类型而不同的地方。每个适配器只做四件事：**发现事件、归一化成工作项、给实现者追加指令、合并后记账**。主流程不随任务类型变化。

## 适配器契约

新增或修改任务源时，必须提供：

| 能力 | 要求 |
| --- | --- |
| `discover` | 幂等查询；返回候选事件及其源内 id。 |
| `normalize` | 把候选事件变成统一工作项；无法行动时返回 `ignore` 并写原因。 |
| `directives` | 返回该源特有的实现者指令：同步方式、分支命名、关闭规则、必需测试。 |
| `account` | 合并后如何评论、关闭或保持 issue 打开。 |
| `cadence` | 默认巡检间隔；分支类通常更慢。 |

工作项最少包含 `SKILL.md` 的「工作项契约」字段。状态键用 `source.type` 加源内 id，避免不同源撞号。

## 内置源：assigned-issues

**用途：** 处理分配给我的 open issue。

**配置：**

```json
{
  "type": "assigned-issues",
  "enabled": true,
  "intervalMinutes": 10,
  "assignee": "@me",
  "ignoreLabels": ["needs-info", "wontfix", "duplicate"],
  "rollupIssues": []
}
```

**发现：**

```bash
gh issue list --assignee <assignee> --state open --limit 100 \
  --json number,title,body,labels,updatedAt,url
```

**去重：** 已记录的 issue 号且 `updatedAt` 未变化 → 跳过；新号或 `updatedAt` 变化 → 候选。

**归一化：**

- `id`: `assigned:<number>`
- `kind`: 标题/正文/标签判定为 `bug` 或 `feature`；`rollupIssues` 中的 issue 标为汇总
- `lifecycle`: `ephemeral`
- `base`: `branches.target`
- `branch`: `fix/<number>-<slug>` 或 `feat/<number>-<slug>`（`branches.workPrefix`）
- `closable`: 不在 `rollupIssues` 中
- `closes`: `Closes #<number>`（仅可关闭时）
- `requires`: `sync: latest-target`，`regressionCase: false`

**忽略：** 命中 `ignoreLabels` 的 issue 记录原因后跳过；无法判断的放进摘要等待澄清。

**身份：** 以 `gh auth status` 和 `remote.origin.url` 为准；`assignee` 用配置值（默认 `@me`），不要把项目文档里的名字或作者过滤写死进流程。

**实现者指令：**

> 从最新 `origin/<target>` 建分支。第一次可提交的改动立即 commit + push + 开草稿 PR；PR 正文在可关闭时写 `Closes #N`，汇总 issue 只写关联。只跑证明本次改动的窄检查。

**合并后记账：** 可关闭 issue 由 `Closes` 自动关闭并评论 PR 号；汇总 issue 只评论。

## 内置源：issue-comments

**用途：** 处理指定 issue 评论区的反馈（QA 实测、回归报告、补充需求）。

**配置：**

```json
{
  "type": "issue-comments",
  "enabled": true,
  "intervalMinutes": 10,
  "issues": [123],
  "ignoreAuthors": ["github-actions[bot]"]
}
```

`issues` 支持多个 issue。也可以给每个 issue 单独配一个 source 实例。

**发现：**

```bash
gh issue view <number> --comments --json number,title,comments
```

**去重：** 只处理 id 大于 `state.sources["issue-comments:<number>"].lastCommentId` 的评论；处理完更新游标和 `lastSeenAt`。

**归一化：**

- `id`: `comments:<issue>:<commentId>`
- `kind`: 默认 `feedback`；明确报 bug 时为 `bug`
- `lifecycle`: `ephemeral`
- `base`: `branches.target`
- `branch`: `fix/<issue>-c<commentId>-<slug>`（一条评论拆成多个工作项时用 slug 区分）
- `closable`: `false`
- `requires`: `sync: latest-target`；评论声称「未修复/未完成/回归」时 `regressionCase: true`

**忽略：** `ignoreAuthors` 中的机器人、纯表情/点赞、与交付无关的讨论，记录原因后跳过。

**判定：** QA 说回归时以 QA 为准；issue/PR 的「已修复」状态不能覆盖 QA 的回归报告。先复现、先落红色用例，再看修复状态。

**实现者指令：**

> 从最新 `origin/<target>` 建分支。PR 永不写 `Closes`，只关联 issue。若反馈声称「未修复/未完成/回归」，先补失败回归用例再修。只跑窄检查。

**合并后记账：** 在原 issue 评论本次修复项和 PR 链接，保持 issue 打开。

## 内置源：branch-sync

**用途：** 把 `source`（原型/开发分支）持续集成到 `target`，同时完成 mock → 真实 API 的联调。

**配置：**

```json
{
  "type": "branch-sync",
  "enabled": true,
  "intervalMinutes": 60,
  "source": "prototype",
  "apiIntegration": "required"
}
```

`apiIntegration` 取值 `required` 或 `skip`。`skip` 仍跑源分支自己的 E2E，只是不做无关 API 替换。

**发现：**

```bash
git fetch origin
git rev-parse origin/<source> origin/<target>
gh pr list --base <target> --state open \
  --json number,title,mergeable,url,headRefName
```

只把 `headRefName == <integrationBranch>` 的 PR 当作集成 PR；其他 base 为 target 的 PR 不参与 branch-sync 判定。

**触发：** `origin/<source>` 或 `origin/<target>` hash 与 `state.sources["branch-sync:<source>"].baseline` 不同，或任一 open PR 报 `CONFLICTING`。首次运行没有基线时写入当前 hash，仅在已有冲突 PR 时触发。同步成功后把已集成的 source hash 写入 `integratedSource`；判断 PR 是否最新用它或 `git merge-base --is-ancestor`，不要直接比较 PR head 和 source 分支 hash（squash 合并后永远不相等）。

**归一化：**

- `id`: `branch:<source>`
- `kind`: `integration`
- `lifecycle`: `persistent`（源更新后复用同一分支和 PR）
- `base`: `branches.target`
- `branch`: `<integrationPrefix><target>`（默认 `ci-<target>`）
- `closable`: `false`
- `requires`: `sync: both`，`apiIntegration: required|skip`

**分支优先同步：** 任何 tick 看到 source 或 target 前进，或在途门禁使用了落后提交，停止在途工作，先由实现者同步：

```bash
git fetch origin
git checkout -B <integrationBranch> origin/<target>   # 首次同步
git merge origin/<target>                             # 吸收 target 更新
git merge --squash origin/<source>                    # source 压成一个提交，冲突只解一次
git add -A
git commit -m "sync: integrate origin/<source> into <target>"
git push origin HEAD:<integrationBranch> --force-with-lease
# 首笔提交后：gh pr create --draft --base <target> --head <integrationBranch>
# 已有 PR：只 push，PR 自动更新
```

不 checkout `<target>` 本身；Git 同一分支只能在一个 worktree 中出现。**目标分支只经 PR squash 合并**；不要 `git push origin HEAD:<target>`，也不要先推目标分支再回退补 PR。不把 `--force` 用于受保护分支；遇到保护规则上报。同步成功后把 `origin/<source>` 的 hash 写入 `state.sources["branch-sync:<source>"].integratedSource`。

**实现者指令：**

> 直接解决所有冲突，不因冲突多、合并大或解析繁琐而停下等确认。只在本轮首次同步时创建 `<integrationBranch>`；之后复用。同步完 push 到 `<integrationBranch>`，首笔提交就开草稿 PR；已有 PR 时只 push 更新，不再 `gh pr create`。目标分支只经 PR squash 合并，不要直接 push `<target>`。同步成功后把 `origin/<source>` hash 写入 `integratedSource`。再开始 API 联调或修复。`apiIntegration=required` 时替换剩余 mock API；`skip` 时记录有意跳过。只跑窄检查；E2E、smoke、静态、guardrails、全量回归归验收者。PR 永不写 `Closes`。

**合并后记账：** 评论合并结果和 PR 链接，不关闭任何 issue。

**验收特有门禁：** 认证门禁前确认 PR head 包含最新 `origin/<source>` 和 `origin/<target>`；任一前进就重跑受影响门禁。用 `integratedSource` 或 `git merge-base --is-ancestor` 判断，不要直接比两个分支 hash 相等。

## 新增任务源

以后要处理新的任务类型（例如 PR review comments、label 触发、webhook、定时任务），按下面做，不改 `SKILL.md` 的主流程：

1. **命名**：选一个稳定的 `type`，例如 `pr-comments`。
2. **写适配器**：在 `references/sources.md` 增加一节，写清 `discover` 查询、去重键、`normalize` 映射、`directives`、`account`、默认 `cadence`。
3. **接校验**：在 `scripts/check_config.py` 的已知类型和必填字段里登记，并在 `templates/config.json` 里按需加入一个默认禁用的示例条目。
4. **接状态**：在 `references/configuration.md` 的状态结构里给该源一个游标位置。
5. **接派发**：如果它需要额外指令，加到实现者任务模板；如果只是新事件源，复用现有模板。
6. **验证**：用一个 fixture 跑 `check_config.py`，并确认主流程、角色和门禁没有改动。

任务源只决定「发现什么、怎么归一化、合并后怎么记账」。实现、验收、合并、部署、监督都属于主流程，不要在适配器里复制。
