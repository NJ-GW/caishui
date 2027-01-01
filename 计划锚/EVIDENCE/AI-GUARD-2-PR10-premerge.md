# AI-GUARD-2 PR #10 合并前证据

- PR：https://github.com/NJ-GW/caishui/pull/10
- 任务：AI-GUARD-2 独立第三审核、任务级实机验收与业务指标门禁（方案 A）
- 分支：`governance/three-layer-acceptance`
- 本证据提交前 head：`9701abe3d83f3bd1edcffc3ec10ebd5356ae1c66`
- base：`6fdcadb50bed089c2eee4a5d6534c652c88f930e`
- 采集时间：2027-01-02 02:11 +08:00（Asia/Shanghai）
- 说明：本文件与同目录 `AI-GUARD-2-PR10-premerge-tests.txt` 作为合并前证据提交进本 PR。提交证据会推进 PR head；最终第三审核与 hereviewer 正式批准必须以包含本证据的新 head 为准，最终通过报告、批准链接与合并记录在合并后证据 PR 补录。

## 本轮改动

- 按用户 m08215 批准的建议实现 ADR-0006《三层验收与业务指标审核门禁》：L1 仍由工具/CI 门禁承担，L2 任务级 AI 实机验收对行为改动必选，L3 产品级业务指标仅在试点/发布验证启用且受 open blocker 约束。
- `计划锚/PLAN_ANCHOR.toml` 的 `current_task.acceptance` 声明 L2 必选并列出 `task_checks`（锚检查单测、审核门禁单测、计划锚检查），L3 当前 `required=false` 并写明未进入试点/发布验证且有 open blocker 的理由；`done_when`、ADR-0006、README、第三审核流程与 AGENTS 已同步。
- `tools/check_plan_anchor.py` 新增 `validate_acceptance`，校验 acceptance 顶层字段、L2 的 `task_checks`、L3 的 `metrics`、适用性及与 open blocker 的冲突。
- `tools/review_gate.py`：brief 升级 schema_version=2 并注入 acceptance 摘要与指标来源；审核提示词要求第三审核者独立运行 `task_checks`、独立核验 L3 指标，不照抄主 AI 结论；`prepare` 前强制校验任务锚 acceptance；报告 schema_version=2 新增 `task_acceptance` 与 `product_metrics` 检查，`validate_report`/`approval_gate` 强制校验适用性、命令与退出码、数据集/基线/证据和指标覆盖，不合格则拒绝通过。
- `tools/test_check_plan_anchor_acceptance.py` 新增；`tools/test_review_gate.py` 扩展，合计 49 项离线单元测试。

## 本轮本地校验（实际输出见 `AI-GUARD-2-PR10-premerge-tests.txt`）

- `python -m unittest discover -s tools -p "test_*.py" -v`：退出码 0，49 项全部 OK。
- `python tools/check_plan_anchor.py`：退出码 0。
- `python tools/check_plan_anchor.py --diff-base origin/main`：退出码 0。
- PR CI `plan-anchor`：pass（https://github.com/NJ-GW/caishui/actions/runs/53178502409/job/164676586985）。

## 已知限制与合并后补录

- `.github/workflows/plan-anchor.yml` 追加 governance 单元测试步骤未包含在本 PR：本次可用推送身份 yj9703 的 GitHub token 无 `workflow` scope，GitHub 拒绝了包含 workflow 修改的提交；宿主侧 Orca/NJ-GW token 也没有 Workflows 写权限。为不阻塞门禁实现，已将该改动从提交中撤回，当前仍由本地 49 项测试与 CI `plan-anchor` 校验覆盖；管理员有 workflow 权限后可另行追加，不能绕过分支保护。
- 最终第三审核通过报告、hereviewer 批准 URL、合并命令输出与合并提交只能在包含本证据的新 head 上重新生成，按流程在合并后证据 PR 补录。
