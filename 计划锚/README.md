# S1 计划锚与防跑偏机制

> 本目录把“开工计划”从文档变成可执行闸门。开始任何任务前先读 `AGENTS.md`、本文件、`PLAN_ANCHOR.toml`。

## 为什么存在

2026-12-31 的教训：在没有冻结表结构、字段、页面单据对象的情况下，直接按聊天指令产出了 Electron 桌面原型。它不在 `开工计划_v0.3.md` 范围内，也不能作为契约。用户确认（`DECISIONS.md` / ADR-0001、0002）：

- 严格按 `开工计划_v0.3.md`：S1 产品只用 Django + PostgreSQL + 最小页面，桌面端在 S4 之后。
- 旧 `prototype/s1-desktop` 已删除。
- 建立锚文件 + 追溯表 + 自动校验 + git hook。

## 四个锚点，各司其职

| 文件 | 回答的问题 | 谁能改 |
|---|---|---|
| `PLAN_ANCHOR.toml` | 现在是什么阶段？当前唯一任务是什么？只能改哪些目录？有哪些外部 blocker？ | 切任务/改范围时先改它并**单独提交**；需用户同意 |
| `DELIVERABLES.csv` | D-1…D-7、W-1…W-4 各自到哪一步？依据哪条计划？证据和批准人是谁？ | 推进交付物时更新；`passed` 只能由用户/指定评审人批准 |
| `TRACEABILITY.csv` | 哪个页面显示/输入/操作哪个对象的哪个字段？对应哪条验收？ | 做 D-6 页面对象卡与原型时逐行填；字段必须存在于 DBML |
| `DECISIONS.md` + `EVIDENCE/` | 为什么范围/方案这样改？谁批准的？验证结果在哪？ | 每次范围变化或门禁通过时追加，不删历史 |

`设计/S1/03_schema.dbml` 是字段校验的机器可读来源；`设计/S1/03_数据字典.md` 是口径解释。两者不一致时不能标 D-2 通过。

## 状态与门禁规则

`DELIVERABLES.csv.status` 只允许：

- `not_started`：未开始；可有预期产物路径但文件可不存在。
- `draft` / `in_progress`：草稿/进行中；产物必须存在。
- `ready_for_review`：提交用户/评审人评审；产物必须存在。
- `passed`：已通过；必须有产物、非空批准人、批准日期和存在的证据文件。**AI 不得自行标 passed。**
- `blocked`：被 blocker 或上游门禁阻塞，写明原因。

自动检查（`python tools/check_plan_anchor.py`，pre-commit 运行 `--staged`）执行：

1. `PLAN_ANCHOR.toml` 结构、计划/schema/字典/决策文件存在；当前任务路径不得是 `*` / `**` 这类全开放。
2. 20 张表必须在 DBML 中存在；`TRACEABILITY.csv` 中任何非空 `table_name/field_name` 必须命中 DBML；`bound/verified` 行必须有表字段。
3. `DELIVERABLES.csv` 状态合法；活跃状态产物存在；`passed` 必须有证据与人类批准人；证据缺失即失败。
4. 门禁依赖：D-6 开始（draft 及以后）需 D-2、D-3 已 passed；D-6 通过需 D-1～D-5 已 passed；D-7 通过需 D-1～D-6 已 passed；W-* 非 `not_started/blocked` 需 D-1～D-7 全 passed。
5. D-6 passed：`prototype/D6/index.html` 存在；`IA-1` 与 `S1-1…4` 每页至少 1 条 `verified` 行且无 `pending` 行；静态目录不含 React/Vue/Electron 等运行时标记。
6. open 的 blocker（`blocks` 命中）阻断对应 `passed` 或 W-* 开始。
7. 禁止 Node/前端构建链文件（`package.json`、锁文件、`node_modules`）进入仓库；禁止 S1 Python 依赖黑名单（DRF、Celery、Redis、OCR/LLM 等）。
8. `--staged` 额外检查提交路径是否在当前任务的 `allowed_paths` 内：
   - 锚相关文件（`计划锚/**`）可随时更新，但**任务切换/放宽路径必须单独先提交**；业务文件按 HEAD 中记录的任务范围检查，防止同一次提交里自行放宽路径。
   - 没有任何 `HEAD` 的首次基线提交只检查结构与禁止项，不做路径范围检查。
   - 范围之外的改动会被 hook 拒绝；不要用 `--no-verify` 绕过。
9. `passed` 交付物必须匹配工作区外人工批准记录 `D:\caishui-approval\approvals.json` 的 `approver`、`approved_at` 与产物/证据 SHA-256；详见 `计划锚/人工批准记录说明.md`。CI 显式跳过外部记录，仅由后续公开仓库远端人工审阅兜底。
10. `current_task.acceptance` 必须声明三层验收契约：`task_acceptance_required` 为 true 时必须列出可执行 `task_checks`（id/command/expected）；`product_metrics_required` 为 true 时必须列出 `metrics`（id/name/source/method/target）且不得有 open blocker；为 false 的项必须写明不适用理由。校验器会检查这些字段及互斥规则。
11. 治理路径（`.github/**`、`AGENTS.md`、`计划锚/*.md`、`计划锚/*.toml`、`计划锚/*.csv`、`计划锚/EVIDENCE/README.md`、`tools/*.py`）在 `.github/CODEOWNERS` 中只归 `@NJ-GW`，其 PR 必须由 `@NJ-GW` 在当前 head 正式批准；其余路径归 `@hereviewer`。同一任务的 PR 禁止削弱验收/门禁、扩大允许路径或改写既有证据；`tools/review_gate.py` 会独立重跑 `task_checks` 并检查远端分支保护，详见 ADR-0007。

## 三层验收契约（ADR-0006）

- **L1 确定性硬门禁**：`check_plan_anchor.py`、CI 的 `plan-anchor` 与离线单元测试，只看可重复命令的退出码与结构化结果。
- **L2 任务级 AI 实机验收**：第三审核 Agent 在独立工作树中按当前任务 `task_checks` 实际运行命令并记录 `exit_code/observed`，不能用读代码代替；行为改动任务必须启用。
- **L3 产品级业务指标**：仅试点/发布验证任务启用；`metrics` 写明数据来源、方法、目标，第三审核 Agent 独立验证并记录数据集、基线与实测值。存在 open blocker 或缺样本/基线时不得启用或标记通过。
- 当前治理任务未进入试点/发布验证，因此 `product_metrics_required = false` 并写明理由；任务级验收为运行全部离线单元测试。

## 审核门禁加固（ADR-0007）

- **治理路径人类门**：`.github/CODEOWNERS` 将治理路径只指派给 `@NJ-GW`；`review_gate.py` 在 `approve` 与 `merge` 前检查 `@NJ-GW` 是否在当前 head 正式 `APPROVED`，并拒绝任何仍有效的 `CHANGES_REQUESTED`。bot 与 `@hereviewer` 的批准不能替代人类批准。
- **受信变更**：同一任务在 PR 中不能修改 `done_when`/`acceptance`、`gates`/`forbidden`/`authority`，不能扩大 `allowed_paths`、不能移除 base 中 open blocker；`计划锚/EVIDENCE/` 既有文件只允许纯追加。跨任务切换仍需用户确认并单独审阅锚。
- **独立重跑与保护漂移**：`review_gate.py` 用干净临时 worktree 重跑当前 head 的 `task_checks` 并记录退出码与结果哈希；同时读取远端 main 分支保护，要求 strict、`plan-anchor`、管理员同样受保护、至少 1 个批准、Code Owner 审阅、新提交需重新批准、禁止强推/删除。读取失败或任一漂移都拒绝。
- **已知残余风险（用户 m08659 决定豁免 P0-1）**：`hereviewer` 令牌卷和 NJ-GW 管理员凭据仍可能被主 AI 所在宿主访问；本轮不追加 OS 级隔离，不宣称两把钥匙已系统层分离。治理路径的人类批准必须由用户在 GitHub 上亲自完成。

## 当前状态（2027-01-02）

- 阶段：设计冻结；当前任务 `AI-GUARD-3`（加固审核门禁：受信变更、治理路径人工门与门禁独立重跑），允许路径为 `计划锚/**`、`tools/**`、`.github/**`、`AGENTS.md`。
- 当前任务的 `acceptance` 已声明 L2 任务级检查为全部离线单元测试；L3 产品级指标不适用（未进入试点/发布验证且外部 blockers 仍为 open）。治理路径 PR 除 hereviewer 外还需要 `@NJ-GW` 人类在当前 head 正式批准；既有证据只允许追加。
- D-1、D-2 仍为 `draft`；D-3～D-7、W-1～W-4 仍为 `not_started`；本任务不改设计内容与交付物状态。
- 旧桌面原型、测试脚本、截图与调试产物已删除；`prototype/S1/index.html` 是更早的旧草稿，仅留档，不是契约。
- 外部 blocker：样本 1 未到；税务师确认未完成。详见 `PLAN_ANCHOR.toml` 的 `[[blockers]]`。
- 本任务完成并经用户评审后，再切回 D-1/D-2 复审或按用户决定推进。

## 常用命令

```powershell
# 工作区自检
python tools/check_plan_anchor.py

# 提交前检查（hook 会自动调用）
python tools/check_plan_anchor.py --staged

# 查看钩子是否启用
git config --get core.hooksPath

# 人类写入工作区外批准记录（不要在 AI workspace-write 内运行）
python tools/record_approval.py --item D-2 --approver "指定评审人" --approved-at 2027-01-01
```

## 如何修改计划

任何范围、技术栈、验收或顺序的变化：

1. 先在 `DECISIONS.md` 追加一条 ADR（状态 Proposed），写清旧决定、原因、影响和替代方案。
2. 用户确认后，修改 `开工计划_v0.3.md` 的**新版本**（不要静默覆盖旧版本），更新 `PLAN_ANCHOR.toml` 的 `plan`/`plan_version`、范围和门禁。
3. 先单独提交锚变更，再在之后提交中改对应产物。
4. 未走这三步的聊天指令，按冲突处理：停下、记录、询问；不直接改代码或原型。
