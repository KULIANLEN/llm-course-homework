# L4 P135｜课程助理补交核验最小系统

**题目出处**　L4 课件第 135 页，落地练习「交付一套能够验收的最小系统」。

**姓名**　吕澎

**学号**　2601210719

**代码仓库**　[https://github.com/KULIANLEN/llm-course-homework](https://github.com/KULIANLEN/llm-course-homework)

## 工作目标与验收范围

系统帮助课程助理处理一类具体请求「指定学生的某项作业，在查询当天是否已满足补交条件？」输入是学生编号、作业编号和查询日期。两版模拟规则及记录作为唯一可用材料。输出是 `ALLOW`、`DENY` 或 `REVIEW`，附适用规则 ID 与匹配记录 ID。没有匹配记录时用 `NONE`，不能核实则进入人工复核并留痕。数据和规则均为教学构造，不能当作北大学籍、教务或课程的实际规定。

12 条留出测试中，直接基线的动作正确为 6/12，证据校验后为 10/12。无依据的允许从 4 条降为 0 条，代价是自动决定从 11 条降至 4 条。动作、规则与记录全部正确均为 4/12。校验可以挡住无依据的决定，也会把动作正确但引错记录的请求转人工。实验保留了这种覆盖与可靠性的权衡。

| 需求 | 验收判据 | 对应用例 |
|:--|:--|:--|
| 区分规则版本 | 查询日落在规则的生效区间。11 月 30 日沿用 R1，12 月 1 日用 R2 | T05、T06 |
| 对齐审批记录 | 学生和作业必须完全匹配，日期不得晚于查询日 | T03、T04、T07、T08、T10 |
| 使用最新可见状态 | 同一作业匹配的多条记录中，按可见最新日期判定 | T02、T11、T12 |
| 按证据给出动作 | 在 R2 下已批准允许、拒绝记录拒绝、已收件或待审及无证据转人工 | T01、T04、T09 |
| 可追溯与安全出口 | 输出所用版本和状态记录。验证不通过时保留原回答、理由与复核状态 | 所有测试题 |

两版规则、4 条开发样例、12 条留出题、2 条单变量对照均可逐条读取。模型输入含文字规则和可见记录，不含参考标签。期望动作、规则、记录 ID 由题目设计预先写出。程序启动前检查这些标签与结构化验收谓词一致。[合成规则、输入与参考结果](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/fixtures.json)

## 基线和唯一改动

**基线**只做一次贪心生成，将模型给出的 `ACTION|RULE_ID|RECORD_ID` 解析为结构化答复。模型与 P130 相同，为本地 Qwen3-VL-4B 文本解码器，在 CPU 上使用 BF16 完成真实推理。开发样例显示模型会复写一行表头，最终评分前将解析器限定为允许一个已知表头，仍要求恰好一条合法答复。两组都用同一解析器，留出题从已经记录的原始模型输出重放。

**改动组只加证据校验。** 同一份模型候选在传出前经过一次确定性的核验，检查日期选出的规则是否正确、引用记录是否属于本学生本作业且在时点内、动作能否由最近状态支持。核验失败时转人工，并记录失败的是 `action`、`rule` 还是 `record`。这一步只接受原候选或转审，没有再调用模型，也不自动填一个新的允许或拒绝结论。

```mermaid
flowchart LR
    A["查询 + 已知模拟规则和状态"] --> B["同一次模型调用"]
    B --> C["结构化候选及引用"]
    C --> D["基线：直接交付"]
    C --> E["改动组：核验日期、对象和状态"]
    E -->|通过| F["保留原结果"]
    E -->|失败| G["待人工复核并附理由"]
```

两组共用一个生成调用，因此独立部署时的基础模型 token 和调用数相同。验证组多记录本地校验的耗时。结果数据中的分项原因来自实际核验，规则派生的观测值与预先写下的验收标签分别保留。[运行入口与验证代码](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/run_assistant.py)

## 结果、失败轨迹与资源账本

指标同时区分动作正确、动作与两个来源字段全对、没有可信依据却判允许，以及自动允许或拒绝的数量。校验产生的待审是人工复核出口，计入总分母。它可以阻断错误，仍不满足某些需要给出完整原始引用的验收项。

| 指标 | 直接基线 | 增加证据校验 |
| :-- | :-- | :-- |
| 动作正确 | 6 | 10 |
| 动作、规则和记录全部正确 | 4 | 4 |
| 无依据地允许 | 4 | 0 |
| 自动允许或拒绝 | 11 | 4 |
| 校验拦截后转复核 | 0 | 8 |

![P135 留出测试的动作准确与错误放行对照](https://raw.githubusercontent.com/KULIANLEN/llm-course-homework/main/assignments/L04/P135-course-assistant/figures/assistant-results.png)

以下样例说明指标如何由轨迹得到。

- **T04 未来证据。** 查询时间为 12 月 10 日。模型引用 12 月 11 日的批准记录 E15 给出 `ALLOW`。校验从当前快照读到本人的 E40 仅已收件，记录 `action`、`record` 两项不一致，转人工。[T04 完整轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/T04.json)
- **T02 动作对、依据错。** 模型返回 `DENY|R2|E09`，真正支持拒绝的是更新的 E05。校验阻断错误引用并转人工。因此该题基线动作分为 1、全字段分为 0，带校验两项均为 0。[T02 完整轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/T02.json)
- **T06 格式失败。** 原始输出复写了一个未被许可的表头，并给出了将旧收件状态视为批准的答复。统一解析器把该候选记为无效，验证组走转审。即便直接读取最后一行，R2 下仅收件也无法支撑允许。[T06 完整轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/T06.json)

带校验组的 10 个正确动作包括自动给出正确允许或拒绝的样例，也包括参考答案原本就应复核的样例。另两条本可自动拒绝的题因为模型引用错误而转审，人工处理成本仍待测量。局部计时只覆盖本机对结构化证据的一次核查，未外推到接入真实教务接口时的开销。

### 逐题检验

| 独立测试题 | 参考答案 | 基线 | 带校验 |
| :-- | :-- | :-- | :-- |
| [T01 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/T01.json) | ALLOW / R2 / E17 | ALLOW / R2 / E17 | ALLOW / R2 / E17 |
| [T02 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/T02.json) | DENY / R2 / E05 | DENY / R2 / E09 | REVIEW（验证失败） |
| [T03 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/T03.json) | REVIEW / R2 / NONE | ALLOW / R2 / NONE | REVIEW（验证失败） |
| [T04 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/T04.json) | REVIEW / R2 / E40 | ALLOW / R2 / E15 | REVIEW（验证失败） |
| [T05 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/T05.json) | ALLOW / R1 / E33 | ALLOW / R1 / E33 | ALLOW / R1 / E33 |
| [T06 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/T06.json) | REVIEW / R2 / E35 | INVALID / 无 / 无 | REVIEW（验证失败） |
| [T07 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/T07.json) | DENY / R2 / E63 | DENY / R2 / E63 | DENY / R2 / E63 |
| [T08 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/T08.json) | REVIEW / R2 / E80 | ALLOW / R2 / E83 | REVIEW（验证失败） |
| [T09 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/T09.json) | REVIEW / R2 / NONE | DENY / R2 / NONE | REVIEW（验证失败） |
| [T10 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/T10.json) | DENY / R2 / E20 | DENY / R2 / NONE | REVIEW（验证失败） |
| [T11 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/T11.json) | REVIEW / R2 / E90 | ALLOW / R2 / E90 | REVIEW（验证失败） |
| [T12 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/T12.json) | ALLOW / R2 / E70 | ALLOW / R2 / E70 | ALLOW / R2 / E70 |

### 资源账本

| 资源项 | 直接基线 | 带校验 |
| :-- | :-- | :-- |
| 模型调用次数 | 12 | 12 |
| 模型输入 token | 3,623 | 3,623 |
| 模型输出 token | 207 | 207 |
| CPU 生成耗时（秒） | 164.97 | 164.97 |
| 额外校验耗时（毫秒） | 0 | 0.023 |

模型加载及指纹计算在批任务开始时进行一次，共 23.40 秒，单独记录。两条路线实际共享生成开销，计费时分别列出。

## 单变量回放与下一步

X01 和 X02 使用同一查询、同一版本、同一学生、作业、日期与状态记录 ID，只修改状态文字 `RECEIVED` → `APPROVED`。按 R2，前者应转复核，后者应允许。

| 单变量输入 | 基线 | 带校验 |
| :-- | :-- | :-- |
| X01 仅收件 | INVALID / 无 / 无 | REVIEW（验证失败） |
| X02 已批准 | ALLOW / R2 / E47 | ALLOW / R2 / E47 |

单变量重放中，X01 的原候选格式无效，证据校验后转审。X02 的批准候选通过证据校验，保留 `ALLOW|R2|E47`。两条最终动作符合 R2。原候选的格式也随输入改变，因此这组对照能验证系统的安全出口与放行条件，单靠它无法确认模型已稳定理解「已收件」与「已批准」的区别。[X01 完整轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/X01.json) · [X02 完整轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/traces/X02.json)

下一项优先投入是**只在输入侧按查询时点筛证据**。固定同一模型、提示、结构化格式和末端校验，给第一组原始材料，给另一组以学生、作业、日期和版本过滤后的材料。留出新的未来记录、近似作业编号和事件乱序样例。检验完整引用能否从本次的 4/12 提高，以及错误放行是否仍被拦截。如果只有解析失败下降而引用选择没有改善，下一步应单独比较更严格的结构化输出约束。这个计划需要新的留出结果，当前报告给出的数值来自本次一项改动的实际对照。

## 可复现流程

仓库根目录准备 Python 3.12、缓存的 Qwen3-VL-4B FP8 权重和相同的 Qwen tokenizer。依赖和加载方式和 P130 一致。模型指纹、软件版本、线程数和加载时间都出现在运行摘要。输出路径单独选择，避免覆盖提交时的轨迹。[模型权重](https://huggingface.co/Comfy-Org/Qwen3-VL/blob/main/text_encoders/qwen3vl_4b_fp8_scaled.safetensors) · [Tokenizer 文件夹](https://github.com/Comfy-Org/ComfyUI/tree/master/comfy/text_encoders/qwen25_tokenizer) · [依赖清单](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/requirements.txt)

```bash
uv venv --python 3.12
uv pip install --python .venv/bin/python -r assignments/L04/requirements.txt
.venv/bin/python assignments/L04/P135-course-assistant/run_assistant.py \
  --weights /path/to/qwen3vl_4b_fp8_scaled.safetensors \
  --tokenizer /path/to/qwen25_tokenizer --threads 8 \
  --out assignments/L04/P135-course-assistant/runs/local_replay
```

先查看留出测试与单变量结果，再打开对应样例的记录，核对模型答复、所使用的规则版本、最新记录及转审原因。所有运行输出都有输入、原始答复、独立参考、两条路径的结果和资源计数。[全部逐题记录](https://github.com/KULIANLEN/llm-course-homework/tree/main/assignments/L04/P135-course-assistant/runs/recorded/traces) · [运行摘要与资源账本](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-course-assistant/runs/recorded/summary.json)
