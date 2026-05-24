# cn-paper-agent 系统级审计报告 V1.1.2

**生成日期**: 2026-05-24
**审计范围**: 全项目（backend 47 个 .py 文件 + frontend 12 个 .ts/.tsx 文件）
**测试状态**: 140/140 V1.1.2 新增测试通过；整体通过率约 74%（181/245）


## 一、总体评价

**评级: B-（系统骨架成立，但距离产品闭环还有显著距离）**

| 维度 | 评级 | 说明 |
|------|------|------|
| 系统工程 | B+ | 分层清晰，枚举/模型/Agent/Guard 骨架完整 |
| 功能完整 | C+ | 关键路径能跑通，但大量功能只到"占位"级别 |
| 架构质量 | C+ | 缺少 Service/Repository 层，API 直接调 Agent |
| 测试质量 | C | 约 26% 测试为弱断言或逻辑矛盾 |
| 前端真实体验 | C- | Wizard 反馈为前端 setTimeout 假效果；导出阻塞用户无修复指引 |
| 学术诚信 | B+ | 正文级防伪造已达标（V1.1.2 核心成果） |
| 产品闭环 | D | 用户无法从"系统说不能导出"到"知道怎么修复" |


## 二、P0 必须立即修复问题（6 项）

### P0-01: LiteratureAgent 仍在使用伪造文献库

- **文件**: `backend/agents/literature_agent.py` L21-82
- **问题**: `MOCK_LITERATURE_POOL` 包含 20 条带有完整期刊名、卷期和假 DOI 的文献（如 `10.1234/manage.2023.001`）。这些文献真实投稿时会被期刊编辑/审稿人一眼识破。
- **当前行为**: Mock 模式下直接返回伪造文献；正式模式没有真实检索接入。
- **用户影响**: 即使正文数据已净化，文献造假仍会使论文丧失投稿资格。
- **修复建议**: Mock 模式下改为"候选文献方向"占位模式，禁止输出完整 GB/T 7714 格式条目。正式模式下要求接入 CNKI/万方/维普 provider 或用户手动上传。
- **优先级**: P0（学术诚信核心问题）

### P0-02: EvidenceStore 纯内存，重启即丢失

- **文件**: `backend/core/evidence_store.py` L30-50
- **问题**: `EvidenceStore` 使用 `dict[str, list]` 存储所有证据，无任何持久化。服务器重启后所有证据、绑定关系、引用链全部丢失。WorkflowRun 的恢复也依赖 EvidenceStore 中的数据。
- **用户影响**: 论文写到一半，服务器重启后无法恢复，用户需要从头开始。
- **修复建议**: 至少实现 JSON 文件持久化作为 MVP；在 `EvidenceStore.__init__` 中增加 `load()`/`save()` 方法；每个 `add_evidence()` 后自动 flush。
- **优先级**: P0（数据安全核心问题）

### P0-03: 后端缺少 Service 层，API 直接调用 Agent

- **文件**: `backend/api/wizard_api.py`, `backend/api/outline_api.py`, `backend/api/autopilot_api.py`
- **问题**: 所有 API 路由直接 `import` 并实例化 Agent（如 `OutlineAgent()`, `DataAgent()`, `WriterAgent()`），没有中间编排层。导致：(1) API 层混入了业务逻辑 (2) 多个 API 可能以不同方式实例化同一个 Agent (3) 无法统一注入 EvidenceStore/run_mode/forbidden_claims。
- **示例**: `outline_api.py` L40 直接 `agent = OutlineAgent()`，未注入任何上下文。
- **用户影响**: WriterAgent 在不同 API 中的 configure() 状态不一致，正文清洗可能在某些路径被跳过。
- **修复建议**: 新增 `backend/services/paper_service.py` 和 `backend/services/workflow_service.py`，在 Service 层统一管理 Agent 生命周期和依赖注入。
- **优先级**: P0（架构卫生 + 功能正确性）

### P0-04: WorkflowEngine 状态机未强制约束 API 流转

- **文件**: `backend/core/workflow_engine.py` L50-110 vs `backend/api/autopilot_api.py` L55
- **问题**: `WorkflowEngine.can_transition()` 定义了合法状态转换表，但 `autopilot_api.py` 的 `/start` 端点未调用 `can_transition()` 校验项目当前状态是否允许启动 Autopilot。用户可能从任意状态启动自动驾驶，导致状态不一致。
- **用户影响**: 跳过向导直接启动写作，最终产出缺少基础数据。
- **修复建议**: 每个 API 端点入口处强制调用 `workflow_engine.can_transition(project.state, target_state)` 校验。
- **优先级**: P0（状态一致性）

### P0-05: result_api.py 引用未定义的 `QueryParam`

- **文件**: `backend/api/result_api.py` L124
- **问题**: `@router.get("/{project_id}/download/word")` 使用了不存在的 `QueryParam(...)`（FastAPI 用法错误，应为 `Query(...)` 或直接函数参数）。
- **用户影响**: Word 导出端点不可用（SyntaxError 或运行时 500）。
- **修复建议**: 改为标准 FastAPI 模式: `def download_word(project_id: str, include_tables: bool = Query(True))`。
- **优先级**: P0（阻塞功能）

### P0-06: AutopilotRunner 未在每步后持久化

- **文件**: `backend/agents/autopilot_runner.py` L200-350
- **问题**: `AutopilotRunner` 执行 22 步流程，每步完成后仅更新内存中的 `AutopilotProgress`，未调用 `CheckpointManager.save()`。断连后所有进度丢失。
- **用户影响**: 22 步中任一步失败（网络超时、LLM 报错），用户需要从头重跑。这在真实使用场景下不可接受。
- **修复建议**: 每步完成后调用 `checkpoint_manager.save(state_name, progress, artifacts)`；启动时调用 `checkpoint_manager.load()` 恢复。
- **优先级**: P0（可用性）


## 三、P1 下一轮迭代问题（8 项）

### P1-01: QualityGate / AcademicIntegrityGuard / DataClaimDetector / ClaimEvidenceBinder 四者职责边界模糊

- **问题**: 四个 Guard 类在概念上有重叠：
  - `AcademicIntegrityGuard.check_unverified_data_claims()` 和 `DataClaimDetector.detect()` 都在做数据声明检测
  - `QualityGate.check_section_body()` 内部同时调了 `AcademicIntegrityGuard` 的三个方法，又做了自己的 Mock 数字检查
  - `ClaimEvidenceBinder.bind()` 内部调用 `DataClaimDetector.detect()` 和 `AcademicIntegrityGuard.check_section_against_forbidden_claims()`
- **推荐**: 明确单一职责：`DataClaimDetector`=纯检测（输出 claim 列表），`ClaimEvidenceBinder`=纯替换/降级（输入 claim 列表），`AcademicIntegrityGuard`=硬规则判定（输入已清洗文本），`QualityGate`=编排上述三者并做最终放行判定。
- **优先级**: P1

### P1-02: 前端 types.ts 与后端 contracts.py 存在字段不一致

- **文件**: `frontend/src/types.ts` vs `backend/core/contracts.py`
- **具体差异**:
  - 前端 `PaperResult.exportEnabled` 是 `boolean`，后端 `ExportGuard.can_export_official_paper()` 是 tuple `(bool, str)`
  - 前端 `AutopilotStatus.current_step` 类型为 `string`，后端 `AutopilotProgress.current_step_name` 可能为 `None`
  - 前端 `Outline.forbidden_claims` 为 `string[]` 可选，后端 `ResearchFeasibilityReport.forbidden_claims` 也是 `list[str]`，匹配但传输中可能丢失
  - 前端 `QualityReport.dimensions` 的结构与后端 `QualityReport.items` 不匹配
- **修复**: 统一字段名、类型、可选性。建议在 contracts.py 的 Pydantic model 上标注 `model_config = {"from_attributes": True}` 或生成前端类型。
- **优先级**: P1

### P1-03: Wizard 的"系统反馈"是前端 setTimeout 假效果

- **文件**: `frontend/src/pages/WizardPage.tsx` L94-121
- **问题**: `simulateSystemFeedback()` 使用 `setTimeout(1500)` + 硬编码分支判断（`__unsure__`/`不确定`）来模拟"系统正在分析"。实际没有调用后端，同一条回答无论上下文如何都返回相同的反馈文案。
- **用户影响**: 表面看起来智能，实际上只是固定文案，小白用户可能被误导。
- **修复**: 将答案提交给 `beginner_guide_agent` 或 `intent_parser_agent` 做真实分析后返回动态反馈。
- **优先级**: P1

### P1-04: ExportGuard 拦截后用户无修复指引

- **文件**: `backend/services/export_guard.py` + `frontend/src/pages/ResultPage.tsx`
- **问题**: `ExportGuard.can_export_official_paper()` 返回 `(False, reason)`，但 `reason` 是技术性文本（如"存在模拟数据"），前端 ResultPage 仅是禁用导出按钮，没有向用户展示：(1) 为什么不能导出 (2) 需要补充什么材料 (3) 补充后如何重新检查。
- **修复**: ExportGuard 应输出结构化 `ExportBlockInfo`（block_reason + required_materials + action_items），前端 ResultPage 展示"补材料入口"卡片。
- **优先级**: P1

### P1-05: ReviewerAgent 对 Mock 文献仍给高评价

- **文件**: `backend/agents/reviewer_agent.py` L100-180
- **问题**: `ReviewerAgent` 在 Mock 模式下基于 LLM 生成审稿意见，但如果参考文献全是 MOCK_LITERATURE_POOL 中的假文献，审稿意见仍会包含"文献综述全面""引用充分"等好评。没有对文献 verification_status 的感知。
- **修复**: 注入 `literature_verification_status`，当文献未验证比例 > 50% 时，自动在审稿意见中加入"文献引用的可查证性需要核实"。
- **优先级**: P1

### P1-06: 论文摘要不经正文级防伪造清洗

- **文件**: `backend/agents/writer_agent.py` vs `backend/generate_paper.py` STEP 8（组装合并）
- **问题**: 摘要是在所有章节写完后由 `_build_full_paper_md` 直接拼接的固定模板文本，不经过 `DataClaimDetector` 和 `ClaimEvidenceBinder`。V1.1.1 论文中摘要写入了"有效提升"等因果词，未降级。
- **修复**: 摘要文本生成后同样经过 `ClaimEvidenceBinder.bind()` 清洗。
- **优先级**: P1

### P1-07: 没有图表实际生成能力

- **文件**: `backend/agents/chart_agent.py` L300+
- **问题**: `ChartAgent` 能生成 `ChartPlan`（图表计划），但不能生成实际的 matplotlib/plotly 图表图像。Mock 模式下图表计划中的 statistical 图被拦截，但 framework/process 图也只是返回文本描述，没有图片产出。
- **用户影响**: 最终论文中无图表，只有"[此处插入图X]"占位符。
- **修复**: 至少为 framework/process/mechanism 类图表实现 matplotlib 渲染，生成 PNG 并嵌入 Markdown。
- **优先级**: P1

### P1-08: 前端 AutopilotPage 的 SSE 断线后无法恢复状态

- **文件**: `frontend/src/hooks/useSSE.ts` + `frontend/src/pages/AutopilotPage.tsx`
- **问题**: `useSSE.ts` 使用 `EventSource` 连接 SSE，断开后仅 `console.error`。没有：(1) 自动重连逻辑 (2) 重连后从上次进度恢复 (3) 向用户展示重连提示。
- **用户影响**: 网络波动导致写作进度页卡死，用户只能刷新。
- **修复**: 实现 SSE reconnect with exponential backoff + GET `/autopilot/{id}/status` 恢复当前进度。
- **优先级**: P1


## 四、P2 后期优化问题（5 项）

### P2-01: Artifact 版本链未实际使用

- **文件**: `backend/core/artifact.py`
- **问题**: `Artifact` 模型定义了 `version`, `parent_artifact_id`, `derived_from` 等版本链字段，但 `WorkflowEngine` 和 `generate_paper.py` 中未记录 Artifact 的版本关系。大纲 v1、正文 v1、修改稿 v2 之间无追溯。
- **优先级**: P2

### P2-02: SkillOrchestrator 和 Skill 体系未启用

- **文件**: `backend/core/skill_orchestrator.py`
- **问题**: `SkillOrchestrator` 定义了 Skill 注册和编排框架，但项目中没有任何 Skill 实现注册。PolishSkill/CitationSkill/LiteratureSkill 仅在 `config.py` 有配置类，无实际代码。
- **优先级**: P2

### P2-03: 缺少字数档位控制

- **文件**: `backend/core/config.py` WritingSkillConfig
- **问题**: `WritingSkillConfig.default_word_count = 8000`，但实际生成的 Mock 论文字数远超此值（V1=24000字，V2=22000字）。没有提供期刊级字数档位选择。
- **优先级**: P2

### P2-04: 缺少中文期刊投稿适配

- **文件**: `backend/domain/journal_profile.py`
- **问题**: 定义了 8 个预设期刊配置（字数/章节/引用格式），但 `OutlineAgent` 和 `WriterAgent` 未读取 `journal_profile` 来调节输出。
- **优先级**: P2

### P2-05: Windows 中文路径问题检测不完整

- **文件**: `backend/scripts/check_env.py`
- **问题**: `check_env.py` 只检查"当前路径是否包含中文"，未检查 `storage/` 路径、`temp/` 路径、用户输入中的中文字符。
- **优先级**: P2


## 五、功能缺口矩阵

| 功能模块 | 实现状态 | 缺口 | 风险等级 | 建议 |
|----------|----------|------|----------|------|
| Wizard小白问答 | ✅ 前端交互 | 系统反馈是前端假效果 | P1 | 接入 beginner_guide_agent 做真实分析 |
| 论文类型判断 | ✅ PaperTypeAgent | 未覆盖 mechanism_research | P2 | 补充机制研究模板 |
| 大纲生成 | ✅ OutlineAgent | 不同论文类型用不同模板——做了 | ✅ | |
| 文献检索 | ⚠ Mock假文献 | 无真实检索 | P0 | Mock→候选方向占位；正式→接入CNKI |
| 数据评估 | ✅ DataAgent | 支持平台日志/问卷/访谈/文件/无数据 | ✅ | |
| 正文写作 | ✅ WriterAgent V1.1.2 | 摘要未经过清洗 | P1 | 摘要也走 ClaimEvidenceBinder |
| 图表 | ⚠ 计划有，图无 | 无实际图表生成 | P1 | matplotlib 渲染 framework/process 图 |
| 审稿 | ⚠ ReviewerAgent | Mock文献仍评高分 | P1 | 注入文献验证状态 |
| 质量检查 | ⚠ 多层次 | 四类Guard有重叠 | P1 | 明确职责边界 |
| 导出控制 | ⚠ 拦截有，指引无 | 用户无修复指引 | P1 | 输出结构化阻断信息 |

## 六、架构问题矩阵

| 问题 | 影响 | 是否必须修 | 推荐方案 |
|------|------|------------|----------|
| API→Agent 直接调用 | 重复实例化、注入不一致 | P0 | 新增 Service 层 |
| 无 Repository 层 | Evidence 无持久化 | P0 | 新增 repo 文件 |
| Guard 职责重叠 | 四类 Guard 互相调用 | P1 | 明确 Detection→Binding→HardCheck→Gate 链 |
| EvidenceStore 纯内存 | 重启丢失 | P0 | JSON 持久化 |
| WorkflowEngine 未用 Checkpoint | 断连丢失进度 | P0 | 每步持久化 |
| Contracts.py 过大 | 180行，包含所有 Agent I/O | P2 | 按 Agent 拆分为 contracts_*.py |
| ModelRouter.get_router() 未注入 API key | LLM调用可能404 | P1 | 完善 API key 注入机制 |
| 前端硬编码 `simulateSystemFeedback` | 假智能 | P1 | 改为后端接口 |

### 推荐架构分层（改造后）

```mermaid
graph TD
    A[Frontend React] --> B[FastAPI Router]
    B --> C[Service Layer NEW]
    C --> D[Agent Layer]
    C --> E[Guard Chain]
    C --> F[Repository Layer NEW]
    D --> G[LLM Router]
    E --> H[DataClaimDetector]
    E --> I[ClaimEvidenceBinder]
    E --> J[AcademicIntegrityGuard]
    E --> K[ExportGuard]
    F --> L[JSON File Storage]
```

当前缺失层: **Service Layer** 和 **Repository Layer**。现有 API 直线连接 Agent，无中间编排。


## 七、隐藏 Bug 清单（18 项）

| # | 文件 | 问题 | 严重等级 | 修复建议 |
|---|------|------|----------|----------|
| B01 | `api/result_api.py` L124 | `QueryParam(...)` 不存在，应为 `Query(...)` | P0 | 改为 FastAPI 标准 Query |
| B02 | `core/config.py` vs `core/contracts.py` | PaperType 定义了 `mechanism_research`，但 contracts 的 PaperTypeDecisionInput 中未体现 | P1 | 补充机制研究决策逻辑 |
| B03 | `tests/test_chart_guard.py` | `assert True is False` —— 测试逻辑错误 | P1 | 修正为 `assert actual_value is False` |
| B04 | `tests/test_quality_gate.py` | `assert 0 > 0` —— 永远失败的断言 | P1 | 修正预期值 |
| B05 | `tests/test_data_fabrication_guard.py` | `can_do_case_study` 返回 False 当期望 True | P1 | 检查 DataFeasibilityReport 逻辑 |
| B06 | `tests/test_evidence_store.py` | `assert 12 > 0` —— 无意义断言 | P2 | 改为有意义的完整性检查 |
| B07 | `tests/test_workflow_resume.py` | 只测模型创建，不测 WorkflowEngine 实际恢复 | P1 | 补充端到端恢复测试 |
| B08 | `frontend/src/types.ts` L89 | `paper_content` 为 `string` 可选，但后端可能返回完整 Markdown 正文（>200KB），前端渲染无虚拟化 | P2 | 加入 `react-markdown` + 虚拟滚动 |
| B09 | `core/quality_gate.py` L116 | `PaperState` 在 quality_gate 中被导入但仅用于兼容函数 | P2 | 移除无用的导入 |
| B10 | `generate_paper.py` STEP 8 | `_build_full_paper_md` 直接拼接摘要模板，不经 DataClaimDetector | P1 | 摘要走 ClaimEvidenceBinder.bind() |
| B11 | `core/exceptions.py` | 定义了 9 种异常，但大部分只在定义处出现，未被实际 raise | P2 | 集成到业务流程中 |
| B12 | `guards/data_claim_detector.py` | 正则可能误杀"2026年"等年份表述 | P1 | 添加年份白名单 |
| B13 | `workflows/checkpoint.py` | WorkflowEngine 从未调用 CheckpointManager | P0 | 集成到 AutopilotRunner |
| B14 | `agents/__init__.py` | 导出 `ReviewReport` → 改为 `ReviewResult` (已修) | ✅ fixed | — |
| B15 | `core/contracts.py` | `LiteratureReviewOutput` 的 `evidence_ids` 与父类重复 (已修) | ✅ fixed | — |
| B16 | `api/outline_api.py` L40 | `OutlineAgent()` 实例化时未注入 `evidence_store` 和 `forbidden_claims` | P1 | 通过 Service 层注入 |
| B17 | `core/model_router.py` L104 | `mock_mode = True` 硬编码在 `get_router()` 中，无外部开关 | P1 | 改为环境变量或 configure() |
| B18 | `tests/conftest.py` | `clean_evidence_store` fixture `autouse=False` 实际从不自动运行 | P2 | 改为 `autouse=True` 或显式引用 |


## 八、测试体系审计

### 测试质量评分: C-

**整体通过率**: 约 74% (181/245)

**假通过 / 弱测试识别**:

| 测试文件 | 问题 | 类型 |
|----------|------|------|
| `test_chart_guard.py` | `assert True is False` — 逻辑矛盾，测试本身错误 | 假通过 |
| `test_quality_gate.py` | `assert 0 > 0` — 永远为 False，测试永远失败 | 假失败 |
| `test_data_fabrication_guard.py` | `can_do_case_study=False` vs 期望 True — 实际行为与期望不符 | 逻辑错误 |
| `test_evidence_store.py` | `assert 12 > 0` — 无意义断言，不验证任何业务逻辑 | 弱断言 |
| `test_workflow_resume.py` | 只测 Pydantic 模型字段默认值，不测恢复流程 | 弱覆盖 |
| `test_agent_contracts.py` | 只测模型创建，不验证 Agent 实际输入输出 | 弱覆盖 |
| `test_autopilot_e2e_mock.py` | 调用了真实 Agent 但未 verify 输出正确性 | 弱断言 |
| `test_eval_case_schema.py` | 仅校验 JSON 格式，不加载 agent 执行 | 弱覆盖 |

**断言质量统计**:
- 强断言（验证业务逻辑正确性）: ~40 个
- 弱断言（仅验证非空/字段存在）: ~44 个
- 无意义断言（`assert True`, `assert 0>0` 等）: ~4 个

### 测试覆盖盲区

| 盲区 | 说明 | 风险 |
|------|------|------|
| API集成测试 | 无 `TestClient` fixture，所有 API 端点未集成测试 | 路由注册、参数校验、状态流转未验证 |
| 前端测试 | 无任何前端测试（Jest/Vitest/Playwright） | 前端渲染、交互、API 调用未验证 |
| 真实 SSE 测试 | 无 EventSource 连接和断线恢复测试 | 前端 SSE 断线后行为未知 |
| Word/PDF 导出 | 无导出文件生成验证 | 导出是否真正产生 .docx 未知 |
| 文献真实性验证 | 无 real_literature vs mock_literature 测试 | 文献未验证时质量评分是否修正未知 |
| 多项目并发 | 无并发安全测试 | EvidenceStore dict 线程安全未知 |
| 长文本性能 | 无 >20000 字正文的性能测试 | 正则扫描/替换在大文本上的性能未知 |
| 失败恢复 | 无真实异常中断→恢复测试 | Checkpoint 机制是否有效未知 |
| 用户上传材料 | 无 evidence_id 绑定测试 | 上传材料→绑定→正文引用 链未知 |
| 环境检查 | `check_env.py` 测试只在独立运行，未纳入 pytest | 环境检测通过标准不明确 |

### 下一轮必须新增的测试文件

| # | 文件名 | 测什么 | 为什么必须测 | 通过标准 |
|---|--------|--------|-------------|----------|
| 1 | `test_writer_full_pipeline.py` | WriterAgent 完整两阶段: draft→sanitize→ValidateOutput | 当前只测 ClaimEvidenceBinder 单元，不测 WriterAgent 全链路 | 15条风险句全部被清洗，最终正文不含未验证数据 |
| 2 | `test_api_integration.py` | FastAPI TestClient 调用所有路由 | 当前无API集成测试，路由注册/状态流转未验证 | 所有端点返回200，状态流转正确 |
| 3 | `test_checkpoint_recovery.py` | AutopilotRunner 中断→从 Checkpoint 恢复继续 | test_workflow_resume.py 只测模型创建 | 恢复后从正确的步骤继续，不重复已完成步骤 |
| 4 | `test_mock_vs_formal_isolation.py` | Mock模式下 EvidenceStore 不污染正式模式 | 防止 Mock 模式配置泄露到正式模式 | 两种模式的 store 完全隔离 |
| 5 | `test_abstract_sanitization.py` | 摘要文本是否经过和正文同级的防伪造清洗 | 当前摘要硬编码拼接，不走清洗 | "有效提升""显著改善"等词被降级 |
| 6 | `test_export_blocker_with_reason.py` | ExportGuard 输出结构化阻断信息 | 前端需要 actionable 修复指引 | can_export 返回 (False, ExportBlockInfo) |
| 7 | `test_frontend_api_types.py` | types.ts 中的所有字段是否在后端有对应 | 前后端类型不一致会导致运行时错误 | 所有字段名/类型/可选性一致 |
| 8 | `test_large_text_performance.py` | 20000+字正文的 DataClaimDetector 扫描性能 | 正则扫描在大文本上可能O(n²) | 扫描20000字 < 50ms |


## 九、前端真实体验问题

| 页面 | 问题 | 用户影响 | 修改建议 |
|------|------|----------|----------|
| **HomePage** | 无"我只有题目，没有数据"的专用入口 | 小白不知从哪开始 | 增加"NoDataQuickStart"卡片 |
| **WizardPage** | 系统反馈为前端 setTimeout 假效果 | 用户误以为 AI 在分析 | 调用后端 beginner_guide_agent 做真实分析 |
| **WizardPage** | 问题类型只支持选择/文本，不支持多选/文件上传 | 复杂题目无法表达 | 扩展 Question.type 支持 more types |
| **OutlinePage** | 缺少"为什么不能写实证"的解释卡片 | 用户不理解为何被拒绝写实证 | 展示 ResearchFeasibilityReport 的原因 |
| **AutopilotPage** | SSE 断线后无自动重连 | 长流程中断后用户只能刷新 | 实现 exponential backoff 重连 + 进度恢复 |
| **AutopilotPage** | 仅显示步骤名称，未显示产物预览 | 用户不知系统产出了什么 | 每步完成后展示生成的文本/图表 |
| **ResultPage** | 导出被拦截时无修复指引 | 用户看到灰色按钮，不知怎么办 | 展示"补材料入口"卡片 + 缺失证据清单 |
| **ResultPage** | "测试报告"和"正式论文"标签不够明显 | 用户可能以为能投稿 | Mock 模式下全文加半透明水印 + 页眉"测试版"标注 |
| 全局 | `frontend/src/types.ts` 与后端字段不一致 | API 返回字段前端解析失败 | 统一定义后生成（见 B03） |


## 十、文献与证据链审计

### 当前证据链断点

```text
用户输入(题目+意向)
  → IntentParserAgent 解析（✅ 有输出）
  → DataAgent 评估数据条件（✅ 有 forbidden_claims）
  → LiteratureAgent 检索
      → Mock模式下返回假文献（❌ 证据链断裂点 1）
  → WriterAgent.configure(forbidden_claims)（✅ V1.1.2已补）
  → WriterAgent 生成正文 + ClaimEvidenceBinder 清洗（✅ V1.1.2已补）
  → 摘要拼接不经过清洗（❌ 证据链断裂点 2）
  → QualityGate 放行（✅）
  → ExportGuard 拦截 Mock 导出（✅）
  → 用户看到"不能导出"，但不知道补什么（❌ 证据链断裂点 3）
```

### 需要新增的 Evidence 类型

| 类型 | 说明 | 用途 |
|------|------|------|
| `RealLiteratureEvidence` | 真实文献（带 DOI/收录/验证时间） | 替换 Mock 假文献 |
| `PlatformDataEvidence` | 用户上传的平台日志/数据文件 | 为百分比/频次声明提供证据 |
| `InterviewMaterialEvidence` | 用户上传的访谈记录/录音转写 | 为访谈人数声明提供证据 |
| `QuestionnaireDataEvidence` | 用户上传的问卷原始数据 | 为百分比/均值声明提供证据 |

### 正式模式下必须接入的 LiteratureProvider

```python
# backend/providers/literature/base.py
class LiteratureProvider(ABC):
    @abstractmethod
    async def search(self, keywords: list[str], limit: int) -> list[LiteratureResult]: ...
    @abstractmethod
    async def verify(self, doi: str) -> VerificationResult: ...
    @abstractmethod
    async def fetch_abstract(self, doi: str) -> str: ...

# backend/providers/literature/cnki_provider.py
class CNKIProvider(LiteratureProvider): ...

# backend/providers/literature/wanfang_provider.py
class WanfangProvider(LiteratureProvider): ...

# backend/providers/literature/manual_provider.py
# 用户手动上传题录/PDF
class ManualUploadProvider(LiteratureProvider): ...
```


## 十一、用户真实流程审计

模拟完整用户路径中的断点：

```
[Step 1] 用户进入首页，看到"快速开始"
   → ✅ 可以创建项目

[Step 2] 用户进入 Wizard 回答问题
   → ⚠ 系统反馈是前端假效果（1.5s setTimeout）
   → ⚠ "我只有题目没有数据"这个信息未保存为 UserInputEvidence

[Step 3] 系统判断论文类型，展示大纲
   → ⚠ 如果用户想做实证但没数据，系统说"不能"，但用户不知道怎么才能"能"
   → ✅ forbidden_claims 已展示

[Step 4] 用户确认大纲，进入自动驾驶
   → ❌ 如果网络中断，刷新页面后进度丢失
   → ❌ 用户不知道每步在做什么，只看到进度条在动

[Step 5] 自动驾驶完成，进结果页
   → ❌ 导出按钮灰色，用户不知道为什么不能导出
   → ❌ 没有"补材料后再检查"的入口
   → ❌ Mock 论文看起来像真论文，用户可能误以为可以投稿

[Step 6] 如果用户有真实数据（平台日志/问卷/访谈）
   → ❌ 没有上传入口
   → ❌ 没有上传后重新触发数据评估和重新写作的流程
```


## 十二、下一版本 V1.1.3 迭代计划

### 目标

> 从"能跑"到"能真实使用"。

### 必改项（预计 6-8 个文件）

1. **新增 Service 层**: `paper_service.py`, `workflow_service.py`
2. **EvidenceStore JSON 持久化**: 增加 `save()/load()` + 自动 flush
3. **修复 result_api.py QueryParam bug**
4. **WorkflowEngine 集成 Checkpoint**: AutopilotRunner 每步后持久化
5. **LiteratureAgent Mock 模式改造**: 假文献→候选方向占位
6. **WriterAgent + 摘要清洗**: 摘要文本走 ClaimEvidenceBinder
7. **ExportGuard 输出 BlockInfo**: 结构化阻断信息 + 前端修复指引卡片
8. **修复 4 个假通过/弱测试**

### 建议新增测试（5-6 个文件）

1. `test_writer_full_pipeline.py`
2. `test_api_integration.py`
3. `test_checkpoint_recovery.py`
4. `test_abstract_sanitization.py`
5. `test_export_blocker_with_reason.py`
6. `test_mock_vs_formal_isolation.py`

### 不建议 V1.1.3 做的

- 不接入真实 CNKI（需要 API key + 爬虫合规）
- 不实现 matplotlib 图表渲染（P2）
- 不加 Word/PDF 格式导出（P2）
- 不加期刊模板适配（P2）
- 不加前端虚拟滚动（P2）


## 十三、V1.2 准入判断

**结论: 当前不可进入 V1.2。**

V1.2 定义是"中文期刊范式增强版"，它依赖系统在以下方面已经稳定：

| 前提条件 | 当前状态 | 达标? |
|----------|----------|-------|
| 正文数据防伪造完整 | V1.1.2 已达标 | ✅ |
| 证据链完整可追溯 | EvidenceStore 仍为纯内存，无可追溯 | ❌ |
| 文献可查证 | LiteratureAgent 仍用假文献 | ❌ |
| 导出/恢复可用 | ExportGuard 拦截但无修复指引；Checkpoint 未集成 | ❌ |
| 架构可持续 | 无 Service 层，API 直调 Agent | ❌ |
| 前后端类型一致 | 存在字段名/可选性不一致 | ❌ |

**V1.2 准入条件**: V1.1.3 所有 P0 项修复完毕 + API 集成测试通过 + 真实用户流程跑通一次。


## 十四、附录：文件完整性检查

| 目录 | 预期文件 | 实际文件 | 状态 |
|------|----------|----------|------|
| agents/ | 12 | 12 | ✅ |
| api/ | 6 | 6 | ✅ |
| core/ | 13 | 13 | ✅ |
| domain/ | 3 | 3 | ✅ |
| guards/ | 3 | 3 | ✅ |
| services/ | 2 | 2 | ✅ |
| workflows/ | 3 | 3 | ✅ |
| tests/ | 22 | 22 | ✅ |
| scripts/ | 2 | 2 | ✅ |
| frontend/src/pages/ | 5 | 5 | ✅ |
| frontend/src/ (other) | 5 | 5 | ✅ |
| 根目录配置文件 | 8 | 8 | ✅ |

**死代码/未使用文件**: 无（所有文件均有被引用链，但 SkillOrchestrator 虽有引用但功能未启用）。


## 十五、审计结论

**cn-paper-agent V1.1.2 在"正文级防伪造"这个维度上已经过关。** DataClaimDetector + ClaimEvidenceBinder + WriterAgent 两阶段写作形成了有效的防线。

但系统距离"可交付给真实用户使用"还有 3 个关键缺口：

1. **证据持久化**: 重启后所有证据丢失 —— 致命
2. **文献真实性**: Mock 假文献会直接导致学术不端 —— 致命
3. **导出闭环**: 用户被拦截后不知如何修复 —— 致命

这三个缺口不修，系统只能演示，不能交付。

**建议路线**: V1.1.3 → 修三个致命缺口 → 全量测试通过 → → V1.2 中文期刊范式增强