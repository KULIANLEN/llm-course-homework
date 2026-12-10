# L4 P130｜固定三份候选之后：标准片段翻译的四协议实验

**题目出处**　L4 课件第 130 页，研究练习「同一应用目标的四种调用协议：最精准翻译的现实需求」。

**姓名**　吕澎

**学号**　2601210719

**代码仓库**　[https://github.com/KULIANLEN/llm-course-homework](https://github.com/KULIANLEN/llm-course-homework)

## 研究问题与验收

在固定模型和英文材料时，分解、多候选生成和在同一候选库上验证选择，分别能改善标准片段翻译的哪个环节？本实验把**有没有合格候选**和**最终是否选中合格候选**分开计数，再单独检验给模型一次术语提示是否有用。

交付物是可直接放回技术文档的简体中文片段。每题在看到生成结果前锁定必查项，包含专业词义、标签和编号、情态和否定、角色及条件。使用老师参考和错误原因逐项对照，完整表达并保留这些约束才算通过。使用允许的同义词、不同语序，或保留英文中已经存在的句子片段，均可通过。分解协议还须提取出“译文”字段。输出达到长度上限时视为未完成。评定由一次逐项复核完成，公布每份被拒稿的原因。

| 老师原文件 | 全文件条数 | 开发／留出选入 | 本实验的用途 |
|:--|--:|--:|:--|
| `correct_translations.json` | 1,656 | 1／3 | 翻译输入和参考，覆盖编号、标签及否定 |
| `translation_errors.json` | 504 | 1／3 | 翻译输入和硬错误约束，包括术语消歧 |
| `contextual_polish.json` | 122 | 1／2 | 翻译输入和可接受表达的边界 |
| **合计** | | **3／8** | 每个源句组只出现一次 |

按英文源句做 NFKC、空白归一和大小写折叠后分组，再目的性选择覆盖不同验收项的短片段。P130 的开发、留出与 P135 使用的源句组互斥。主实验只给英文。带标签的正误语料用于制定验收，参考译文不进提示。样本表能以 1 起始记录号定位老师原始行，文件校验值可排除版本不一致。[样本与验收项](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/teacher-cases.json)

## 四种调用协议

| 协议 | 一条请求怎么运行 | 调用预算及停止 |
|:--|:--|:--|
| **A 直接调用** | 以固定提示贪心生成简体译文 | 1 次，输出上限 112 token |
| **B 单条分解** | 单次提示先整理必保留项，再给译文，程序只交付“译文”之后的文本 | 1 次，输出上限 176 token |
| **C 候选聚合** | 用 A 的提示分别按 1301、1302、1303 采样。对格式归一后的译文计票，平票选最先出现者 | 3 次，每次上限 112 token |
| **D 同池验证选择** | 重用 C 的三个候选。模型看到英文与编号候选，只返回候选编号。编号无效或所选输出未完成时回退 C | 3 次生成加 1 次验证，验证上限 20 token |

C 只归一 Unicode、首尾空白、反引号及句末约定的标点，保留术语、否定、编号和标签。D 没有教师标签，也不重生成或组合候选。因此 C、D 的候选覆盖在任何时候都相同。实验物理执行每题 6 次模型调用，成本对比按协议分别计入独立部署所需调用，C、D 各计入同一组三次采样。

全部使用本地 Qwen3-VL-4B 的文本权重，FP8 权重按缩放因子转为 BF16、CPU 8 线程。C、D 采样温度 0.75、top-p 0.92，其余贪心。主要成本为输入输出 token、模型调用次数和推理秒数。模型加载另记，验证所用 token 与用时计入 D。每条日志保留 seed、上限和停止方式。[运行代码](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/run_translation.py) · [模型权重](https://huggingface.co/Comfy-Org/Qwen3-VL/blob/main/text_encoders/qwen3vl_4b_fp8_scaled.safetensors)

## 留出结果及成本

| 协议 | 最终通过 | 有覆盖时选对 | 模型调用 | 输入／输出 token | 推理总秒数 | 每题中位秒数 |
|:--|--:|--:|--:|--:|--:|--:|
| A | 5/8 | — | 8 | 407／118 | 35.84 | 4.22 |
| B | 6/8 | — | 8 | 479／278 | 74.51 | 8.82 |
| C | 5/8 | 5/5 | 24 | 1,221／359 | 110.49 | 12.50 |
| D | 5/8 | 5/5 | 32 | 2,098／375 | 131.09 | 15.03 |

四个协议在开发集均通过 3/3。留出集上 B 因 T07 多通过一题，单题推理中位数从 A 的 4.22 秒增至 8.82 秒。C 和 D 的共同 Pass@3 为 **5/8**，有覆盖的 5 题两种协议均选对。验证器改变了四道题的候选编号，最终判定没有变化。D 比 C 多用 8 次调用和 20.60 秒。模型启动耗时 55.33 秒，单独记账。

| 样例及主要检查 | A | B | 候选通过数 | C 最终 | D 最终 |
|:--|:--:|:--:|--:|:--:|:--:|
| T01 章节与规则编号 | 通过 | 通过 | 3/3 | 通过 | 通过 |
| T02 标签原样保留 | 未过 | 未过 | 0/3 | 未过 | 未过 |
| T03 否定与句间关系 | 通过 | 通过 | 3/3 | 通过 | 通过 |
| T04 术语工作中的应用 | 通过 | 通过 | 3/3 | 通过 | 通过 |
| T05 排版层级和样式 | 通过 | 通过 | 3/3 | 通过 | 通过 |
| T06 语法数、格及与格 | 未过 | 未过 | 0/3 | 未过 | 未过 |
| T07 图题和相对计划值 | 未过 | 通过 | 0/3 | 未过 | 未过 |
| T08 同意作为条件 | 通过 | 通过 | 2/3 | 通过 | 通过 |

![四协议准确率与每题模型耗时](https://raw.githubusercontent.com/KULIANLEN/llm-course-homework/main/assignments/L04/P130-translation-protocols/figures/protocol-results.png)

## 一次术语查询与固定资料对照

从错误语料选三道术语题，另外比较同一直接调用模板的三种输入。无提示为基础，实际查询从本地索引按规范化英文键查一次，固定资料组把同一份术语短提示直接交给模型。短提示根据老师错误原因拟定，只有术语和场景信息。T06 特意从本地索引移除，固定资料组仍然提供提示，以观察已知漏检。检索不产生新的候选池。两组均拿到相同字串时，查询与固定资料在模型端应等价。

| 样例 | 实际查询 | 无提示 | 一次查询 | 固定资料 | 观察 |
|:--|:--|:--|:--|:--|:--|
| T04，application | 命中 | 通过 | 未过 | 未过 | 译文含义正确，但两种有提示输入均将术语提示回显到输出 |
| T05，styles | 命中 | 通过 | 通过 | 通过 | 三组都译出排版样式。提示改变表达，验收结果相同 |
| T06，number / case | 漏检 | 未过 | 未过 | 未过 | 固定组拿到语法场景仍将“数”写为“数量”、将“与格”写成“宾格”，并回显提示 |
| **合计** | **2/3** | **2/3** | **1/3** | **1/3** | 最终产物按同一验收项检查，提示行单独视为输出格式失败 |

无提示、一次查询和固定资料三组的模型推理分别耗时 10.76、15.61 和 20.78 秒，输入／输出 token 分别为 143／34、180／53 和 200／73。三次字典查询均低于 0.01 毫秒。T06 既有一次实际获取失败，又有正确语法提示提供后仍误译的失败。由此应先检查提示怎么被使用。只增加索引命中不会修复这个样例。

## 失败轨迹与下一项最小实验

- **T02，标签在生成阶段丢失。** A、B 和三个采样都把 `<Etymology>` 变成 `<词源>`。C 在两份相同答案中选第 1 份，D 返回第 2 份，交付的标签同样被改写。模型选择再准确也只能在三份失败译文之间选择。
- **T06，候选池缺少合格答案，验证器还偏向更差的一份。** C 平票落到第 1 份，它保留“与格”却把语法的“数”写成“数量”。D 选第 2 份，连“与格”也写成“宾格”。严格验收两份都失败，严重程度有区别。
- **T07，分解保住了比较关系。** A 以及三个采样把 `variance against plan` 写成方差与计划的比较，B 的译文是相对计划值的偏差。挑选再多次仍只能在现有候选之间选择。
- **T08，语义接近的输出仍要检查条件。** 第 2 份把接受者同意这一前提改成对 S 的行为指令，另两份保留前提。C 选第 1 份，D 选第 3 份，均通过。同一道题内的不同表述无需按字面全等。

**下一轮最小实验。** 先只改生成提示中的约束表达。在同一英文、模型、三个种子和输出预算下，基线用原提示，试验组明确约定“标签原样照抄，术语和例项逐项在最终一行落实”。T06 两组都提供同一份提示，并增加预先锁定的同类型新片段。对每个候选逐项盲核，先比较候选有无合格译文，再用冻结的 C、D 选择。如果新增的合格候选能稳定被选中，我会优先修生成约束。若新候选池已出现合格答案、交付仍错，再给原验证器增加单个标签或术语的验收检查。若两组覆盖相同且错误仍集中在例项词义，应单独查验术语条目是否提供了具体词对。

这些数字来自 8 道有目的挑选的短片段，足以复查上述轨迹。扩大到更长条款、多段指代和不同语种前，应另留独立源句组。

## 复现

从项目根目录运行。需要老师原始三份 JSON、本地模型权重和 Qwen 分词器目录。在课程环境中可用 `uv` 安装依赖。发布的逐题记录包含候选原输出、提取结果、投票组、验证决定、失败项和资源。老师原始英文、参考译文和完整提示可用样本指针及运行脚本在本地产生。下列命令默认报告同一批材料，复跑时间随硬件而变。[依赖文件](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/requirements.txt) · [分词器文件](https://github.com/Comfy-Org/ComfyUI/tree/master/comfy/text_encoders/qwen25_tokenizer)

```bash
uv venv --python 3.12
uv pip install -r assignments/L04/requirements.txt
.venv/bin/python assignments/L04/P130-translation-protocols/run_translation.py \
  --materials /path/to/sucai \
  --weights /path/to/qwen3vl_4b_fp8_scaled.safetensors \
  --tokenizer /path/to/qwen25_tokenizer \
  --out /tmp/l4-p130
```

独立评定记录在 `grading.json`，汇总程序读取完整运行日志和评定后重算表格。再次运行出现文本差异时，使用相同验收项重新评定。[逐题判据与评定](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/grading.json) · [留出逐题轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/test.json) · [开发逐题轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/dev.json) · [术语对照轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/feedback.json) · [汇总数据](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/summary.json) · [汇总代码](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/record_teacher_runs.py)
