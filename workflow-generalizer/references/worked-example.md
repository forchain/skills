# 完整示例：从项目专用闭环到通用技能

> 以下项目值仅用于展示映射关系，是「来源示例」；生成新技能时应替换为占位符，不要复制到技能正文。

这个示例来自一次真实转换：原工作流只在一个项目里成立，目标是让它能在任何项目里配置执行。结果拆成两个可复用技能：

- `autonomous-delivery-loop`：流程本身；
- `workflow-generalizer`：把类似工作流泛化的方法。

## 原始工作流

原工作流大致是：

1. 每 10 分钟检查分配给 `forchain` 的 open issue，以及 `#681` 评论区的新 bug 反馈。
2. 发现新问题后，在独立 worktree 派发 Orca Codex（Medium）worker，按 `/systematic-debugging` 或 `/implement-spec` 推进。
3. 产生本地提交后立即 push，直接向 `refactor` 开草稿 PR（不经过 `billy`），后续每次提交实时推送。
4. 非汇总 issue 在 PR 正文写 `Closes #<issue>`；合并后自动关闭并在 issue 下评论 PR 号。
5. 用 ego lite 连接真实数据库做页面回归（禁用 mock），本地端口固定在 `10001–10010`。
6. QA 反馈「未修复/未完成/回归」时，调研原因并加入回归用例库。
7. 静态检查全绿后，PR 转正式，squash 合并进 `refactor`，部署 alpha 和 test 并确认生效。
8. 卡点优先用 `/grill-with-docs`；缺少数值时做成配置并取行业默认；基线测试失效时顺手修测试；确实无法自动解决才上报，其他流程继续。

## 绑定与不变量

| 原文 | 判定 | 泛化后 |
| --- | --- | --- |
| 分配给 `forchain` 的 issue | 绑定 | `triggers.assignee`，默认 `@me` |
| 每 10 分钟 | 绑定（可默认） | `triggers.patrolIntervalMinutes`，默认 `10` |
| `#681` 评论区 | 绑定 | `triggers.feedbackIssue`，首次询问 issue 号 |
| `refactor` 分支 | 绑定 | `branches.target`，自动探测默认分支后确认 |
| 不经过 `billy` | 不变量（去掉中间环节） | PR 直接以 `branches.target` 为 base；中间分支不写进技能 |
| 草稿 PR、提交实时推送 | 不变量 | 步骤「一个工作项 = 一个分支 = 一个草稿 PR」 |
| `Closes #<issue>` | 不变量 | PR 正文规则；汇总 issue 例外 |
| 汇总 issue 不关闭 | 不变量 | `triggers.rollupIssues` + 发布步骤的评论规则 |
| Orca Codex（Medium） | 绑定 | `roles.fixer.engine/harness/effort`；`model: auto`，`effort: medium` |
| `/systematic-debugging`、`/implement-spec` | 绑定（技能名） | `roles.fixer.skills.bug/feature`，可替换为项目等效技能 |
| ego lite 真库页面回归 | 绑定（工具） | `testing.browser`（默认 `ego-browser`）+ `testing.database: real` |
| 禁用 mock | 不变量 | 硬规则：页面回归必须真库 |
| `10001–10010` | 绑定（可默认） | `testing.portRange`，默认 `[10001, 10010]` |
| 静态检查全绿 | 不变量 | `testing.commands.static` + 门禁证据 |
| 回归用例库 | 不变量 | `testing.regressionDir` + `testing.commands.regression` |
| squash 合并 | 不变量 | `gh pr merge --squash` |
| 部署 alpha 和 test | 绑定 | `deploy.environments`，首次询问命令和验证方式 |
| 卡点自愈 | 不变量 | 自愈阶梯：文档 → 配置默认 → 修失效测试 → 上报 |
| 确实无法解决才上报 | 不变量 | 升级规则 + 非阻塞 |
| 执行前用户确认 | 不变量 | 计划审阅门 + `guardrails.confirmEachRun` |

## 迁移后的技能结构

```text
autonomous-delivery-loop/
  SKILL.md
  agents/openai.yaml
  references/configuration.md   # schema、默认、探测、状态
  references/dispatch.md        # 引擎、worktree、任务模板、监督
  templates/config.json
  scripts/check_config.py
```

`SKILL.md` 只保留流程、角色、硬规则和完成条件；配置细节和平台细节下沉到 `references/`。用户第一次运行时，技能自动探测并给出推荐默认，只问四项：目标分支、触发源、静态命令、回归命令；没有部署时确认跳过。

## 第二次运行

配置写在 `.claude/pipelines/delivery-loop/config.json`，状态写在同目录的 `state.json`。第二次运行直接读配置，只检查漂移（分支、命令、`gh` 登录、端口租约），不再重复询问已确认的值。计划审阅门仍保留；同一计划哈希恢复运行时不重复问。

## 这次转换做对了什么

- 先区分「流程规则」和「项目值」，而不是直接给原 prompt 加占位符。
- 用角色（调度员、巡检员、修复者、验收者、发布者）替代具体 agent 产品名。
- 把每个绑定落到配置键、默认值或探测方式，三者至少有一个。
- 配置分三层：项目配置、全局默认、运行状态；密钥只进环境变量。
- 生成的技能自带计划审阅门、配置记忆、门禁证据和非阻塞规则。
- 用第二个技能（`workflow-generalizer`）把这次方法固化，下一次转换不用从零开始。
