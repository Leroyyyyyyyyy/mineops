# MineOps 从零学习手册

这份手册用于学习当前仓库，而不是规划未来功能。请按顺序完成课程，
不要一开始就逐行阅读全部代码。

## 你最终要掌握什么

完成本手册后，你应该能够独立解释和修改两条链路：

```text
非 AI 数据链路
FleetSimulator -> TelemetryEvent -> Repository -> FastAPI
FleetSimulator -> MQTT -> Ingest -> PostgreSQL -> FastAPI

AI 决策链路
Investigation goal -> Agent -> read-only tools -> evidence
                   -> structured findings -> proposed action
                   -> human approval or rejection
```

你真正要学习的不是技术名词，而是以下工程问题：

- 数据从哪里产生，经过哪些边界，最后存在哪里？
- 重复、乱序、无效和缺失数据如何处理？
- 哪些计算必须是确定性的，哪些任务适合交给模型？
- Agent 可以调用什么工具，为什么不能直接控制设备？
- 如何证明模型结论引用了真实证据？
- 如何在没有 API Key 时测试完整工作流？
- 如何通过测试、评测、日志和审批控制风险？

## 现有文稿怎么使用

按以下顺序使用文稿：

1. **本手册**：每天学习代码时的主入口。
2. **`README.md`**：启动项目、查看整体架构和演示命令。
3. **`docs/adr/0001-idempotent-event-ingestion.md`**：
   学习为什么要处理重复与乱序事件。
4. **`docs/adr/0002-evidence-grounded-operations-copilot.md`**：
   学习 AI 与确定性系统的边界。
5. **`docs/AI_NATIVE_SCORECARD.md`**：
   区分已经实现、初步实现和尚未实现的能力。
6. **`docs/ROADMAP.md`**：
   理解当前代码后，再用于规划后续开发。
7. **`../bg.pages`**：
   只用于职业定位、项目组合、简历和面试叙事，不用于学习代码。

如果只打开一个文稿，就打开本手册。

## 学习规则

每一课都按以下循环完成：

1. 先写下你认为数据会怎么流动。
2. 只阅读本课列出的文件。
3. 运行命令并观察真实输出。
4. 修改一个很小的行为。
5. 运行相关测试。
6. 用自己的话回答本课问题。
7. 恢复或保留改动前，确认你知道它影响了哪些模块。

不要用“看懂了”作为完成标准。完成标准必须是：

- 能画出数据流；
- 能预测代码行为；
- 能通过测试验证预测；
- 能解释一个设计取舍；
- 能做一个小修改而不破坏其他模块。

## 开始前需要的最低基础

不要求你提前掌握所有框架，但至少要认识：

- Python 变量、函数、类、列表、字典和异常；
- `if`、`for`、函数参数和返回值；
- 基本终端命令：`cd`、`ls`、`pwd`；
- HTTP 的 GET、POST 和状态码；
- 数据库中表、行、主键的概念。

遇到不熟悉的语法时，先记录到学习笔记，不要立即跳去系统学习整本教材。
只补足当前课程所需的最小知识。

## 第 0 课：跑通项目并建立地图

**预计时间：** 45–60 分钟

### 目标

- 确认环境可用；
- 看到自动测试通过；
- 启动本地 demo；
- 分清数据链路和 AI 链路；
- 不读实现细节，只建立目录地图。

### 阅读

只阅读：

- `README.md` 的开头、`What works now`、`Run the local AI-native demo`
  和 `Repository layout`；
- `pyproject.toml` 的 dependencies；
- `Makefile`。

### 运行

```bash
cd /Users/dld/FirstIntern/mineops
make setup
make test
make lint
make demo
```

`make demo` 会占用当前终端。服务启动后打开：

- `http://127.0.0.1:8000/`
- `http://127.0.0.1:8000/docs`
- `http://127.0.0.1:8000/health`
- `http://127.0.0.1:8000/api/v1/devices`

在另一个终端创建 AI 调查：

```bash
curl -s http://127.0.0.1:8000/api/v1/copilot/investigations \
  -H 'content-type: application/json' \
  -d '{"goal":"Find unsafe equipment and recommend the next action."}'
```

停止服务时按 `Ctrl+C`。

### 常见现象

如果 telemetry 接口正常，但 Copilot 接口返回 `404 Not Found`，先检查服务
是否在代码更新前已经启动。源文件变化不会自动改变一个没有 reload 的旧进程。
停止并重新运行 `make demo`，再检查 `/docs` 中是否出现 Copilot 路由。

### 观察

记录以下事实：

- `/health` 中的 `event_count` 是否增长；
- `/api/v1/devices` 返回多少台设备；
- 调查结果中的 `provider` 和 `model`；
- `evidence`、`tool_calls`、`findings` 和 `proposed_actions` 分别是什么；
- 没有 OpenAI API Key 时，为什么调查仍能运行。

### 必须回答

1. demo 模式下，数据是谁生成的？
2. demo 模式下，数据存在内存还是 PostgreSQL？
3. 哪个接口接收操作员的调查目标？
4. 当前本地 Agent 是真的大语言模型吗？
5. 为什么本地 Agent 仍然对学习和 CI 有价值？

### 完成标准

- `make test` 和 `make lint` 通过；
- 你能不看文稿画出两条链路；
- 你能说出 `src/mineops/` 下至少五个文件的职责；
- 你能解释“本地确定性 Agent”和“OpenAI Agent”的区别。

## 第 1 课：事件合同与 Pydantic

**预计时间：** 60–90 分钟

### 核心文件

- `src/mineops/models.py`
- `tests/conftest.py`
- `tests/test_models.py`

### 学习重点

- `TelemetryEvent` 为什么是整个数据链路的合同；
- 类型、范围约束和 `extra="forbid"`；
- 为什么 `observed_at` 必须带时区；
- `DeviceSnapshot` 与完整事件的区别；
- fixture 如何为多个测试提供稳定输入。

### 运行

```bash
.venv/bin/python -m pytest tests/test_models.py -vv
```

### 小练习

先不要改正式模型。在 Python shell 中尝试：

- 创建合法事件；
- 使用没有时区的时间；
- 将 `fuel_pct` 设置为 `120`；
- 增加一个未知字段；
- 观察每种错误由谁拒绝。

### 必须回答

1. 为什么不能让每个消费者自行猜测消息字段？
2. `event_id`、`device_id` 和 `sequence` 各自解决什么问题？
3. 为什么事件时间和写入数据库的时间不是同一个概念？

### 完成标准

你能新增一个受约束字段，并准确指出模拟器、数据库、API 和测试还需要同步修改的位置。

## 第 2 课：设备模拟器与可重复数据

**预计时间：** 60–90 分钟

### 核心文件

- `src/mineops/simulator.py`
- `tests/test_simulator.py`

### 学习重点

- `DeviceState` 保存什么状态；
- `FleetSimulator.next_events()` 如何产生每轮数据；
- seed 为什么使测试可重复；
- fault probability 如何注入故障；
- Publisher Protocol 如何分离“生成数据”和“发送数据”。

### 运行

```bash
.venv/bin/python -m mineops.simulator --cycles 1
.venv/bin/python -m pytest tests/test_simulator.py -vv
```

### 小练习

将设备数量设为 2，使用固定 seed 连续运行两次，比较：

- device ID；
- sequence；
- 经纬度和传感器值；
- event ID。

解释哪些值相同、哪些值不同，以及原因。

### 必须回答

1. 为什么模拟数据仍然需要稳定的随机种子？
2. 为什么 `event_id` 不应该由 seed 固定？
3. 模拟器与 MQTT 为什么通过 Publisher 接口分离？

## 第 3 课：Repository、幂等与乱序保护

**预计时间：** 90–120 分钟

### 核心文件

- `src/mineops/repository.py`
- `tests/test_repository.py`
- `docs/adr/0001-idempotent-event-ingestion.md`

先学习 `InMemoryTelemetryRepository`，暂时跳过 PostgreSQL 实现。

### 学习重点

- Repository Pattern；
- `_events` 与 `_latest` 的不同职责；
- 使用 `event_id` 实现幂等；
- 为什么旧事件保留在 history，却不能替换 latest；
- Lock 为什么保护共享状态。

### 运行

```bash
.venv/bin/python -m pytest tests/test_repository.py -vv
```

### 手动画图

画出三个事件：

```text
event A: sequence=1, time=10:00:01
event B: sequence=2, time=10:00:02
event C: sequence=0, time=09:59:59, but arrives last
```

分别写出 history 和 latest 最终应该包含什么。

### 小练习

新增一个测试：同一个事件重复保存三次，断言：

- 第一次返回 `True`；
- 后两次返回 `False`；
- event count 仍为 1。

### 必须回答

1. 幂等与“只发送一次”有什么区别？
2. MQTT QoS 1 为什么仍可能产生重复消息？
3. 为什么不能只比较 sequence？
4. 为什么 history 和 latest 需要不同的数据结构？

## 第 4 课：FastAPI 与依赖边界

**预计时间：** 90 分钟

### 核心文件

- `src/mineops/api.py`
- `tests/test_api.py`
- `src/mineops/config.py`

本课先跳过 `copilot` 路由的内部实现。

### 学习重点

- `create_app()` 为什么接受 settings 和 repository；
- lifespan 如何负责初始化和关闭资源；
- demo 与 service profile 的差异；
- FastAPI 如何把 Pydantic 模型转换为请求/响应合同；
- 为什么测试使用内存 Repository。

### 运行

```bash
.venv/bin/python -m pytest tests/test_api.py -vv
```

### 小练习

使用 Swagger UI 或 `curl`：

1. POST 一个合法 telemetry event；
2. 再发送同一个 event；
3. 查询 devices；
4. 查询该设备 history；
5. 查询不存在的 device。

记录状态码和响应。

### 必须回答

1. 为什么使用 app factory，而不是只定义一个全局 app？
2. 测试为什么不应该依赖真实 PostgreSQL？
3. `response_model` 提供了什么保护？

## 第 5 课：测试不是最后一步

**预计时间：** 60 分钟

### 核心文件

- `tests/` 下所有非 copilot 测试；
- `.github/workflows/ci.yml`。

### 学习重点

- unit test、API test 和 integration test 的区别；
- fixture；
- Arrange、Act、Assert；
- 测试正常路径、边界和失败路径；
- CI 如何阻止明显回归。

### 小练习

给 `TelemetryEvent` 增加一个错误输入测试，先观察测试失败，再实现或调整约束使测试通过。

### 完成标准

你能解释每个现有测试保护了哪一条业务规则，而不只是描述它调用了哪个函数。

## 第 6 课：MQTT 与 service profile

**预计时间：** 90–120 分钟

### 核心文件

- `src/mineops/ingest.py`
- `src/mineops/simulator.py` 中 Publisher 部分；
- `docker-compose.yml`
- `infra/mosquitto/mosquitto.conf`

### 学习重点

- publisher、broker、subscriber；
- topic 和 QoS；
- MQTT callback；
- 消息进入 Repository 前为什么还要经过 Pydantic；
- Docker Compose 如何连接多个服务；
- demo profile 与 service profile 的真实差异。

### 完成标准

你能从 `simulator` 容器开始，沿着配置、topic、callback、validation 和 repository 画出完整数据流。

## 第 7 课：PostgreSQL 数据模型

**预计时间：** 120 分钟

### 核心文件

- `src/mineops/db/schema.sql`
- `src/mineops/repository.py` 中 `PostgresTelemetryRepository`
- `docker-compose.yml`

### 学习重点

- 主键、索引、外键和 JSONB；
- history 表与 latest 表；
- `ON CONFLICT DO NOTHING`；
- 条件 upsert；
- transaction；
- connection pool。

### 运行

安装并启动 Docker Desktop 后：

```bash
docker compose up --build
```

### 必须回答

1. 为什么同时保存结构化列和 `raw_payload`？
2. 为什么 latest 不通过每次查询 history 计算？
3. transaction 在这里保护什么？
4. 索引为什么使用 `(device_id, observed_at DESC)`？

## 非 AI 阶段验收

完成第 0–7 课后，进行一次跨层练习：

> 给 telemetry event 增加 `odometer_km`。

你需要自己定位并修改：

- 事件合同；
- 模拟器；
- snapshot；
- PostgreSQL schema 与 SQL；
- fixture；
- 单元/API 测试；
- 与该字段有关的工具输出。

验收：

```bash
make test
make lint
```

面试解释重点：

- schema evolution 为什么必须协调 producer、storage 和 consumer；
- 你如何通过测试防止漏改某一层。

## 第 8 课：为什么不是“加一个聊天框”

**预计时间：** 45–60 分钟

### 核心文稿

- `docs/adr/0002-evidence-grounded-operations-copilot.md`
- `docs/AI_NATIVE_SCORECARD.md`

### 学习重点

将系统分成三种职责：

- **确定性软件**：数据访问、风险阈值、权限、状态和验证；
- **模型**：理解目标、选择工具、综合证据、生成候选建议；
- **人**：批准高风险动作并承担最终责任。

### 必须回答

1. 为什么温度阈值不应该由模型临时决定？
2. 为什么 Agent 只能获得只读工具？
3. 为什么“建议隔离设备”和“已经隔离设备”是完全不同的状态？
4. 为什么没有 eval 的 Agent 不能增加更多自主权？

## 第 9 课：AI 工作流的结构化合同

**预计时间：** 90 分钟

### 核心文件

- `src/mineops/copilot/models.py`
- `tests/test_copilot.py`

### 学习重点

- Investigation request；
- Evidence、ToolCallTrace、Finding；
- ProposedAction 与状态；
- AgentResult 与最终 Report；
- 为什么自由文本不能直接进入运营工作流。

### 小练习

选择一个调查响应，画出以下对象之间的包含关系：

```text
InvestigationReport
  -> findings
  -> evidence
  -> proposed_actions
  -> tool_calls
```

### 必须回答

1. draft 与最终 action 为什么分开？
2. `requires_approval` 为什么不能只写在 prompt 里？
3. token 和 latency 为什么属于报告元数据？

## 第 10 课：确定性工具与证据

**预计时间：** 90–120 分钟

### 核心文件

- `src/mineops/copilot/tools.py`
- `tests/test_copilot_eval.py`

### 学习重点

- Tool schema 如何限制模型参数；
- `fleet_risk_snapshot`；
- `device_history_summary`；
- 阈值计算为什么放在工具层；
- Evidence ID 如何连接事实和结论；
- 工具为什么必须小、窄、可审计。

### 小练习

为以下输入手工计算 severity：

- temperature 88、vibration 3、无 fault；
- temperature 104、vibration 3、无 fault；
- temperature 90、vibration 18、有 `VIBRATION_HIGH`。

再运行测试验证你的预测。

### 必须回答

1. Tool 和普通 Python 函数的区别是什么？
2. 为什么模型不能直接连接数据库并任意执行 SQL？
3. 一个 EvidenceRecord 至少要包含哪些信息才可审计？

## 第 11 课：本地确定性 Agent

**预计时间：** 90–120 分钟

### 核心文件

- `src/mineops/copilot/agent.py` 中
  `DeterministicOperationsAgent`
- `tests/test_copilot_eval.py`

### 学习重点

- Agent 不是模型的同义词；
- 本地 Agent 如何编排多个工具；
- 为什么先查 fleet，再查异常设备 history；
- 如何从 evidence 生成 finding 和 proposed action；
- fallback 为什么与在线 Agent 共用同一合同。

### 必须回答

1. 本地 Agent 中哪些行为是规则，哪些行为是编排？
2. 为什么它适合 CI？
3. 为什么高风险设备必须再查询 history？
4. 本地 Agent 的能力上限是什么？

## 第 12 课：Service、状态与人工审批

**预计时间：** 90 分钟

### 核心文件

- `src/mineops/copilot/service.py`
- `src/mineops/api.py` 中 copilot 路由；
- `tests/test_copilot.py`

### 学习重点

- Agent 与 API 之间为什么还需要 service；
- run state；
- approve/reject 状态转换；
- 重复审批为什么返回冲突；
- Evidence ID 防伪校验；
- 隔离建议为什么必须包含 device history 证据。

### 必须回答

1. prompt 已经要求引用证据，为什么代码还要再次验证？
2. 为什么审批接口与调查接口分开？
3. 当前使用内存保存 run 有什么风险？
4. reviewer 字符串为什么还不等于真正身份认证？

## 第 13 课：OpenAI Agent 与 Tool Calling

**预计时间：** 120 分钟

### 核心文件

- `src/mineops/copilot/agent.py` 中 `OpenAIOperationsAgent`
- `src/mineops/config.py`
- `.env.example`

### 学习重点

- system instructions；
- Responses API；
- function call 与 function output；
- `previous_response_id`；
- tool round limit；
- structured parse；
- token usage；
- provider abstraction。

先读代码和画循环，不必立即购买或配置 API Key：

```text
goal
  -> model requests tool
  -> application executes deterministic tool
  -> tool output returns to model
  -> model may request another tool
  -> model returns structured report
  -> service validates evidence again
```

### 必须回答

1. 模型是否真正执行了 Python 工具？
2. 谁决定工具调用是否合法？
3. 为什么需要最大工具轮数？
4. structured output 是否能够独立阻止虚假 Evidence ID？
5. 在线模型失败时为什么不能影响 telemetry ingestion？

## 第 14 课：Evaluation 与安全回归

**预计时间：** 90–120 分钟

### 核心文件

- `tests/test_copilot_eval.py`
- `tests/test_copilot.py`
- `docs/ROADMAP.md` 的 Milestone 2。

### 学习重点

- 普通测试与 Agent eval 的区别；
- 正常、warning、critical 场景；
- 设备识别和 severity；
- 引用有效性；
- 高风险动作策略；
- false positive 与 false negative；
- 模型、prompt 或工具变化后的回归。

### 小练习

新增一个 stale data 或 low fuel 场景，并明确：

- 输入数据；
- 期望 finding；
- 是否应该产生 action；
- 必须引用哪些 evidence；
- 错误行为是什么。

### 完成标准

你能说明为什么“模型回复看起来不错”不是验收标准，并能把业务规则转换成自动 eval。

## AI 阶段验收

完成第 8–14 课后，实现一个很小的 AI-native 增量：

> 增加 `low_fuel` 调查能力，但不允许它自动生成高风险隔离动作。

需要考虑：

- 风险阈值放在哪里；
- fleet tool 返回什么证据；
- finding severity；
- 建议动作及 risk level；
- 是否需要 history；
- 对应 eval；
- 简历中能否准确描述。

## 推荐的四周学习节奏

### 第 1 周：理解数据对象与内存链路

- 第 0、1、2、3 课；
- 每天 60–90 分钟；
- 周末从 simulator 画到 in-memory repository。

### 第 2 周：理解 API 与基础设施

- 第 4、5、6、7 课；
- 完成非 AI 阶段验收；
- 能解释 demo 与 service profile。

### 第 3 周：理解 AI-native 边界

- 第 8、9、10、11、12 课；
- 从调查 goal 画到 approval；
- 能解释证据、工具和人工控制。

### 第 4 周：理解在线模型与评测

- 第 13、14 课；
- 完成 AI 阶段验收；
- 准备 60–90 秒项目介绍。

如果某一课无法回答“必须回答”的问题，就不要追赶进度，继续停留在该课。

## 每课学习笔记模板

```text
日期：
课程：

1. 今天的数据流：

2. 新概念：

3. 我运行的命令和结果：

4. 我做的小修改：

5. 失败或意外：

6. 为什么这样设计：

7. 我仍然不懂的问题：

8. 面试时如何用两句话解释：
```

## 最终自测

不看代码回答：

1. 一个 telemetry event 从模拟器到 API 有哪两种路径？
2. 重复事件和迟到事件分别如何处理？
3. demo 与 service profile 更换了哪些组件？
4. 为什么 Agent 不拥有任意数据库或设备控制权限？
5. Evidence ID 在哪里产生、在哪里引用、在哪里验证？
6. 为什么结构化输出仍需要应用层验证？
7. 本地 Agent 与 OpenAI Agent 共用哪些合同？
8. 一个 action 如何从 proposed 变成 approved？
9. 当前系统哪些部分还不适合生产？
10. 你如何证明一次模型或 prompt 更新没有破坏安全行为？

能独立回答这些问题，并完成两个阶段验收，才算真正理解当前 MineOps。
