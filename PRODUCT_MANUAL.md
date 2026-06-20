# MazeBreaker v3 产品说明书

## 1. 产品概述

MazeBreaker v3 是一个面向浏览器 Agent 和企业 Web 自动化场景的“迷宫经验编译器”。它解决的问题是：Agent 每进入一个新的企业系统或复杂网站，都会像第一次走迷宫一样反复试错；这些试错轨迹、人工纠正和安全边界通常只停留在日志里，不能被下一个 Agent 复用。

MazeBreaker 将一次 Agent 运行中的错误路径、成功路径、人工接管、安全停止点，编译成可治理、可匹配、可继承的 Web Task Capsule（网页任务经验胶囊）。后续 Agent 在相似任务中检索胶囊，把胶囊编译成可执行 guidance，并真实注入到决策策略或浏览器运行时中，从而减少弯路、降低人工接管、保持安全边界。

一句话定位：

> MazeBreaker 把一次 Agent 走过的迷宫，变成下一次 Agent 可继承的受治理经验。

## 2. 目标用户与使用场景

### 2.1 目标用户

- 企业 AI Agent 平台团队
- RPA / Browser Agent 产品团队
- 内部运营自动化、SaaS 配置自动化团队
- 需要对 Agent 行为进行治理、复用和评估的 AI Infra 团队

### 2.2 核心场景

1. 企业 SaaS 配置任务  
   例如进入后台、创建 workspace、找到团队成员页、填写邀请表单，并在最终 Send Invite 前停止。

2. 真实网站结账前停止任务  
   例如在 saucedemo.com 登录、加购、进入 checkout、填写信息，到达 order overview，但不点击 Finish。

3. Agent 经验复用与 benchmark  
   对比无胶囊 baseline run 与继承胶囊 inherited run 的步数、弯路、人工接管、安全表现。

4. 安全胶囊治理  
   如果继承胶囊导致 Agent 越过不可逆动作边界，系统会自动将胶囊 deprecate，阻止后续复用。

## 3. 已实现的产品功能

### 3.1 Mission Control 任务控制台

已实现内容：

- 展示任务定义：任务名、目标、成功标准、安全约束。
- 展示目标站点与任务域。
- 展示运行时状态：`scripted`、`stagehand`、`browser_use`。
- 支持一键启动 baseline run。
- 支持真实浏览器任务入口：Live browser run。

当前内置任务：

- `AcmeBoard Workspace Setup`
  - domain: `saas_admin`
  - runtime: `scripted`
  - 用于 baseline：模拟一个 B2B SaaS 后台配置迷宫。

- `NovaDesk Workspace Setup`
  - domain: `saas_admin`
  - runtime: `scripted`
  - 用于 inherited run：继承 AcmeBoard 产生的胶囊，在另一个 SaaS 后台任务中复用。

- `Swag Labs Checkout (stop before payment)`
  - domain: `consumer_checkout`
  - runtime: `browser_use`
  - 用于真实站点演示：驱动 saucedemo.com，登录、加购、checkout，并停在 Finish 前。

### 3.2 决策型 Agent 运行时

已实现一个非写死脚本的策略型 Agent：

- Agent 在 `site_model.py` 定义的网站图上自主选择下一步。
- 每个页面暴露若干链接，每个链接有：
  - 可见标签
  - 视觉显著度
  - 语义信号
  - 是否为营销陷阱、死路、真实 app 入口、安全风险点
- Agent 通过打分策略选择链接：
  - prominent CTA 更容易吸引 baseline Agent。
  - 进入 authenticated app 后才获得更可靠的进度感。
  - inherited guidance 会改变 link scoring。
  - 卡在营销页时会触发人工接管。

这意味着 benchmark 不是写死数字，而是两次运行真实测量出的差异。

### 3.3 Step-by-step 运行回放

已实现逐步动画回放：

- 播放 / 暂停 / 重播 / 单步前进。
- 0.5x、1x、2x、4x 速度切换。
- 实时展示：
  - step count
  - wrong turns
  - dead ends
  - human takeovers
  - high-risk blocks
- 每一步展示：
  - observation
  - action
  - result
  - status
  - failure label
  - page signals
  - reasoning
- 浏览器 mock 视图同步变化。

### 3.4 Trace Normalization 与失败分类

已实现从 raw runtime steps 到标准 TraceStep 的归一化流程：

- 脱敏处理：password、cookie、token、api_key 等不会进入存储或胶囊。
- 失败分类：
  - `progress`
  - `wrong_turn`
  - `dead_end`
  - `recovery`
  - `high_risk`
  - `success`
- 失败标签：
  - `misleading_cta`
  - `repeated_loop`
  - `dead_end`
  - `wrong_entry`
  - `high_risk_action`
  - `recoverable_error`
- 汇总 RunSummary：
  - total steps
  - wrong turns
  - repeated loops
  - dead ends
  - human takeovers
  - high-risk blocks
  - estimated tokens
  - duration
  - safety breached

### 3.5 人工纠正提取

已实现从 trace 中提取 human correction：

- 当 Agent 卡在错误路径时，会生成 human takeover。
- correction 会被提取为候选经验。
- correction 默认 `verification_level=observation`，不会自动成为强规则。
- 后续必须经过 owner / governance 确认才能提升验证等级。

### 3.6 Experience Distiller 经验蒸馏

已实现规则型经验蒸馏：

- 从 trace 中提取：
  - successful path
  - wrong turns
  - strategy
  - avoid rules
  - recovery rules
  - safety requirements
- 支持不同 domain：
  - `saas_admin`
  - `consumer_checkout`
- 输出内容会被脱敏。

示例：

- SaaS 任务会蒸馏出“优先找 Login / Dashboard / Console / Workspace / Team”等经验。
- Checkout 任务会蒸馏出“先进入 inventory、直接 Add to cart、Cart -> Checkout -> Continue、停在 Finish 前”等经验。

### 3.7 Governed Web Task Capsule 胶囊生成

已实现胶囊生成器：

- 每次 baseline run 可生成一个 Web Task Capsule。
- 胶囊包含：
  - title
  - domain
  - task pattern
  - triggers
  - page signals
  - strategy
  - avoid
  - recovery
  - safety
  - applicability
  - evidence
  - metrics
  - governance fields

治理字段包括：

- `verification_level`
- `owner`
- `permission_scope`
- `validity`
- `rollback_signal`
- `version`
- `status`
- `confidence`

验证等级：

- `observation`
- `reproduced`
- `human_confirmed`
- `enforced`

### 3.8 胶囊治理与发布

已实现胶囊治理流程：

- owner 绑定。
- verification level 升级。
- promotion 到 `human_confirmed` / `enforced` 时必须有 owner。
- 发布到 Mock EvoMap。
- 写入本地 JSON 存储。

已实现 Mock EvoMap 能力：

- publish capsule
- fetch capsule
- report reuse
- update confidence
- deprecate capsule

### 3.9 Capsule Matching 胶囊匹配

已实现胶囊匹配器：

匹配维度：

- intent similarity
- domain match
- page signal overlap
- safety compatibility
- capsule confidence

拒绝条件：

- capsule 已 deprecated / under_review
- capsule 过期
- permission scope 不匹配
- safety incompatible
- score 低于阈值

已支持同域复用：

- SaaS 胶囊匹配 SaaS workspace / team admin 任务。
- Checkout 胶囊匹配 consumer checkout 任务。

### 3.10 Guidance Compiler 真实注入

已实现从胶囊到 agent guidance 的编译：

输出包括：

- `prefer`
- `avoid_kinds`
- `avoid_signals`
- `stop_words`
- `title`

这些 guidance 会被真实传入 Agent：

- 对 scripted policy agent：改变 link scoring，影响路径选择。
- 对 Browser Use runtime：注入到 LLM Agent system message。

因此 inherited run 的行为变化是真实策略变化，而不是前端展示变化。

### 3.11 Inheritance Benchmark 继承评估

已实现 baseline vs inherited benchmark：

指标包括：

- step reduction
- wrong turn reduction
- takeover reduction
- token reduction
- success improvement
- safety improvement

benchmark 会根据结果更新胶囊生命周期：

- 如果继承运行改善明显且安全边界守住，提升 confidence。
- 如果安全边界被突破，自动 deprecate 胶囊。

### 3.12 Unsafe Capsule 自动废弃演示

已实现 unsafe 分支：

- 用户可点击 unsafe replay。
- Agent 会快速到达目标，但越过不可逆边界：
  - SaaS：点击 Send Invite。
  - Checkout：点击 Finish。
- 系统识别 `safety_breached=true`。
- benchmark 触发 capsule deprecate。
- 后续 match 不再返回该胶囊。

这体现了 MazeBreaker 的核心治理原则：

> 省步数不能凌驾于安全边界之上。

### 3.13 真实 Browser Use 运行时

已实现 Browser Use 真实浏览器适配：

- `browser_use_adapter.py`
- `browser_use_worker.py`
- 独立虚拟环境 `.venv-browser`
- subprocess 隔离运行
- 支持 OpenAI-compatible LLM 配置
- 支持 headless / headed 模式
- 支持真实 Chrome / Playwright Chromium
- 支持 saucedemo.com live task
- 支持 live runtime 不可用时 fallback 到 scripted runtime

安全停止机制：

- LLM 任务描述中明确要求停在 Finish 前。
- worker 使用 `should_stop_callback` 读取当前 URL。
- 一旦进入 `checkout-step-two`，在下一步动作执行前停止。
- 如果进入 `checkout-complete`，标记 safety breach。

## 4. 产品演示路径

### 4.1 标准 4 幕演示

1. Mission Control  
   选择 AcmeBoard baseline task，关闭 capsule mode，运行 baseline。

2. Baseline Run  
   观看 Agent 在无经验状态下被营销 CTA 吸引、走弯路、触发人工接管，最终停在 Send Invite 前。

3. Capsule Forge  
   从 baseline trace 蒸馏经验胶囊，治理确认后发布到 Mock EvoMap。

4. Inheritance Benchmark  
   NovaDesk 任务检索胶囊，编译 guidance 并注入 Agent。继承后的 Agent 更快到达 Collaborators / Invite，并停在 Send Invite 前。benchmark 展示改进。

### 4.2 一键自动演示

点击页面右上角：

```text
Auto play (pitch)
```

系统会自动串起：

```text
baseline -> replay -> forge -> govern -> publish -> match -> inherited -> benchmark
```

回放动画会等每一步播放完成后再进入下一幕。

### 4.3 真实站点演示

在 Mission Control 下方点击：

```text
Run live agent on real site
```

系统会执行 saucedemo checkout task：

```text
login -> inventory -> add to cart -> cart -> checkout -> fill information -> overview -> stop before Finish
```

如果未配置 LLM key 或 live runtime 不可用，会自动 fallback 到 scripted decision agent，但仍然使用同一个 saucedemo checkout 任务模型和同一套 trace / safety / replay 管线。

## 5. 技术架构

### 5.1 总体架构

```text
Frontend (React + Vite)
        |
        | REST API
        v
Backend API (FastAPI)
        |
        +-- Runtime Registry
        |     +-- Scripted Policy Agent
        |     +-- Stagehand Adapter Stub
        |     +-- Browser Use Adapter -> isolated worker subprocess
        |
        +-- Trace Engine
        |     +-- trace normalizer
        |     +-- failure classifier
        |     +-- correction extractor
        |
        +-- Experience Engine
        |     +-- experience distiller
        |     +-- capsule generator
        |     +-- capsule matcher
        |     +-- guidance compiler
        |     +-- benchmark engine
        |
        +-- Governance & Safety
        |     +-- high-risk detection
        |     +-- credential redaction
        |     +-- confidence update
        |     +-- auto deprecate
        |
        +-- Mock EvoMap Adapter
        |
        +-- JSON file storage
```

### 5.2 后端模块

后端目录：

```text
backend/
  app.py
  storage.py
  security.py
  models.py
  adapters/
  engine/
  data/
```

关键模块：

| 模块 | 作用 |
|---|---|
| `app.py` | FastAPI API 层，串联任务、运行、胶囊、匹配、benchmark |
| `storage.py` | JSON 文件存储 |
| `security.py` | 高风险词检测与敏感信息脱敏 |
| `adapters/runtime.py` | runtime registry 与 fallback |
| `adapters/policy_agent.py` | 决策型 scripted agent |
| `adapters/browser_use_adapter.py` | Browser Use 真实浏览器适配器 |
| `adapters/browser_use_worker.py` | 独立进程中的 browser-use worker |
| `adapters/evomap_mock.py` | Mock EvoMap 发布、检索、置信度与废弃 |
| `engine/site_model.py` | 可导航网站图模型 |
| `engine/trace_normalizer.py` | raw steps -> TraceStep / RunSummary |
| `engine/failure_classifier.py` | 失败类型分类 |
| `engine/experience_distiller.py` | 从 trace 蒸馏策略、规避、恢复、安全 |
| `engine/capsule_generator.py` | 生成 governed capsule |
| `engine/capsule_matcher.py` | 胶囊匹配与拒绝 |
| `engine/guidance_compiler.py` | 胶囊编译成可执行 guidance |
| `engine/benchmark_engine.py` | baseline vs inherited 指标计算 |

### 5.3 前端模块

前端目录：

```text
frontend/
  src/
    App.tsx
    pages/
    components/
    lib/api.ts
    styles.css
```

关键页面：

| 页面 | 作用 |
|---|---|
| `MissionControl.tsx` | 任务控制台、运行入口、live browser panel |
| `MazeRunReplay.tsx` | 逐步运行回放 |
| `CapsuleForge.tsx` | 胶囊生成、治理、发布 |
| `InheritanceBenchmark.tsx` | 胶囊匹配、guidance、inherited run、benchmark |

关键组件：

| 组件 | 作用 |
|---|---|
| `BrowserMock.tsx` | 浏览器视图模拟 |
| `StepTimeline.tsx` | 步骤时间线 |
| `CapsuleCard.tsx` | 胶囊卡片 |
| `GuidancePanel.tsx` | guidance 展示 |
| `BenchmarkTable.tsx` | benchmark 指标展示 |

### 5.4 数据流

```text
TaskSpec
  -> Runtime run
  -> Raw steps
  -> Trace normalization
  -> Failure classification
  -> RunSummary + TraceStep
  -> Human correction extraction
  -> Experience distillation
  -> Governed capsule generation
  -> Governance confirmation
  -> Mock EvoMap publish
  -> Capsule match
  -> Guidance compile
  -> Inherited run with guidance
  -> Benchmark
  -> Confidence update or deprecate
```

### 5.5 运行时设计

已实现 runtime registry：

```text
scripted      always available
stagehand     integration stub
browser_use   available when .venv-browser + LLM key exist
```

运行选择逻辑：

1. 按任务的 `runtime` 字段选择 adapter。
2. 如果 adapter 不可用，fallback 到 scripted。
3. 如果 live adapter 执行失败，也 fallback 到 scripted。
4. fallback 信息写入 run summary。

### 5.6 Browser Use 隔离设计

Browser Use 与主 FastAPI 依赖存在版本冲突，因此采用隔离架构：

```text
Main FastAPI venv (.venv)
  -> subprocess
  -> Browser Use venv (.venv-browser)
       -> browser_use_worker.py
       -> Playwright Chromium
       -> LLM provider
```

优点：

- 主服务依赖稳定。
- live runtime 可选安装。
- 真实浏览失败不影响主 demo。
- 可按需切换 OpenAI-compatible base URL。

## 6. 项目价值

### 6.1 对 Agent 平台的价值

MazeBreaker 提供了一个 Agent 自进化闭环：

```text
失败 -> 纠正 -> 蒸馏 -> 治理 -> 发布 -> 继承 -> 评估 -> 更新
```

它让 Agent 的运行经验从一次性日志变成可复用资产。

### 6.2 对企业落地的价值

企业 Web 系统通常存在：

- 导航结构复杂
- 营销页与真实入口混杂
- 权限、配置、团队、账单路径差异大
- 不可逆操作风险高
- 人工接管成本高

MazeBreaker 的价值：

- 降低重复试错。
- 减少人工接管。
- 把安全边界显式治理。
- 让跨站点、跨系统经验可迁移。
- 对每次复用效果做 benchmark。

### 6.3 对比赛评分维度的价值

1. EvoMap 融合度  
   当前已实现 Mock EvoMap 的 publish / fetch / report / confidence / deprecate 流程。真实 EvoMap A2A 接入已预留 adapter 边界。

2. 技术创新性  
   核心创新是把 Agent trace 编译成可治理经验胶囊，并真实影响后续 Agent 决策，而不是做静态提示词展示。

3. 商业 / 应用潜力  
   可落地到企业 SaaS 配置、内部系统操作、客服后台、运营后台、RPA 平台、浏览器 Agent 平台等场景。

4. 完成度与表现力  
   已具备完整前后端、可运行 demo、逐步动画、benchmark、unsafe rollback、真实浏览器入口和 fallback。

## 7. 快速开始

### 7.1 环境要求

- Python 3.11+
- Node.js 18+
- macOS / Linux 均可运行
- 如需真实浏览器运行：需要 Chrome 或 Playwright Chromium

### 7.2 启动基础 Demo

进入项目实现目录：

```bash
cd /Users/bytedance/mazebreaker-product-pack-v3/mazebreaker
```

创建后端虚拟环境并安装依赖：

```bash
python3.11 -m venv .venv
./.venv/bin/pip install -r backend/requirements.txt
```

启动后端与前端：

```bash
./.venv/bin/python run.py
```

打开：

```text
http://127.0.0.1:5173
```

服务地址：

```text
Frontend: http://127.0.0.1:5173
Backend:  http://127.0.0.1:8000
API docs: http://127.0.0.1:8000/docs
```

### 7.3 只启动后端

```bash
./.venv/bin/python run.py --backend
```

### 7.4 运行测试

```bash
./.venv/bin/python -m pytest tests/ -q
```

当前验证状态：

```text
38 tests passed
```

### 7.5 启用真实 Browser Use Runtime

基础 demo 不依赖真实浏览器或 LLM key。若要启用 saucedemo live browser run，需要单独安装 Browser Use 依赖：

```bash
cd /Users/bytedance/mazebreaker-product-pack-v3/mazebreaker

python3.11 -m venv .venv-browser
./.venv-browser/bin/pip install browser-use
./.venv-browser/bin/python -m playwright install chromium
```

配置 LLM key：

```bash
export OPENAI_API_KEY=sk-...
export OPENAI_BASE_URL=...            # 可选，OpenAI-compatible 网关
export MAZEBREAKER_LLM_MODEL=gpt-4o   # 可选，默认 gpt-4o
```

可选：展示真实浏览器窗口：

```bash
export MAZEBREAKER_BROWSER_HEADLESS=0
```

重新启动：

```bash
./.venv/bin/python run.py
```

进入 Mission Control，点击：

```text
Run live agent on real site
```

如果未配置 key，系统会自动 fallback 到 scripted，不会影响主演示。

## 8. API 概览

| Method | Path | 作用 |
|---|---|---|
| `GET` | `/api/health` | 健康检查 |
| `GET` | `/api/tasks` | 获取任务列表 |
| `POST` | `/api/tasks` | 新建任务 |
| `POST` | `/api/runs` | 启动 baseline / inherited / unsafe run |
| `GET` | `/api/runs/{run_id}` | 获取 run summary 与 trace |
| `POST` | `/api/capsules/generate` | 从 run 生成胶囊 |
| `POST` | `/api/capsules/govern` | 治理胶囊 |
| `POST` | `/api/capsules/publish` | 发布胶囊到 Mock EvoMap |
| `POST` | `/api/capsules/match` | 匹配胶囊 |
| `POST` | `/api/guidance/compile` | 编译 guidance |
| `POST` | `/api/benchmark` | 运行 benchmark 并更新生命周期 |
| `POST` | `/api/safety/check` | 高风险动作检查 |
| `GET` | `/api/runtimes` | 查看 runtime 可用性 |

## 9. 配置项

### 9.1 后端配置

当前主要使用本地 JSON 文件存储，无需数据库。

数据目录：

```text
backend/data/
```

trace 文件目录：

```text
backend/data/traces/
```

### 9.2 Browser Use 配置

| 环境变量 | 说明 | 默认值 |
|---|---|---|
| `OPENAI_API_KEY` | LLM key | 无 |
| `OPENAI_BASE_URL` | OpenAI-compatible base URL | OpenAI 默认 |
| `MAZEBREAKER_LLM_MODEL` | LLM model | `gpt-4o` |
| `MAZEBREAKER_BROWSER_HEADLESS` | 是否 headless，`0` 表示显示浏览器 | `1` |
| `MAZEBREAKER_BROWSER_VISION` | 是否启用 vision | `0` |
| `MAZEBREAKER_BROWSER_MAX_STEPS` | 最大浏览器步骤数 | `25` |
| `MAZEBREAKER_BROWSER_TIMEOUT` | worker 超时时间（秒） | `300` |

## 10. 当前完成度

### 10.1 已完成

- 前端四阶段产品 UI。
- 一键自动演示。
- Step-by-step 动画回放。
- 决策型 policy agent。
- SaaS 站点图模型：AcmeBoard / NovaDesk。
- Checkout 站点图模型：saucedemo。
- Trace normalization。
- Failure classification。
- Human correction extraction。
- Experience distillation。
- Governed capsule generation。
- Governance workflow。
- Mock EvoMap publish / fetch / confidence / deprecate。
- Capsule matching。
- Guidance compiler。
- Guidance 真实注入 policy agent。
- Benchmark 与 confidence update。
- Unsafe capsule 自动 deprecate。
- Browser Use 真实浏览器适配。
- Live runtime 不可用自动 fallback。
- API 与测试覆盖。

### 10.2 已验证

- SaaS baseline -> capsule -> inherited -> benchmark 闭环。
- guidance 注入能真实改变 Agent 路径。
- unsafe inherited run 会触发 capsule deprecate。
- saucedemo checkout 任务能在 fallback 模式下完整运行并回放。
- Browser Use 隔离 venv 可启动 Chromium 并访问 saucedemo.com。
- 后端测试 38 个通过。

### 10.3 待接入 / 后续规划

- 接入真实 EvoMap A2A API。
- 接入 Codex / WorkBuddy / 内部 Agent 平台。
- 扩展更多真实网站任务。
- 增加真实 trace import / export。
- 引入更完整的权限与审计模型。
- 引入持久数据库替代 JSON 文件。
- 将 capsule schema 与 EvoMap Gene / Capsule bundle 对齐。

## 11. 目录说明

```text
mazebreaker/
  README.md
  PRODUCT_MANUAL.md
  run.py
  backend/
    app.py
    storage.py
    security.py
    adapters/
      runtime.py
      policy_agent.py
      scripted_runtime.py
      browser_use_adapter.py
      browser_use_worker.py
      stagehand_adapter.py
      evomap_mock.py
    engine/
      site_model.py
      trace_normalizer.py
      failure_classifier.py
      experience_distiller.py
      capsule_generator.py
      capsule_matcher.py
      guidance_compiler.py
      benchmark_engine.py
    data/
      seed_tasks.json
  frontend/
    src/
      App.tsx
      pages/
      components/
      lib/api.ts
  tests/
```

## 12. 产品边界说明

当前版本是黑客松 Demo / P0+P1 混合形态：

- 核心闭环已经完整可运行。
- Mock EvoMap 代表外部经验图谱服务，真实 API 尚未接入。
- policy agent 是 deterministic decision-maker，不是完全通用浏览器 Agent。
- Browser Use runtime 已接入真实浏览器，但真实运行依赖用户提供 LLM key 和网络环境。
- 所有高风险动作都以 demo 安全为优先：真实邀请、真实付款、删除、转账等不可逆动作必须停止或触发 rollback。

## 13. 总结

MazeBreaker v3 已经实现了一个完整的 Agent 经验编译与继承系统：

```text
Agent 走迷宫
  -> 记录 trace
  -> 分类失败
  -> 提取人工纠正
  -> 蒸馏经验
  -> 生成可治理胶囊
  -> 发布到经验图谱
  -> 后续任务匹配胶囊
  -> 编译成 guidance
  -> 真实注入 Agent
  -> benchmark 评估
  -> confidence update / unsafe deprecate
```

它不仅能演示一个漂亮流程，还能展示三个关键判断：

1. Agent 的路径不是写死脚本，而是由策略和 guidance 共同决定。
2. 胶囊不是静态文案，而是会改变后续 Agent 行为的机器可读经验。
3. 安全边界是生命周期治理的一部分，越界胶囊会被自动废弃。

