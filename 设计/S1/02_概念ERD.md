# S1 概念 ERD（全局概念模型，草稿 v0.1）

> 说明：全局只到“实体 + 关键关系 + 归属字段”，不做全部 40+ 张表的字段级设计。
> S1 实际建 20 张表（见 `03_数据字典.md` / `03_schema.dbml`）；后续切片再增量。
> 约定：所有表带 `org_id`；业务数据带 `customer_id`；按属期归集的表带 `period_id`；平台级配置（后续 `rules`、`policy_parameters`、`mapping_templates` 等）在 ERD 标 `org_id` 可空/平台作用域。

## 1. 全局概念 ERD（S1 相关实体）

```mermaid
erDiagram
  ORGANIZATIONS ||--o{ MEMBERSHIPS : "成员"
  USERS ||--o{ MEMBERSHIPS : "属于"
  MEMBERSHIPS ||--o{ MEMBERSHIP_CUSTOMERS : "分配客户"
  CUSTOMER_ENTERPRISES ||--o{ MEMBERSHIP_CUSTOMERS : "被分配"
  ORGANIZATIONS ||--o{ CUSTOMER_ENTERPRISES : "拥有"
  CUSTOMER_ENTERPRISES ||--o{ PERIODS : "属期"
  ORGANIZATIONS ||--o{ AUDIT_LOGS : "审计"

  CUSTOMER_ENTERPRISES ||--o{ IMPORT_BATCHES : "导入"
  PERIODS o|--o{ IMPORT_BATCHES : "归集"
  IMPORT_BATCHES ||--o{ IMPORT_ROWS : "行"
  IMPORT_BATCHES ||--o{ BUSINESS_DOCUMENTS : "来源批次"
  IMPORT_BATCHES ||--o{ TICKETS : "来源批次"
  IMPORT_BATCHES ||--o{ TAX_RETURNS : "来源批次"

  CUSTOMER_ENTERPRISES ||--o{ BUSINESS_DOCUMENTS : "销售出库"
  PERIODS ||--o{ BUSINESS_DOCUMENTS : "归期"
  BUSINESS_DOCUMENTS ||--o{ BUSINESS_LINES : "明细行"

  CUSTOMER_ENTERPRISES ||--o{ TICKETS : "销项发票"
  PERIODS o|--o{ TICKETS : "归期"
  TICKETS ||--o{ TICKET_LINES : "明细行"

  CUSTOMER_ENTERPRISES ||--o{ TAX_RETURNS : "申报表"
  PERIODS ||--o{ TAX_RETURNS : "属期"
  TAX_RETURNS ||--o{ TAX_RETURN_LINES : "栏次"

  CUSTOMER_ENTERPRISES ||--o{ RECONCILIATION_TABLES : "底稿"
  PERIODS ||--o{ RECONCILIATION_TABLES : "属期"
  RECONCILIATION_TABLES ||--o{ RECONCILIATION_ITEMS : "汇总/差异"

  CUSTOMER_ENTERPRISES ||--o{ FILING_GUIDANCES : "申报指导"
  PERIODS ||--o{ FILING_GUIDANCES : "属期"
  RECONCILIATION_TABLES ||--o{ FILING_GUIDANCES : "依据底稿"
  FILING_GUIDANCES ||--o{ FILING_GUIDANCE_LINES : "逐栏"

  CUSTOMER_ENTERPRISES ||--o{ DATA_COVERAGE : "覆盖度"
  PERIODS ||--o{ DATA_COVERAGE : "属期"

  ORGANIZATIONS {
    uuid id PK
    varchar type "agency/direct"
    varchar name
    varchar status
  }
  USERS {
    uuid id PK
    varchar username UK
    varchar display_name
    varchar phone "可空"
  }
  MEMBERSHIPS {
    uuid id PK
    uuid org_id FK
    uuid user_id FK
    varchar role "角色枚举"
    varchar customer_scope "all/assigned"
    varchar status
  }
  MEMBERSHIP_CUSTOMERS {
    uuid id PK
    uuid membership_id FK
    uuid customer_id FK
  }
  CUSTOMER_ENTERPRISES {
    uuid id PK
    uuid org_id FK
    varchar name
    varchar tax_id
    varchar entity_type
    varchar income_tax_type
    varchar taxpayer_type
    varchar levy_method
    varchar filing_cycle
  }
  PERIODS {
    uuid id PK
    uuid org_id FK
    uuid customer_id FK
    varchar period_type "month/quarter/year"
    varchar period_key "2026-01/2026-Q1/2026"
    date start_date
    date end_date
    varchar status
  }
  IMPORT_BATCHES {
    uuid id PK
    uuid org_id FK
    uuid customer_id FK
    uuid period_id FK "可空"
    varchar source_type
    varchar template_code
    varchar template_version
    char file_sha256
    varchar status
  }
  IMPORT_ROWS {
    bigint id PK
    uuid batch_id FK
    int row_no
    jsonb raw_json
    jsonb mapped_json
    varchar status
    varchar error_code
  }
  BUSINESS_DOCUMENTS {
    uuid id PK
    uuid org_id FK
    uuid customer_id FK
    uuid period_id FK
    varchar doc_type "sales_outbound"
    varchar doc_no
    date biz_date
    varchar sales_type_raw
    varchar sales_type_code
    uuid source_batch_id FK
  }
  BUSINESS_LINES {
    bigint id PK
    uuid document_id FK
    uuid org_id FK
    uuid customer_id FK
    uuid period_id FK
    int line_no
    varchar product_name
    numeric qty
    numeric amount_incl
    numeric amount_excl
    numeric tax_rate
    varchar tax_inclusive_flag
  }
  TICKETS {
    uuid id PK
    uuid org_id FK
    uuid customer_id FK "可空"
    uuid period_id FK "可空"
    varchar category "sales_invoice"
    varchar invoice_kind "digital/paper"
    varchar digital_invoice_no "数电20位"
    varchar invoice_code
    varchar invoice_no
    varchar invoice_key UK "去重键"
    date issue_date
    varchar invoice_status "normal/red/void"
    numeric amount_excl
    numeric tax_amount
    numeric amount_incl
    varchar original_invoice_key
  }
  TICKET_LINES {
    bigint id PK
    uuid ticket_id FK
    uuid org_id FK
    uuid customer_id FK
    int line_no
    varchar item_name
    numeric amount_excl
    numeric tax_rate
    numeric tax_amount
    numeric amount_incl
  }
  TAX_RETURNS {
    uuid id PK
    uuid org_id FK
    uuid customer_id FK
    uuid period_id FK
    varchar tax_type "vat"
    varchar form_version
    char form_version_sha256
    varchar status "draft/confirmed"
  }
  TAX_RETURN_LINES {
    bigint id PK
    uuid tax_return_id FK
    varchar form_code
    varchar line_code
    varchar tax_rate_bucket
    varchar column_code
    numeric amount
  }
  RECONCILIATION_TABLES {
    uuid id PK
    uuid org_id FK
    uuid customer_id FK
    uuid period_id FK
    int version
    boolean is_current
    varchar status "draft/pending_review/approved/returned"
    varchar calc_version
    char input_hash
    boolean time_adjustment_flag "S1=false"
  }
  RECONCILIATION_ITEMS {
    uuid id PK
    uuid reconciliation_id FK
    varchar section "summary/diff"
    varchar metric "A/B/C/D/E/F/U/..."
    varchar tax_rate_bucket
    numeric value
    varchar attribution_code
    varchar item_status
    jsonb source_refs
  }
  FILING_GUIDANCES {
    uuid id PK
    uuid org_id FK
    uuid customer_id FK
    uuid period_id FK
    uuid reconciliation_id FK
    int version
    boolean is_current
    varchar form_version
    char content_sha256
  }
  FILING_GUIDANCE_LINES {
    bigint id PK
    uuid guidance_id FK
    varchar form_code
    varchar line_code
    varchar tax_rate_bucket
    varchar column_code
    numeric declared_value
    numeric system_value
    numeric diff
    varchar priority
    varchar line_status
  }
  DATA_COVERAGE {
    uuid id PK
    uuid org_id FK
    uuid customer_id FK
    uuid period_id FK
    varchar source_type
    varchar status
  }
  AUDIT_LOGS {
    bigint id PK
    uuid org_id FK
    uuid customer_id FK "可空"
    uuid user_id FK "可空"
    varchar action
    varchar object_type
    varchar object_id
    jsonb old_value
    jsonb new_value
    timestamptz created_at
  }
```

## 2. 关系说明（口径）

| 关系 | 基数 | 说明 |
|---|---|---|
| org → membership → user | 1:N；membership 多对多 | 用户可多角色（多条 membership）；`customer_scope=assigned` 时通过 `membership_customers` 限定客户 |
| org → customer_enterprise | 1:N | 直客机构与客户企业合一（仍保留三层模型）；代账机构多客户 |
| customer → period | 1:N | `period_type` ∈ month/quarter/year；`period_key` 例：`2026-01` / `2026-Q1` / `2026`；S1 只做 1 个月/季属期 |
| import_batch → import_row | 1:N | 一行原始数据一行 row；错误行可下载、重试；同文件 SHA-256 幂等 |
| customer → business_document(line) | 1:N | S1 `doc_type=sales_outbound`；销售类型原值/映射值分开存储；金额保留含税/未税与来源 |
| customer → ticket(line) | 1:N | S1 销项发票；`invoice_key` 唯一；红字/作废状态；`original_invoice_key` 关联原票（红冲） |
| customer → tax_return(line) | 1:N | 按 `form_version` 与属期绑定；关键栏次按 `form_code/line_code/column_code/tax_rate_bucket` 存值；S1 一个属期一个 revision（1） |
| customer → reconciliation(version) | 1:N | 底稿每个版本一行头 + N 条 items；`is_current` 指向当前版本；旧版本只读；status 走复核状态机 |
| reconciliation → item | 1:N | `summary`：按税率档的 A/B/C/D/E/F/U/Δ；`diff`：差异明细（归因、状态、source_refs） |
| reconciliation → filing_guidance → line | 1:N | 申报指导基于某个底稿版本；`version/is_current`；逐栏 申报值/系统值/差异/建议/依据/优先级/状态 |
| customer → data_coverage | 1:N（按 source_type） | 覆盖度：not_imported/partial/imported/parse_failed/insufficient；由导入批次重算 |
| org → audit_log → 任意对象 | 1:N | 追加写、不物理删除；记录 old_value/new_value、reason、user、request_id、ip/ua |

## 3. S1 建表状态

| 表 | S1 建？ | 备注 |
|---|---|---|
| organizations / users / memberships / membership_customers / customer_enterprises / periods | ✅ 建 | 最小主数据与权限 |
| import_batches / import_rows | ✅ 建 | 报告 §四缺字段，S1 新增，冻结后补 §四 |
| business_documents / business_lines | ✅ 建 | 销售出库（S1 只建 sales_outbound 子集） |
| tickets / ticket_lines | ✅ 建 | 销项发票 |
| tax_returns / tax_return_lines | ✅ 建 | 报告 §四缺，S1 新增，冻结后补 §四 |
| reconciliation_tables / reconciliation_items | ✅ 建 | 底稿；items 为新拆分（报告 §四有 reconciliation_tables） |
| filing_guidances / filing_guidance_lines | ✅ 建 | S1 明细表；原报告 `filing_checks/filing_guidance` 的 S1 实现形式，`filing_checks` 暂不建 |
| data_coverage | ✅ 建 | 覆盖度快照 |
| audit_logs | ✅ 建 | 追加审计 |
| rules / rule_versions / policy_parameters / rule_runs | ❌ S1 不建 | 报告 §四已有；D-5 冻结契约；S3 前建表 |
| account_mappings / mapping_templates / mapping_synonyms | ❌ S1 不建 | 闭环 C/财务接入时再做 |
| annual_settlements / 年度相关表 | ❌ S1 不建 | 闭环 D |
| tickets 的进项/其他凭证、合同/银行/人员/资产/盘点表 | ❌ S1 不建 | 后续切片 |
| connector_* / desktop_* / ai_* / rule_binding* | ❌ S1 不建 | 第二版/后续 |

## 4. 平台级/跨租户表的 `org_id` 约定（给后续设计）

| 表 | 作用域 | `org_id` | 说明 |
|---|---|---|---|
| `rules` / `rule_versions` | platform / region / org / customer | 平台/区域规则可空 | 报告 §四：`scope` + `owner_org_id`；S1 不建，S3 建时按 `scope` 区分 RLS 策略 |
| `policy_parameters` | platform / region / org / customer | 平台/区域可空 | 同上；参数版本与生效期绑定 |
| `mapping_templates` / `mapping_synonyms` | platform / 行业 / org | 平台默认可空 | 闭环 C / 科目映射时用 |

## 5. 与报告 §四 的差异（待同步）

1. 新增 `import_batches/import_rows`、`tax_returns/tax_return_lines`、`reconciliation_items` 三组表；`filing_guidance_lines` 为报告 `filing_guidance` 的明细化。
2. `membership_customers` 为 `customer_scope=assigned` 的关联表（报告只列 `customer_scope` 字段）。
3. `audit_logs` 字段沿用报告 §四 `old_value/new_value` 命名，可选扩展 `role/request_id`。
4. S1 的 `form_versions`/`calc_s1` 用仓库内 YAML（版本 + SHA-256），不建表。
