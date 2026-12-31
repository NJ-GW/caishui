# 计划锚决策记录（ADR 日志）

> 追加式记录，不删历史。新决定先写 `Proposed`，经用户确认后改为 `Accepted`；范围/技术栈变化必须同时更新计划版本与 `PLAN_ANCHOR.toml`。

## ADR-0001 回归《开工计划_v0.3.md》作为 S1 唯一权威

- 日期：2026-12-31
- 状态：Accepted
- 来源：用户 m01726 指出原型脱离计划；用户 m01768 确认“严格按开工计划 v0.3”。
- 背景：此前用 Electron + React 19 + shadcn/Tailwind 做了高保真桌面端，但开工计划 v0.3 明确 S1 只用 Django + PostgreSQL + 最小页面，不做 Electron/React/shadcn，桌面端在 S4 之后；同时 D-1/D-2 只是草稿，D-3～D-7 未完成，原型却先做了 UI，且未绑定 20 张表/字段。
- 决定：S1 范围、顺序、技术栈、验收以 `开工计划_v0.3.md` 为唯一权威。D-1～D-7 设计冻结前不做 S1 编码；D-6 原型只在 D-2/D-3 通过后开始，用 `prototype/D6/` 纯静态 HTML/CSS/JS 可点击稿，不建 `package.json`、不装依赖、不做 Electron；桌面端/小程序留到 S4 之后。
- 放弃的替代项：把 React/Electron 正式纳入 S1（需修订计划为 v0.4 并经用户确认）；继续在旧 `s1-desktop` 上改。
- 后果：旧桌面原型及衍生产物删除；锚与校验脚本成为后续工作的前置门禁；任何范围变化必须走“改计划版本 + ADR + 用户确认 + 锚变更单独提交”。

## ADR-0002 删除旧桌面原型及衍生产物

- 日期：2026-12-31
- 状态：Accepted
- 来源：用户 m01768 选择“删除后重做”。
- 决定：删除 `prototype/s1-desktop`、`prototype/archive`、`prototype/recovered`、`prototype/screenshots`、`prototype/.edge-cdp-profile`、`prototype/e2e-s1.mjs`、`prototype/e2e-s1-result.json`、`prototype/electron-smoke.mjs`、`prototype/electron-smoke-result.json`、`prototype/e2e.mjs` 与根目录 `diag.txt`；停止旧预览 5175、Electron 调试 9223、旧 Edge 调试 9222。
- 保留：`设计/S1/` 既有草稿（D-1/D-2 仍需复审）与更早的 `prototype/S1/index.html` 旧草稿（只留档，不作契约、不修改、不扩展）。
- 记录：清理当时无 git 仓库，无法用删除提交留痕；见 `EVIDENCE/旧原型清理记录.md`。此后所有变更入 git。

## ADR-0003 计划锚定与自动门禁机制

- 日期：2026-12-31
- 状态：Accepted
- 来源：用户 m01726 要求“一个机制来铆钉开发计划与步骤，以免 AI 乱来”；用户 m01768 选择“锚文件 + 追溯表 + 自动校验 + git hook”。
- 决定：
  - `AGENTS.md` 作为开工协议；`计划锚/PLAN_ANCHOR.toml` 为机器可读的当前任务/范围/门禁/blocker 单一事实源；
  - `DELIVERABLES.csv` 记录 D-1～D-7、W-1～W-4 状态/证据/批准人；`TRACEABILITY.csv` 记录页面-对象-字段-动作-验收；
  - `tools/check_plan_anchor.py` 校验结构、20 表、字段引用、依赖门禁、证据/批准、禁止依赖与静态原型约束；`.githooks/pre-commit` 在每次提交前运行；
  - 任务范围按 HEAD 中锚记录检查，锚文件改动可随时提交但**放宽路径/切任务必须先行单独提交**，避免同一次提交边改规则边越界；
  - AI 只能标 `draft/in_progress/ready_for_review`；`passed` 由用户或指定评审人批准并留证据。
- 后果：未过门禁就动 D-6 或 S1 代码会被脚本/钩子挡住；需要提交锚变更与业务变更两次提交；当前任务从 `D12-REVIEW` 开始。

## ADR-0004 本机人工批准记录与资产哈希边界

- 日期：2027-01-01
- 状态：Accepted
- 来源：用户 m04471 选择“把仓库公开（免费但内容公开）”，并要求补硬本机防脱轨机制；用户 m04475、m04477 确认继续执行。
- 背景：现有校验器只看 CSV 中 approver 名称黑名单与证据路径是否存在，AI 可填一个人类名字或直接改 计划锚/** 绕过；pre-commit 也可被 `--no-verify` 绕过，远端 main 仍可直接 push。需要把“AI 可以写文件”和“人类批准”的边界分开。
- 决定：
  - 人工批准记录放工作区外目录 `D:\caishui-approval`（可用 `CAISHUI_APPROVAL_DIR` 覆盖），DSH workspace-write 会话不能写入；
  - 本机校验器对任何 `passed` 交付物，必须读取工作区外记录并核对 item_id、approver、approved_at、产物路径与证据路径的 SHA-256；缺失、哈希变化、AI 自称批准人均失败；`DELIVERABLES.csv` 只作索引入口，不作批准依据；
  - 新增人工写入批准记录的小工具与说明；本任务只为本地边界，接下来再公开仓库并由独立 GitHub 身份配置 main 规则集；
  - 本任务 `AI-GUARD-1` 允许改 `计划锚/**`、`tools/**`、`.github/**`、`AGENTS.md`；不改 `设计/S1/**`，不改交付物状态。
- 后果：`passed` 前必须先由人类在外部 ledger 写入批准记录；批准后的产物或证据任何改动都会使哈希不匹配而失败；CI 仍需后续通过公开仓库规则集与独立审批镜像执行服务端边界。

## 待决（Open）

- `OPEN-1`：样本 1 未到，D-2/D-3/D-6 只能按默认假设草拟，D-7 前必须补核；见 `PLAN_ANCHOR.toml` 的 `BLK-SAMPLE-1`。
- `OPEN-2`：税务师尚未确认销售类型、表样版本、系统值口径、时点边界与规则引擎 ADR；见 `BLK-TAX-ADVISOR-1`。
- 待 D-1/D-2 复审结束后，再决定 D-3/D-4/D-5 是否并行及页面对象卡的评审节奏；不得在锚里提前放宽门禁。
