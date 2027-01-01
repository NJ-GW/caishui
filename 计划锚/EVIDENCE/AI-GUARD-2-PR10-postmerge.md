# AI-GUARD-2 PR #10 合并后最终证据

- PR：https://github.com/NJ-GW/caishui/pull/10
- 标题：落实三层验收与业务指标门禁（ADR-0006）
- 任务：AI-GUARD-2 独立第三审核、任务级实机验收与业务指标门禁（方案 A）
- 分支：`governance/three-layer-acceptance`
- 合并前 head：`6419b7f58465d3281bc99624851e56fb6294e97f`
- base：`6fdcadb50bed089c2eee4a5d6534c652c88f930e`
- 合并提交：`03df159606ba5318c772e69a872d47c6b08af8cb`
- 合并状态：`MERGED`（`mergedAt=2027-01-01T18:16:19Z`，即 2027-01-02 02:16:19 +08:00）
- 记录时间：2027-01-02 02:17 +08:00

## 第三审核（Orca 独立工作树）

- 审核会话：`ad026a8c-cc7f-41b3-90d6-7fb6d468e170`（`--agent pi --surface chat`）
- 独立工作树：`C:/Users/njgw9/orca/workspaces/caishui/review-pr-10-6419b7f5`（非主工作树；启动时 `HEAD=6419b7f58465d3281bc99624851e56fb6294e97f`，`git status --porcelain` 为空）
- brief / prompt：`scratch/review-gate/pr-10/brief.json`、`scratch/review-gate/pr-10/prompt.md`（由 `python tools/review_gate.py prepare --pr 10` 生成，`head=6419b7f...`，`plan-anchor CI=SUCCESS`，无范围越界）
- 最终报告：`计划锚/EVIDENCE/AI-GUARD-2-PR10-final-review-report.txt`（审核者最后一条 assistant 消息原文，含唯一 JSON 报告块）
- 结论：`verdict=pass`，`schema_version=2`；六项 checks 中 `scope_boundary`、`plan_anchor_validation`、`business_alignment`、`tests`、`task_acceptance` 为 `pass`，`product_metrics` 为 `not_applicable`（锚中 `product_metrics_required=false`，存在 open blocker）；`blocking_findings=[]`。
- 非阻断发现：证据文字曾把 `task_checks` 写成三项；实际锚只声明单项 `unit-tests`（`python -m unittest discover -s tools -p test_*.py -v`），另两项命令为本轮本地额外校验。合并前证据文件按只追加原则不改写，以本记录更正。

## CI

- 合并前最终 head 的 `plan-anchor`：**SUCCESS**，4s
  https://github.com/NJ-GW/caishui/actions/runs/53178692811/job/164677191203
- 该 head 为包含合并前证据 `9701abe` 之后的证据提交 `6419b7f`。

## 正式批准（hereviewer）

- 命令：`python tools/review_gate.py approve --pr 10 --reviewer-session ad026a8c-cc7f-41b3-90d6-7fb6d468e170 --dry-run`
  - 输出：`dry-run：报告校验通过；将提交 hereviewer 正式批准（未实际调用）。`
- 命令：`python tools/review_gate.py approve --pr 10 --reviewer-session ad026a8c-cc7f-41b3-90d6-7fb6d468e170`
  - 输出：`hereviewer 正式批准已提交：{"id": 6585210765, "state": "APPROVED", "user": "hereviewer", "commit_id": "6419b7f58465d3281bc99624851e56fb6294e97f", "html_url": "https://github.com/NJ-GW/caishui/pull/10#pullrequestreview-6585210765"}`
- 批准 URL：https://github.com/NJ-GW/caishui/pull/10#pullrequestreview-6585210765
- 批准绑定 head：`6419b7f58465d3281bc99624851e56fb6294e97f`；批准身份不是 PR 作者。

## 主 AI 合并

- 命令：`python tools/review_gate.py merge --pr 10 --reviewer-session ad026a8c-cc7f-41b3-90d6-7fb6d468e170 --dry-run`
  - 输出：`dry-run：第三审核报告、CI 与 hereviewer 批准均有效；将合并 PR（未实际调用）。`
- 命令：`python tools/review_gate.py merge --pr 10 --reviewer-session ad026a8c-cc7f-41b3-90d6-7fb6d468e170`
  - 输出：`PR #10 state=MERGED mergedAt=2027-01-01T18:16:19Z`
- 合并后核对 `gh pr view 10 --json state,mergedAt,mergeCommit,url,headRefOid,baseRefOid`：
  - `state=MERGED`，`mergeCommit.oid=03df159606ba5318c772e69a872d47c6b08af8cb`
  - 未使用 `--admin`、未强制推送、未删除分支保护。

## 已知限制

- `.github/workflows/plan-anchor.yml` 追加 governance 单元测试步骤未包含在 PR #10：可用推送身份 yj9703 token 无 `workflow` scope，Orca/NJ-GW token 也无 Workflows 写权限；管理层有 workflow 权限后可另开 PR 追加。当前由本地 49 项测试与 CI `plan-anchor` 覆盖。
- 本证据 PR 自身仍需按 ADR-0005 流程完成第三审核与 hereviewer 正式批准后合并；其自身审核/批准/合并元数据记录于本 PR 时间线、DSH Timeline 与 Orca 会话。
