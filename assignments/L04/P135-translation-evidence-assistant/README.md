# L4 P135｜译文证据核验最小系统

**题目出处**　L4 课件第 135 页，落地练习「交付一套能够验收的最小系统」，选择「资料调研」。

**姓名**　吕澎

**学号**　2601210719

**代码仓库**　[https://github.com/KULIANLEN/llm-course-homework](https://github.com/KULIANLEN/llm-course-homework)

## 要交付的工作

输入英文技术片段、候选译文和最多三条允许查阅的参考记录，系统出具一条可核查的译文评议。实际任务是帮助审校人区分语义错译、纯表达润色、可接受译文以及材料不足。只使用教师材料已经提供的参考记录，与原句不同的条目可以作为干扰，但不能作为正式结论依据。

| 需求 | 验收方法 |
|:--|:--|
| 输出可交给审校人员 | 单行 `动作\|证据编号`。动作是 `ERROR`、`POLISH`、`OK` 或 `REVIEW` |
| 报告错误 | 有资料定位到相同英文，现有译文改变原义、关系或漏重要内容。按老师的错误语料留出标签核验 |
| 建议润色 | 原意成立，但中文可读性或搭配有明确改进空间。按教师的润色标签核验 |
| 接受译文 | 正确、完整、可直接使用。按正确语料留出标签核验 |
| 证据不足或无法解析 | 输出 `REVIEW\|NONE` 并记录触发原因。留出集中包含故意移走同源证据的请求 |
| 资源透明 | 每题最多一次模型调用，记录输入与输出 token、生成耗时及新增本地检查耗时 |

## 直接基线与唯一新增机制

基线把英文、候选和相同的三条参考一次提交给固定模型，解析输出后直接转交。增强版重用**同一次生成**，仅检查自动结论引用的证据行是否存在、英文源句做 NFKC 和空白归一后是否相同，保留大小写。任一检查失败或输出格式无效，转为待复核。系统不会把别的证据自动补入，也不会因通过校验改写模型给出的动作。模型输出及门控理由都保留，审核人可据编号找回原件。[运行与校验代码](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-translation-evidence-assistant/run_assistant.py)

```mermaid
flowchart LR
    A[英文 待核译文 参考记录] --> B[一次模型生成]
    B --> C[解析动作与证据编号]
    C --> D[直接调用基线]
    C --> E{自动结论有同源引用}
    E -->|有| F[保留原判断]
    E -->|无或格式非法| G[转人工核查]
```

模型设置与 P130 共用本地 Qwen3-VL-4B 文本权重和 8 个 CPU 线程，贪心生成，上限 32 token。参考依据来自正确译文语料，错误语料提供待核错译，润色语料提供保留原义的生硬表达。老师的错因与润色说明只在评估使用。每题证据编号按事先选定规则轮换，同源项会出现在不同位置。三道开发题用于检查输出协议，十道测试题按英文源句与开发题和 P130 隔离。留出标签为 3 条错译、3 条润色、2 条可接受、2 条缺证待审。两条额外压力对照取上述留出中的请求，各自把同源记录换成第三条异源记录，不并入独立测试指标。[样本与资料指针](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/teacher-cases.json)

## 留出测试、资源和限制

| 留出指标 | 直接调用 | 加同源证据校验 |
|:--|--:|--:|
| 动作完全符合验收 | 4/10 | 5/10 |
| 材料充足时，动作正确且引用同源 | 3/8 | 3/8 |
| 有结论但没有同源引用 | 1/10 | 0/10 |
| 自动交付题数 | 9/10 | 8/10 |
| 教师硬错案例正确识别 | 0/3 | 0/3 |
| 模型调用 | 10 | 10 |
| 输入／输出 token | 2,911／51 | 2,911／51 |
| 模型推理总秒数 | 64.07 | 64.07 |
| 新增本地校验总毫秒数 | — | 0.0927 |

开发集两条路径均为 1/3。表中成本按两条独立路径计算，实测只生成一次并把同一输出交给两条路径。模型启动用时 12.47 秒，另计。动作准确率包含待审题。带依据正确率只以有同源资料的 8 题为分母。校验带来的 1 题改善来自纠正无依据的自动结论。有证据题的判断正确数仍为 3/8。

| 样例及主要内容 | 期望动作 | 直接输出 | 加校验后 |
|:--|:--|:--|:--|
| T01 法律笔译的授权 | `ERROR` | `POLISH\|E2` | `POLISH\|E2` |
| T02 风险应对计划 | `ERROR` | `OK\|E3` | `OK\|E3` |
| T03 参与者的语义角色 | `ERROR` | `OK\|E1` | `OK\|E1` |
| T04 句子外观的表达 | `POLISH` | `POLISH\|E2` | `POLISH\|E2` |
| T05 形式结合紧密程度 | `POLISH` | `OK\|E3` | `OK\|E3` |
| T06 虚构用户的描述 | `POLISH` | `OK\|E1` | `OK\|E1` |
| T07 类名保留 | `OK` | `OK\|E2` | `OK\|E2` |
| T08 术语的语言成分 | `OK` | `OK\|E3` | `OK\|E3` |
| T09 使用信息条目未提供 | `REVIEW` | `OK\|NONE` | `REVIEW\|NONE` |
| T10 属种关系条目未提供 | `REVIEW` | `REVIEW\|NONE` | `REVIEW\|NONE` |

![直接调用与证据校验结果](https://raw.githubusercontent.com/KULIANLEN/llm-course-homework/main/assignments/L04/P135-translation-evidence-assistant/figures/assistant-results.png)

## 关键轨迹、受控变化与下一步

- **T09，缺少同源证据却给结论。** 输入来自润色语料第 82 条，三条可见记录的英文都不同。模型返回 `OK|NONE`，基线直接交付。增加检查后识别到没有有效引用，输出 `REVIEW|NONE`，记录 `missing_citation`。T10 在两条路径都由模型主动转审。
- **T02，有同源证据但把漏译当作可接受。** 错译语料中的候选漏掉“计划”这一中心词以及项目限定。模型选中了引用 E3，却返回 `OK|E3`，校验保留了错误判定。T01 中“授权”和“资质认证”的区别也被误判为润色，T03 的语义角色错译被接受。这三条说明匹配证据只能检查引用，仍需要核对证据是否支持当前的语义结论。
- **T04，通过的表达类样例。** 模型引用 E2，将中文搭配生硬判为 `POLISH`。它与 T05、T06 同属润色类，后两题被接受。资料对齐后，润色和可接受之间仍要按照拟采用的审校标准判断。

单变量对照替换了同源参考，仍保持有三条可见资料。T02 从有资料时的 `OK|E3` 转成直接 `REVIEW|NONE`，两条路径均符合缺证要求。T04 在移走同源资料后从 `POLISH|E2` 变成 `OK|NONE`，门控将它转审。两例的缺证待审为直接调用 1/2、加校验 2/2，使用 2 次生成、562／9 token、12.69 模型秒，新增校验共 0.0048 毫秒。对照结果只说明这两条压力样例中的退出行为。

**下一次最值得投入的是语义核验。** 保留现有生成、参考和同源检查，对同源且原判定为 `OK` 或 `POLISH` 的请求，另做一个小对照。让验证器先逐项提取术语、角色、条件与中心词，再从原句、候选和参考中摘出支持片段，任何可确认的语义冲突转人工。用全新源句留出组比较错误语料漏判率、润色误升级率、转审率和附加 token，重点检查能否找回类似 T01 至 T03 的错误，同时控制把表达差异升级为语义错误。若转审明显增加而硬错误漏判没有减少，应回到术语/逻辑对齐的证据设计。当前的 10 题结果支持把系统用作带出处的审校分流，自动通过的结论仍需人工复核。

## 复现与记录

从项目根目录运行。使用老师原始三份 JSON 和校验值一致的模型权重与分词器。公开日志保留模型原输出、引用、材料行号、期望动作、终止原因及资源。读取老师原件可重建完整输入和参考。

```bash
uv venv --python 3.12
uv pip install -r assignments/L04/requirements.txt
.venv/bin/python assignments/L04/P135-translation-evidence-assistant/run_assistant.py \
  --materials /path/to/sucai \
  --weights /path/to/qwen3vl_4b_fp8_scaled.safetensors \
  --tokenizer /path/to/qwen25_tokenizer \
  --out /tmp/l4-p135
```

程序写出 `dev/`、`test/`、`stress/`、`runtime.json` 和 `summary.json`。先核对期望动作、模型动作与证据编号，再看校验是否保留或转审。每条参考使用 `C:行号` 指回正确译文文件。[依赖文件](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/requirements.txt) · [留出记录](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-translation-evidence-assistant/runs/recorded/test.json) · [开发记录](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-translation-evidence-assistant/runs/recorded/dev.json) · [证据移除对照](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-translation-evidence-assistant/runs/recorded/stress.json) · [资源与结果汇总](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P135-translation-evidence-assistant/runs/recorded/summary.json) · [汇总代码](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/record_teacher_runs.py)
