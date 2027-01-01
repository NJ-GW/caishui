# AGENTS.md — 本项目 AI/协作者开工协议

> 先读本文件，再读 `计划锚/README.md`、`计划锚/PLAN_ANCHOR.toml` 和当前任务行。
> 本文件与锚文件共同约束所有 AI 会话；口头/聊天中的临时想法不自动成为需求。

## 1. 唯一权威

- S1 范围、顺序、技术栈、门禁以 **`开工计划_v0.3.md`** 为准。
- 设计底稿在 D-7 通过前都只是草稿；**草稿不等于契约**。
- `设计/S1/03_schema.dbml` 与 `设计/S1/03_数据字典.md` 是对象/字段的唯一定义源；页面显示/输入/动作必须引用它们。
- 任何与上述文件冲突的要求，先停下来记录到 `计划锚/DECISIONS.md` 的“待决”，由用户确认后**先升计划版本、改锚并单独提交**，再执行。

## 2. 红线（违反即停止，不要“先做了再说”）

1. 不准越出当前任务的 `allowed_paths`；需要改其他目录时先改锚并征得用户同意。
2. S1 产品不得引入 Electron / React / Vue / Node 构建链 / shadcn / Vite / DRF / Redis / Celery / OCR / LLM / 自动申报。桌面端、小程序在 S4 之后。
3. D-6 原型只做 `prototype/D6/` 下的纯静态 HTML/CSS/JavaScript 可点击稿；不建 `package.json`、不装依赖、不做 Electron 窗口。旧 `prototype/s1-desktop` 已按用户决定删除，不得恢复。
4. 不新增表、字段、枚举、状态、动作或页面；先改 D-2 字段字典并走 D-7，再改界面。页面字段通过 `data-object` / `data-field` 绑定到 `表.字段`。
5. 金额/数量/税额计算使用 `Decimal`，禁止 JS `number` 或 Python `float` 做业务金额；原型里的金额只能是字典字段的展示，不能自算业务结果。
6. 没有证据不能标“完成/通过”：截图不算证据，必须有校验输出、走查记录或测试结果。
7. 门禁状态 `passed` 只能由用户或用户指定评审人批准；AI 最多标 `ready_for_review`。不得伪造 `approver`。任何 `passed` 交付物必须匹配工作区外人工批准记录与产物/证据哈希（见 `计划锚/人工批准记录说明.md`）；AI 不得尝试写入工作区外批准目录，不得把可写 CSV 当作批准依据。
8. `git commit --no-verify` 禁用；钩子失败必须修复根因，不得绕过。
9. 一次性脚本放 `scratch/`（已忽略），不产品化；正式工具放 `tools/` 并在锚允许范围内。
10. 不修改 `历史版本/` 与旧 `prototype/S1/index.html`（仅作旧草稿留档），除用户明确要求。

## 3. 标准工作循环

1. 读 `计划锚/PLAN_ANCHOR.toml` 的 `current_task`、`blockers` 与 `DELIVERABLES.csv`、`TRACEABILITY.csv`。
2. 只做 `current_task` 覆盖的叶子；先写/更新对应任务卡与验收，再动手。
3. 结论落到文件并更新追溯表；需要改锚（切换任务、改允许路径、更新状态）时，**锚文件和项目文件分两次提交**：先提交锚变更，再提交任务产出。
4. 运行 `python tools/check_plan_anchor.py`，再提交；pre-commit 会再次执行 `--staged` 检查。
5. 在 DSH Timeline 记录进度和证据；等待用户评审门禁，不自行开始下游。
6. 除用户明确豁免（须在 PR 与证据中记明）外，所有合入 `main` 的新 PR 必须执行 ADR-0005 的方案 A：Orca 独立工作树第三审核 Agent 先独立审核 → hereviewer 在当前 head 上提交 GitHub 正式批准 → 主 AI 在门禁全部满足后合并。不得绕过 `tools/review_gate.py` 的校验，不得使用 `--admin`、强制推送或删除分支保护；流程见 `计划锚/第三审核Agent与合并流程.md`。
7. 每个新任务还必须在 `current_task.acceptance` 声明三层验收契约（ADR-0006）：行为改动须启用任务级验收并列出可执行 `task_checks`；只有试点/发布验证任务才可启用产品级 `metrics`，且存在 open blocker 时必须为 false 并写明理由；不适用项必须写明原因。第三审核报告 schema_version=2 必须包含 `task_acceptance`、`product_metrics` 检查，`tools/review_gate.py` 会按锚强制校验，缺项或不符合适用范围时不得进入正式批准。
8. 治理路径（`.github/**`、`AGENTS.md`、`计划锚/*.md`、`计划锚/*.toml`、`计划锚/*.csv`、`计划锚/EVIDENCE/README.md`、`tools/*.py`）PR 必须先由人类维护者 `@NJ-GW` 在当前 head 正式批准，再走 `@hereviewer` 正式批准；主 AI、bot 与 hereviewer 均不得替代。同一任务的 PR 不得削弱 `done_when`/`acceptance`/门禁/权限、不得扩大 `allowed_paths`、不得移除 open blocker；既有 `计划锚/EVIDENCE/` 文件只允许纯追加。`tools/review_gate.py` 会独立重跑 `task_checks` 并校验远端分支保护，相关残余风险见 ADR-0007。

## 4. 门禁顺序

- `D-1/D-2`（对象底座：ERD、20 表、字段、枚举、状态机）先复审冻结候选。
- `D-3/D-4/D-5`（接入协议、权限审计、规则参数/ADR）补齐；D-6（原型）**只能在 D-2/D-3 通过后开始**，且 D-6 通过前 D-1～D-5 必须全部通过。
- `D-7` 评审通过并打 `S1-design-v0.1` 标签后，才可进入 `W-1…W-4`。
- 有 open blocker（如样本未到、税务师未确认）时，`D-7` 与 `W-*` 不得通过/开始。

## 5. 原型契约（D-6 开始时适用）

- 一页一对象卡：页面目的 / 角色 / 单据对象 / 字段映射 / 动作与状态 / 校验与防呆 / 空错态 / 验收场景，见 `计划锚/页面单据对象模板.md`。
- 信息设计面向国内中小企业：一屏一个目标，主操作唯一，下一步明确；说人话、术语有解释；数据缺失不显示 0；不能靠用户猜；错误提示说明原因和处理办法。
- 先过对象卡与字段追溯，再做视觉；所有字段、枚举、金额必须能在 D-2 找到出处，所有动作必须能落到 D-3/D-4 权限与状态机。
