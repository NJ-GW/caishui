# AI-GUARD-2 PR #8 合并前证据补正（第三轮审核后）

- 第三轮报告：`AI-GUARD-2-PR8-round3-review.txt`（Orca pi 会话 `62459fcc-18a3-4263-834f-f692440753ec`，审核 head `f767c7528da139ebe858f7b8223e774b0dc61008`，base `c789ca4b7f048c0fde16fb32fb88fae18882946f`，verdict=`needs_changes`）。
- 第三轮阻断问题：`tools/review_gate.py` 的 `REQUIRED_PASS_CHECKS` 仍缺少 `business_alignment`，`verdict=pass` 且 `business_alignment=not_applicable` 的报告会被放行。第三轮审核者独立复现并指出：这与流程文档、提示词以及上一份 `AI-GUARD-2-PR8-premerge.md` 中“已把三项核心检查设为必查且必须 pass”的表述不符，属于上一轮修补未真正实现 + 证据自述与实际实现不符。
- 补正声明（只追加、不改上一份记录）：`AI-GUARD-2-PR8-premerge.md` 在 head `f767c75` 时对 “三项核心检查必须 pass” 的代码实现描述不准确——当时 `REQUIRED_PASS_CHECKS` 只有两项；该文件作为历史证据保留，以本文件和第三轮报告为准。现已真正修复，不再依赖文字自述。
- 本轮代码修补（本文件所在提交包含）：
  - `tools/review_gate.py`：`REQUIRED_PASS_CHECKS` 改为 `scope_boundary`、`plan_anchor_validation`、`business_alignment` 三项；`schema_version` 要求严格的 `int == 1`（拒绝 `true`）；`session_worktree` 要求第三审核 Orca 会话 `agent == "pi"`（拒绝会继承 `GH_TOKEN` 的 dsh 会话）。
  - `tools/test_review_gate.py`：新增 3 项回归测试（`business_alignment=not_applicable` 被拒、`schema_version=true` 被拒、审核会话 agent 非 pi 被拒），共 20 项全部通过。
- 本轮本地校验实际输出见 `AI-GUARD-2-PR8-premerge-tests-2.txt`（采集时 HEAD 为 `f767c7528da139ebe858f7b8223e774b0dc61008`；本证据提交会再推进 PR head，最终审核与批准必须针对含本证据的新 head）。
- 最终第三审核通过报告、hereviewer 批准链接与合并记录，按修订后的 `done_when` 在合并后通过证据 PR 补录。
