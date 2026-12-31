# S1 设计包（草稿 v0.1）

> 范围：S1 = 闭环 A 收入与申报（未开票收入核对底稿 + 增值税申报指导单）
> 依据：《软件形态.md》v6.3、《规则来源与口径清单.md》v6.3 规则 7/38、《开工计划_v0.3.md》
> 状态：**草稿**。老东家样本暂未取，以下按默认假设先出第一版；样本到位后按实际字段/表样补核，不视为设计冻结。

## 当前默认假设（待样本核对）

| 假设 | 当前取值 | 何时确认 |
|---|---|---|
| 纳税人身份 | 一般纳税人（若样本为小规模，按小规模表样替换，字段结构不变） | 样本到位 / D-8 |
| 征收方式 | 查账征收 | 样本到位 |
| 申报周期 | 按月（若按季，`period_key` 用 `YYYY-Qn`） | 样本到位 |
| 申报表样版本 | 2026 年及以前旧表 + 2026 年第 6 号（`vat_general_2026_old`）；2027 新表仅预留配置 | D-8 |
| 纳税义务时点 | **S1 不做调整**（规则 38 放 S1.1）；A 按业务单据日期归集 | 已确认 2026-12-31 |
| 销售类型映射 | 先按“销售/提货/换货新货/兑货计入；赠送/退货/还货/报损待核（不进 A）”的占位初稿 | D-8 税务师确认 |
| 样例数据 | 原型与测试使用**合成脱敏数据**，不是真实客户数据 | 样本到位后替换 |

## 文件索引

| 文件 | 内容 | 状态 |
|---|---|---|
| `02_概念ERD.md` | 全局概念 ERD（Mermaid）+ S1 建/后续建说明 | 草稿 v0.1 |
| `03_数据字典.md` | S1 约 20 张表字段级字典、枚举、约束、状态机、迁移顺序 | 草稿 v0.1 |
| `03_schema.dbml` | 同一模型的 DBML（可导入 dbdiagram 查看） | 草稿 v0.1 |
| `../../prototype/S1/index.html` | 4 屏可点击原型（数据接入 / 底稿 / 差异与归因 / 申报指导） | 草稿 v0.1 |
| （待出）`06_数据接入协议.md` | 导入信封、三类数据源契约、错误码、模板版本 | 待做 |
| （待出）`05_状态机与权限审计.md` | 权限矩阵、customer_scope、审计事件、越权用例 | 待做 |
| （待出）`08_规则与参数契约.md` / `09_规则引擎ADR.md` | 规则元数据/参数契约、Zen spike 结论 | 待做 |
| （待出）`10_验收任务与黄金用例.md` | A1-S1 / A4-S1 / A7-S1、黄金用例 | 待做 |

## 本版关键设计决定

1. **底稿与复核**：底稿头 `reconciliation_tables` 有版本（`version`、`is_current`），旧版本只读；状态 `draft → pending_review → approved / returned`；未复核通过导出需带“草稿/未复核”状态标识与水印。
2. **底稿行动**：`reconciliation_items` 分 `summary`（按税率档的 A/B/C/D/E/F/U/Δ）与 `diff`（差异明细、归因、来源引用 JSONB）；不建独立的来源关联表（S1 用 JSONB，后续需要可拆）。
3. **申报指导**：`filing_guidances` + `filing_guidance_lines` 替代报告 `filing_checks/filing_guidance` 的拆法；S1 不建 `filing_checks`。
4. **S1 不建**：`rules / rule_versions / policy_parameters / rule_runs`（报告 §四 已有，D-5 只冻结契约，S3 前建表）。
5. **发票唯一键**：`invoice_key` 物化去重键——数电 `D:{digital_invoice_no}`，非数电 `P:{invoice_code}:{invoice_no}`；唯一约束 `(org_id, category, invoice_key)`，规避 SQL NULL 唯一键问题。
6. **金额/税率**：金额 `numeric(18,2)`，数量 `numeric(18,4)`，单价 `numeric(18,6)`，税率 `numeric(5,4)`；仅用 Decimal，禁 float。
7. **所有表带 `org_id`**；业务表带 `customer_id`；按属期归集的表带 `period_id`；平台级配置（后续 rules/policy_parameters/mapping_templates）在 ERD 标注 `org_id` 可空或平台作用域。
8. **S1 未做时点调整**：`reconciliation_tables.time_adjustment_flag = false`；底稿与导出均标注“未做纳税义务时点调整（S1 范围外），非申报依据”。

## 待样本到位后要补核的点

- 销售出库实际列名/多层表头/重名列/销售类型枚举（老东家 15 个 xlsx，去重 14 张报表）；
- 销项发票实际可得格式（数电 XML / 税局导出 Excel；若只有 PDF 则 S1 不做 OCR）；
- 增值税申报表版本与关键栏次（一般纳税人 vs 小规模、月/季）；
- 销售类型映射表（税务师 D-8 确认）；
- 系统值口径（B/U/A 对比申报值，税务师 D-8 确认）。
