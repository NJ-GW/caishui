# AI-GUARD-2 PR #8 合并后最终证据补录

> 本文件按 `计划锚/PLAN_ANCHOR.toml` 当前任务 `AI-GUARD-2` 的 `done_when` 第 3 条，通过合并后的证据 PR 补录 PR #8 最终元数据。PR #8 的合并前证据见同目录 `AI-GUARD-2-PR8-premerge.md`、`AI-GUARD-2-PR8-premerge-update-2.md`、`AI-GUARD-2-PR8-premerge-tests*.txt`。

## 1. 已合并 PR 事实

- PR：https://github.com/NJ-GW/caishui/pull/8
- 标题/任务：`AI-GUARD-2` 独立第三审核 Agent 与正式批准、合并分离（方案 A）
- base SHA：`c789ca4b7f048c0fde16fb32fb88fae18882946f`
- 最终 head SHA：`f887751715c2b5433d459ca2211a8d013866c7b5`
- 合并提交：`b1a3c9d215a464351df88302ff84289c714d23c1`
- 合并时间（UTC）：`2027-01-01T14:48:53Z`（北京时间 2027-01-01 22:48:53）
- 状态：`MERGED`
- 本地 `main` 已快进到 `b1a3c9d215a464351df88302ff84289c714d23c1`。

来源（2027-01-01 22:49 实测）：

```text
$ gh pr view 8 --repo NJ-GW/caishui --json state,mergedAt,mergeCommit,baseRefOid,headRefOid,url
{"baseRefOid":"c789ca4b7f048c0fde16fb32fb88fae18882946f","headRefOid":"f887751715c2b5433d459ca2211a8d013866c7b5","mergeCommit":{"oid":"b1a3c9d215a464351df88302ff84289c714d23c1"},"mergedAt":"2027-01-01T14:48:53Z","state":"MERGED","url":"https://github.com/NJ-GW/caishui/pull/8"}
```

## 2. 第三审核最终通过报告与审核会话

- 审核 Agent：Orca `pi` 独立会话（只读，独立工作树 `C:/Users/njgw9/orca/workspaces/caishui/review-pr-8-f8877517`）
- Orca 会话 ID：`76ae2d80-6421-4b1a-a5b7-7d62dd361304`
- 审核对象：PR #8，head `f887751715c2b5433d459ca2211a8d013866c7b5`，base `c789ca4b7f048c0fde16fb32fb88fae18882946f`，task `AI-GUARD-2`
- `verdict=pass`，`blocking_findings=[]`；四项检查均 `pass`：
  - `scope_boundary`：14 个改动文件均在 base 任务 `allowed_paths` 内；
  - `plan_anchor_validation`：`check_plan_anchor.py` 与 `--diff-base` 均退出 0；PR head 的 `plan-anchor` CI 成功；
  - `business_alignment`：未改设计、交付物/追溯表、计划版本和对象定义；ADR-0005 与流程文档口径一致；
  - `tests`：`python tools/test_review_gate.py -v` 20 项全部通过。
- 审核者报告的完整原文见本目录 `AI-GUARD-2-PR8-final-review-report.txt`（2027-01-01 22:47 通过 `orca agent read` 读取最后一条 assistant 消息后保存）。
- 非阻断记录：流程文档 §4 已披露“只读”属于流程级而非 OS 级隔离；存在测试时 `tests` 可 `not_applicable`；审核会话在工作树产生被忽略的 `tools/__pycache__`，`git status --porcelain` 为空。

## 3. hereviewer 正式批准

2027-01-01 22:48 通过 `tools/review_gate.py approve` 校验报告、范围、CI、干净审核工作树后，由隔离 Docker 容器中 hereviewer 身份提交，未使用主 AI 令牌或 --admin：

```text
$ python tools/review_gate.py approve --pr 8 --reviewer-session 76ae2d80-6421-4b1a-a5b7-7d62dd361304
hereviewer 正式批准已提交：{"id": 6584033876, "state": "APPROVED", "user": "hereviewer", "commit_id": "f887751715c2b5433d459ca2211a8d013866c7b5", "html_url": "https://github.com/NJ-GW/caishui/pull/8#pullrequestreview-6584033876"}
approve exit: 0
```

- 批准链接：https://github.com/NJ-GW/caishui/pull/8#pullrequestreview-6584033876
- `gh pr view 8 --json reviews` 确认：`reviews=[{"author":"hereviewer","commit":"f887751715c2b5433d459ca2211a8d013866c7b5","state":"APPROVED"}]`。

## 4. 合并门禁与合并结果

先校验 dry-run（退出 0），再实际执行：

```text
$ python tools/review_gate.py approve --pr 8 --reviewer-session 76ae2d80-6421-4b1a-a5b7-7d62dd361304 --dry-run
dry-run：报告校验通过；将提交 hereviewer 正式批准（未实际调用）。
dry-run exit: 0

$ python tools/review_gate.py merge --pr 8 --reviewer-session 76ae2d80-6421-4b1a-a5b7-7d62dd361304 --dry-run
dry-run：第三审核报告、CI 与 hereviewer 批准均有效；将合并 PR（未实际调用）。
merge dry-run exit: 0

$ python tools/review_gate.py merge --pr 8 --reviewer-session 76ae2d80-6421-4b1a-a5b7-7d62dd361304
PR #8 state=MERGED mergedAt=2027-01-01T14:48:53Z
merge exit: 0
```

合并前已核对：PR 为 open 非 draft；当前 head 的 `plan-anchor` CI 为 SUCCESS；改动均在 base 任务 `allowed_paths` 内；hereviewer 对当前 head 有正式 `APPROVED`；第三审核最终报告为 `pass`；没有请求 `--admin`。

## 5. CI

- 最终 head `f887751715c2b5433d459ca2211a8d013866c7b5` 的 `plan-anchor` CI 运行：https://github.com/NJ-GW/caishui/actions/runs/53153705338
- 实测：`name=plan-anchor`，`status=completed`，`conclusion=success`，`headSha=f887751715c2b5433d459ca2211a8d013866c7b5`。
- 另：证据提交所在 PR #8 之后的 CI 与最终合并均由上述校验覆盖；证据 PR 本身须完整再走一次方案 A。

## 6. 下一步与边界

- 本文件与 `AI-GUARD-2-PR8-final-review-report.txt` 通过新的证据 PR 提交；该证据 PR 同样执行“第三审核 Agent（新独立会话）→ hereviewer 正式批准 → 主 AI 合并”。证据 PR 自身的最终元数据记录在该 PR 时间线、DSH Timeline 与 Orca 会话。
- 本次仅增设审核与合并治理证据，未改变 `设计/S1/**`、`DELIVERABLES.csv`、`TRACEABILITY.csv`、计划版本或任何 D/W 门禁状态。
- 用户仍需决定后续任务；AI 不自行开展下游 W-1 等任务。
