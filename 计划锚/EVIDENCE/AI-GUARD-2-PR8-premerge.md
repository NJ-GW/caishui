# AI-GUARD-2 PR #8 合并前证据

- PR：https://github.com/NJ-GW/caishui/pull/8
- 任务：AI-GUARD-2 独立第三审核 Agent 与正式批准、合并分离（方案 A）
- 分支：`governance/third-reviewer-flow`
- 本证据提交前 head：`1f599009b4c08037e28da7502c6acd3231d5991e`
- base：`c789ca4b7f048c0fde16fb32fb88fae18882946f`
- 采集时间：2027-01-01 22:39 +08:00（Asia/Shanghai）
- 说明：按修订后的 `done_when` 第 3 条，本文件与同目录的两轮第三审核报告、`AI-GUARD-2-PR8-premerge-tests.txt` 作为合并前证据提交进本 PR。提交本证据会推进 PR head；最终第三审核与 hereviewer 正式批准必须以包含本证据的新 head 为准。

## 已产生的独立第三审核报告（均为 needs_changes，已逐项修补）

1. 第一轮：`AI-GUARD-2-PR8-round1-review.txt`（Orca pi 会话 `9ecb1cd5-ea34-4855-bcc7-0b466ae6f047`，审核 head `47b51ca63131b1c80ae07f1ecd1ae2b05fbd603c`，verdict=`needs_changes`）。
   - 阻断 1：`validate_report` 会放行 `verdict=needs_changes` 的报告并进入正式批准。
   - 阻断 2：`ensure_no_hereviewer_rejection` 只看当前 head，忽略旧 head 上 hereviewer 的 `CHANGES_REQUESTED`。
2. 第二轮：`AI-GUARD-2-PR8-round2-review.txt`（Orca pi 会话 `69dc2a76-29f1-4798-9fc8-d8a06089cdc5`，审核 head `1f599009b4c08037e28da7502c6acd3231d5991e`，verdict=`needs_changes`）。
   - 阻断 1：`done_when` 要求在本次合并前把批准链接、合并记录写入本 PR，但现有流程文档把证据推迟到合并后的证据 PR；经用户纠正，顺序明确为 PR 提交后先提交合并前证据，证据随 PR 经第三审核通过、hereviewer 正式批准后才合并；最终通过报告、批准链接、合并记录在合并后通过证据 PR 补录。
   - 阻断 2：`REQUIRED_PASS_CHECKS` 未要求 `business_alignment`，且缺少 `tests` 检查项也能通过；本轮已把四项检查设为必备、三项核心检查必须 `pass`，并补充 17 项离线回归测试。

## 本轮修补摘要（本轮提交包含）

- `tools/review_gate.py`：新增 `REQUIRED_CHECKS`；`verdict=pass` 必须具备 `scope_boundary`、`plan_anchor_validation`、`business_alignment`、`tests` 四项检查且前三项为 `pass`；非字符串的 verdict/status 按非法值 fail-closed；`hereviewer_reviews` 改为全分页读取后再过滤；移除 Docker 镜像/卷的环境变量覆盖（硬编码为文档规定值）；审核提示词同步要求核对合并前证据并运行自动化测试。
- `tools/test_review_gate.py`：17 项 `unittest` 离线回归测试，覆盖报告校验、唯一报告块提取、仅最终 assistant 消息生效、旧 head 的 `CHANGES_REQUESTED` 阻断、reviews 与 PR 文件分页。
- `计划锚/PLAN_ANCHOR.toml`：按用户纠正修订 `done_when` 第 3 条（先证据、证据随 PR 通过后再合并）。
- `计划锚/第三审核Agent与合并流程.md`：同步新增“步骤 3：先把合并前证据提交到本 PR”，更新门禁检查项与合并后补录步骤。

## 本轮本地校验（实际输出见 `AI-GUARD-2-PR8-premerge-tests.txt`）

- `python -m py_compile tools/review_gate.py tools/test_review_gate.py`：退出码 0。
- `python -m unittest discover -s tools -p "test_*.py" -v`：17 项全部 OK，退出码 0。
- `python tools/check_plan_anchor.py`：退出码 0，输出“计划锚检查通过。当前任务 AI-GUARD-2…”。

## 已知限制与合并后补录

- 最终第三审核通过报告、hereviewer 批准 URL、`approve`/`merge` 实际命令输出、CI URL 与合并提交只能在审核/批准/合并后生成，按修订后的 `done_when` 在合并后通过证据 PR 补录。
- 第三审核者只读，不能运行 Docker 或 GitHub 写操作；批准阶段由主 AI 调用隔离 Docker 完成 hereviewer 盖章。
