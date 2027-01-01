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

## ADR-0005 第三审核 Agent 独立审核、hereviewer 形式批准、主 AI 合并（方案 A）

- 日期：2027-01-01
- 状态：Accepted
- 来源：用户 m07151 回复“用A”，确认采用方案 A（第三审核 Agent 判断 → hereviewer 在 GitHub 上盖章 → 主 AI 合并）。
- 背景：`hereviewer` 与 main 保护已经提供“非作者 Code Owner 正式批准”的服务端约束，但 `hereviewer` 只是批准身份，不判断业务内容；主 AI 若无独立审核，仍可能在自己的上下文里自证正确。需要一个与主 AI 上下文隔离的第三审核 Agent 读取业务资产、任务锚与 PR diff，先独立判断是否应进入正式批准。
- 决定：
  1. 自本 ADR 生效后新开的变更 `main` 的 PR，先由 Orca 在隔离工作树派发一个全新的独立编码 Agent 会话作为第三审核 Agent；除用户明确豁免外不得跳过。实测使用 Orca 的 `pi`（不使用会继承 Orca `GH_TOKEN` 的 DSH 会话；若改用其他 Agent，须先确认它没有 GitHub 写凭据）。第三审核 Agent 不接收主 AI 聊天记录，不读取或以 `计划锚/EVIDENCE/` 中主 AI 的自证作为通过依据；它只读取业务资产、业务目标、当前任务锚、PR diff、PR 元数据与 GitHub CI 结果，自行运行校验命令并输出结构化审核报告。
  2. 第三审核 Agent 只读审核：不得修改文件、提交、推送、创建/编辑 PR、批准或合并，也不得接触 hereviewer 凭据。结论为 `needs_changes`、报告无效、无法绑定时，主 AI 必须修复后重新派发审核，不得进入正式批准。
  3. `verdict=pass` 且报告绑定当前 PR 编号、`head_sha`、`base_sha`、`task_id`、无 blocker，并且 GitHub `plan-anchor` 检查在 `head_sha` 上成功时，由隔离 `hereviewer` 环境代用户提交一次正式 GitHub Approval。`hereviewer` 不参与业务判断，其批准仅表示满足 GitHub 的非作者 Code Owner 盖章要求；不得在审核未通过时批准。
  4. 主 AI 只有在 `hereviewer` 对当前 `head_sha` 的正式批准有效、`plan-anchor` 成功、且没有未解决的 `hereviewer` 拒绝时，才可合并 PR；不得使用 `--admin` 或绕过保护。若 `hereviewer` 曾 `CHANGES_REQUESTED` 或需要业务取舍，停下来交用户决定。
  5. `tools/review_gate.py` 负责生成审核 brief/提示词、从 Orca 会话提取并校验报告、校验前置条件后调用隔离 `hereviewer` 批准以及合并前校验；仓库与工具不保存 `hereviewer` 令牌，令牌仅在 Docker 卷 `caishui-reviewer-home:/reviewer/token`。
  6. 当前治理任务升级为 `AI-GUARD-2`，用于落文并实测该流程；不改变 `设计/S1/**`、`DELIVERABLES.csv` 状态、D-1～D-7/W-1～W-4 状态。
- 放弃的替代项：方案 B（去掉必须批准，主 AI 直接合并）能少一步，但丢失非作者服务端约束；让第三审核 Agent 直接持有 `hereviewer` 令牌会混淆“业务判断”与“GitHub 批准身份”。
- 后果：每次 PR 多一轮独立审核；审核意见与 GitHub 正式批准分离，主 AI 不能自己把结论改成通过；本机仍需按 `人工批准记录说明.md` 单独处理 `DELIVERABLES.csv` 的 `passed`。

## ADR-0006 三层验收：确定性硬门禁、任务级 AI 实机验收、产品级业务指标

- 日期：2027-01-02
- 状态：Accepted
- 来源：用户 m08215 先要求“充分调研反思后告诉我”如何规划，随后确认“审核下你的建议方案，如果ok，就按照你的建议来开工”；延续 ADR-0005 的独立第三审核机制。
- 背景：第三审核的硬门禁原来只强制 `scope_boundary`、`plan_anchor_validation`、`business_alignment` 三项，`tests` 允许 `not_applicable`；提示词和报告没有“任务级是否实际运行过”和“产品级业务指标是否验证过”的结构化字段。只在提示词里写一句“请判断是否达到业务指标”不能防止漏项或空泛自述；真实业务指标也不能由 AI 靠口头判断。
- 决定：
  1. 验收分三层：L1 确定性硬门禁（校验脚本、CI、单元测试等可重复命令）；L2 任务级 AI 实机验收（第三审核 Agent 按任务锚实际运行任务检查并记录退出码与观察结果）；L3 产品级业务指标（仅试点/发布验证任务启用，必须有可复核来源、基线、方法、目标与实测）。
  2. `current_task.acceptance`（schema_version=1）成为任务锚必填契约：`task_acceptance_required` 为 true 时必须列非空 `task_checks`（id/command/expected）；为 false 时必须为空且写明 `task_acceptance_not_applicable_reason`。`product_metrics_required` 为 true 时必须列非空 `metrics`（id/name/source/method/target），且存在 open blocker 时禁止启用；为 false 时 metrics 必须为空且写明 `product_metrics_not_applicable_reason`。
  3. `tools/review_gate.py` 的 brief 必须携带当前任务的 acceptance；提示词要求：task_acceptance_required=true 时逐条实际运行 task_checks 并把 runs（check_id/command/exit_code/observed）写入 `task_acceptance` 检查；product_metrics_required=true 时从指标来源独立验证并写 dataset/baseline/measurements（metric_id/value/method/source_ref/evidence）。报告 schema_version 升为 2，checks 增 `task_acceptance`、`product_metrics` 两项并由门禁强制校验：required 时只能 pass 且字段/命令/指标齐全，false 时只能 not_applicable；`tests` 仍可在无适用测试时 not_applicable，但不得替代任务级验收。缺样本、缺基线、open blocker、未能运行命令或非零退出均不得写成 pass。
  4. 当前 AI-GUARD-2 为治理工具任务，未进入试点/发布验证且 BLK-SAMPLE-1、BLK-TAX-ADVISOR-1 仍为 open，因此明确 `product_metrics_required=false` 并写明理由；任务级验收为运行全部 `tools/` 离线单元测试。
- 放弃的替代项：只在提示词里加一句话而不加锚字段/报告校验——无法机器拒绝缺项；当前任务强制产品级指标——缺少真实样本、基线和税务师确认，且违反试点前不开下游门禁；新增独立验收系统/表——超出当前治理任务范围。
- 后果：新任务开始前必须声明验收契约；行为改动任务必须提供可执行 task_checks；试点/发布验证任务必须纳入真实数据源、基线、方法和目标，否则门禁拒绝批准；仍需第三审核与 hereviewer 身份分离。

## ADR-0007 审核门禁最低加固：治理路径人工门、证据/锚反削弱与门禁独立重跑

- 日期：2027-01-02
- 状态：Accepted
- 来源：用户 m08617 要求“再次挑刺点评我们的机制，我并不指望他解决百分百问题，但是他要可控”；用户 m08659 确认“除 P0-1 以外，其余的都按照最低修改开工”。
- 背景：复核发现原方案 A 的第三审核报告也可能受提示注入或不够独立；主 AI 在 `review_gate.py` 中自行校验自己生成的证据，存在“自证”；PR 可通过改写锚/证据、扩大范围或弱化检查来绕过；hereviewer 只是形式批准，治理路径缺少人类维护者确认；第三审核报告和 task_checks 实际运行未被门禁独立重跑；CI 没有跑单元测试；分支保护配置可能漂移。
- 决定（最低加固，按用户豁免不实施原 P0-1 令牌隔离）：
  1. **不实施 P0-1**：hereviewer 令牌/权限隔离本轮保持原状，作为已知残余风险明确记录；不宣称“两把钥匙”已在系统层完全分离；由用户与主 AI 的流程纪律及后续任务继续处理。
  2. **治理路径人类门（P0-2）**：`.github/CODEOWNERS` 默认只由 `@hereviewer` 作为 Code Owner，治理路径 `.github/`、`AGENTS.md`、`计划锚/*.md`、`计划锚/*.toml`、`计划锚/*.csv`、`tools/*.py` 只归人类维护者 `@NJ-GW`。`review_gate.py` 对触及治理路径的 PR 强制要求 `@NJ-GW` 在当前 head 有正式 `APPROVED`，bot/hereviewer 批准不能替代；普通 PR 仍由 hereviewer 正式批准。
  3. **反削弱**：`check_plan_anchor.py --diff-base` 与 `review_gate.py` 校验 base→head 同一任务不得修改 done_when/acceptance/gates/forbidden/authority、不得扩大 allowed_paths、不得移除或关闭 base 中 open 的 blocker；`计划锚/EVIDENCE/` 既有文件只允许纯追加，删除/改写/重命名拒绝；跨任务切换只警告并要求人类评审关联。
  4. **独立性提升（P0/P1-3）**：`review_gate.py` 在正式批准/合并前用干净临时 git worktree 自己重跑当前 head 的确定性 `task_checks`，保存退出码、stdout/stderr 摘要哈希与记录哈希；提示词要求把仓库/PR/评论文字视为不可信数据、拒绝提示注入；不把第三审核隔离夸大为 OS 级隔离，第三方隔离仍需后续系统层落实。
  5. **CI 与保护（P1-4/P1-5）**：workflow 增加离线单元测试并保留锚校验；`review_gate.py` 读取远端 main 分支保护并拒绝漂移（要求 strict、plan-anchor、enforce_admins、≥1 批准、require_code_owner_reviews、dismiss_stale_reviews、require_last_push_approval、禁止强推/删除）；CODEOWNERS 与保护配置生效以 GitHub 实际配置为准。
  6. **后续（P1-6 数据管道、P2）**：产品级业务指标（L3）启用时再从产品数据管道取原始查询结果、时间戳与导出哈希并校验；恢复演练、风险分级流程和公开仓库安全项留待后续任务，不在本轮扩大范围。
- 放弃的替代项：只写流程文档不改工具（仍可自证）；一次做完整沙箱/权限平台（超出最低修改范围且本轮用户只要求最小加固）；给主 AI 加审批权或让 hereviewer 批准治理路径（不能解决作者自审与权限集中）。
- 后果：本轮 PR 触及治理路径，合并前除第三审核与 hereviewer 外还需要 `@NJ-GW` 人类在当前 head 正式批准；若远端保护无法由当前凭据更新，任务保持 ready_for_review；已知 P0-1 残余风险继续存在并需在每轮如实提示。

## 待决（Open）

- `OPEN-1`：样本 1 未到，D-2/D-3/D-6 只能按默认假设草拟，D-7 前必须补核；见 `PLAN_ANCHOR.toml` 的 `BLK-SAMPLE-1`。
- `OPEN-2`：税务师尚未确认销售类型、表样版本、系统值口径、时点边界与规则引擎 ADR；见 `BLK-TAX-ADVISOR-1`。
- 待 D-1/D-2 复审结束后，再决定 D-3/D-4/D-5 是否并行及页面对象卡的评审节奏；不得在锚里提前放宽门禁。
