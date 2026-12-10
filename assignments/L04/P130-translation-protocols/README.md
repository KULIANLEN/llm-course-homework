# L4 P130｜固定三份候选之后：标准片段翻译的四协议实验

**题目出处**　L4 课件第 130 页，研究练习「同一应用目标的四种调用协议：最精准翻译的现实需求」。

**姓名**　吕澎

**学号**　2601210719

**代码仓库**　[https://github.com/KULIANLEN/llm-course-homework](https://github.com/KULIANLEN/llm-course-homework)

## 研究问题与交付物

任务是把标准式英文片段译成简体中文，输出逐句译文，保留术语、义务强度、否定范围、条件、数字和单位。同一份正确原文和术语表给四种协议，检验额外计算带来的收益究竟是**更容易生成合格译文**，还是**更容易选中已经生成的合格译文**。再单独控制附件信息，检查失败是否来自材料不全。

在 8 条独立测试上，直接调用与单条分解均通过 8/8 的预设约束检查。三候选池覆盖 8/8，聚合和验证选择各选中 7/8。直接调用在这批题上花费最低，共 756 个输入、输出 token。验证选择在相同候选上多用了 1,362 个 token，最终通过数与聚合相同。逐句复核还发现自动检查会漏判等价表达，也会放过义务强度错误。下文保留这两类证据以及完整轨迹。

## 数据来源、预算与独立验收

英文条款、术语映射和中文参考由课程任务自行构造，用来表现标准文本常见的限制条件。4 条开发样例验证提示、解析和检查器，8 条冻结的测试样例更换设备、句式和约束组合。另有 2 条带附件依赖的查询，用在信息对照。参考译文和检查项只供评估，模型调用获得的是问题原文、术语以及该条件允许的材料。[语料与检查规则](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/fixtures.json)

| 测试题 | 核心验收点 |
|:--|:--|
| T01 | 维护模式、绿灯持续至少 5 秒，保持必要条件 |
| T02 | 250 kPa 是压力上限，启动测试是例外 |
| T03 | 参考样品的两个负温度端点和存储区间 |
| T04 | 通气口禁止涂密封剂，接缝则要涂两层 |
| T05 | 低于 12 V 时须在 30 秒内断开电源 |
| T06 | 仅主管可重置计数器，两个防护罩都须已关闭 |
| T07 | 每 24 小时检查垫片是推荐，出现裂纹后更换属义务 |
| T08 | 两种传感器任一报告故障，都禁止启动循环 |

模型为本地 Qwen3-VL-4B 的文本解码器。加载 Comfy-Org 的 FP8 权重，用矩阵缩放系数恢复为 BF16，使用共有文本位置，不加载视觉层。模型和 tokenizer 的 SHA-256、运行版本及线程参数记录在摘要中。所有候选都通过 CPU 上的实际推理生成，合成的是测试条款。运行方式使用 Python 3.12、PyTorch、Transformers 和 safetensors，无外部付费调用。[模型权重文件页](https://huggingface.co/Comfy-Org/Qwen3-VL/blob/main/text_encoders/qwen3vl_4b_fp8_scaled.safetensors) · [模型原始配置](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct/raw/main/config.json) · [共享模型加载代码](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/lab_model.py)

评分侧按题使用预先写好的约束检查。程序先验证参考译文本身能通过检查，再运行四协议。一个译文须通过该条所有硬条件，表中的「通过」均按这个口径计算。该检查可定位术语和关键条件的差异，也可能漏判不同表达形式或放过语义错误。下面对具体失败另给原文对照。

## 四种调用协议

| 协议 | 生成与选择 | 候选预算和成本记法 |
|:--|:--|:--|
| A 直接 | 用原文与术语表，贪心生成一份译文 | 1 次调用，最多 62 个输出 token |
| B 单条分解 | 同一模型、同一材料。先列一行关键约束，再给译文，评估译文部分 | 1 次调用，最多 95 个输出 token。中间步骤也记入成本 |
| C 多候选聚合 | 以三个种子独立采样。对空白、大小写、标点作有限归一化，选得票最多的组。平票按固定候选顺序选 | 3 次生成，各最多 62 个输出 token，温度 0.75、Top-p 0.92。归并另记录 CPU 耗时 |
| D 同候选库验证选择 | 使用 C 的同一份三候选池。模型读原文、术语与候选后返回编号。无法解析的编号按 C 的规则退回 | 3 次候选生成加 1 次编号选择，选择最多 10 个输出 token |

C 和 D 的候选完全相同，所以二者差异可归到选择策略。D 按独立部署时的完整成本计入三份候选，即使实验采样只做一次。A、B 是单候选，覆盖率与最终产出合格率相同。各组不用完相同数量的 token，比较时同时给出质量和实耗。成本统计包括输入、输出（含终止 token）和模型生成耗时，加载计时另列。[协议与评估代码](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/run_translation.py)

## 固定正确材料的实测

| 协议 | 候选覆盖 | 最终通过 | 覆盖时选中合格 | 调用次数 | 输入 token | 输出 token | 生成耗时（秒） |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| A 直接 | 8/8 | 8/8 | 8/8 | 8 | 612 | 144 | 48.20 |
| B 单条分解 | 8/8 | 8/8 | 8/8 | 8 | 780 | 414 | 119.63 |
| C 多候选聚合 | 8/8 | 7/8 | 7/8 | 24 | 1,836 | 425 | 150.09 |
| D 验证选择 | 8/8 | 7/8 | 7/8 | 32 | 3,182 | 441 | 182.32 |

![P130 四协议的候选覆盖、最终通过和 token 成本对照](https://raw.githubusercontent.com/KULIANLEN/llm-course-homework/main/assignments/L04/P130-translation-protocols/figures/protocol-results.png)

覆盖表示至少出现一份通过预置规则的候选。对 C 与 D，覆盖分子相同。耗时是本机 CPU 生成调用之和，模型加载与校验分别记录。本次加载与权重、配置指纹核对合计 21.24 秒。8 题中有 5 题的三份归一化译文没有重复，编号解析回退 0 次。

| 测试题 | A 最终 | B 最终 | C/D 池合格候选数 | C 选中 | D 选中 |
| :-- | :-- | :-- | :-- | :-- | :-- |
| [T01 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/traces/T01.json) | 通过 | 通过 | 2 | 1 号 通过 | 2 号 通过 |
| [T02 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/traces/T02.json) | 通过 | 通过 | 3 | 2 号 通过 | 2 号 通过 |
| [T03 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/traces/T03.json) | 通过 | 通过 | 3 | 1 号 通过 | 2 号 通过 |
| [T04 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/traces/T04.json) | 通过 | 通过 | 3 | 1 号 通过 | 3 号 通过 |
| [T05 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/traces/T05.json) | 通过 | 通过 | 3 | 1 号 通过 | 3 号 通过 |
| [T06 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/traces/T06.json) | 通过 | 通过 | 3 | 1 号 通过 | 1 号 通过 |
| [T07 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/traces/T07.json) | 通过 | 通过 | 2 | 1 号 失败 | 1 号 失败 |
| [T08 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/traces/T08.json) | 通过 | 通过 | 3 | 1 号 通过 | 2 号 通过 |

## 失败轨迹与原因

| 轨迹 | 看到了什么 | 诊断 |
|:--|:--|:--|
| T07 独立测试 | 三份候选中的 2、3 号通过预设检查。三个归并桶各得一票，聚合平票选 1 号，验证模型也明确返回 1。它把更换写成「裂开则应更换」，漏过了当前裂纹检查。 | 按预设指标是有覆盖却选错，且额外的编号调用没有挽回。需要再检查选择器与评估判据是否在评同一约束。 |
| T07 语义复核 | 源文并列 `should inspect` 与 `shall replace`。三份候选均把第一处译成「应检查」，推荐与义务的区分变弱。A 和 B 在此题也用「应检查」，尽管规则打分通过。 | 评分侧把「应」认作推荐，造成自动合格与语义忠实的差异。按标准起草口径，更准确的写法是「宜每 24 小时检查一次垫片，出现裂纹时应更换」。 |
| T01 候选 3 | 「指示灯保持绿色至少 5 秒之前不得进入维护模式」保留了必要条件，但没有命中「除非」「才」「方」等规则。 | 关键词检查漏掉等价表达。该候选未被聚合或验证组选中，因此不改变这两组在 T01 的最终判定。 |
| D03 开发题 | 聚合选择「检修门未锁紧」，验证选择「检修门未锁定」。预设检查只认后者，前者也表达了门必须锁紧才能启动。 | 这一条的打分改善主要体现措辞与预设词形的契合。保留原始译文可避免把它解释成普遍的语义收益。 |

T07 的协议失败、T01 的复核差异和开发题的行为都可从原始输出复查。下面保留自动结果为固定口径，不用事后规则覆盖原记录。结果结论只适用于这批标准式片段和当前配置。[T07 完整轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/traces/T07.json) · [T01 完整轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/traces/T01.json) · [D03 完整轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/traces/D03.json) · [ISO 起草用语说明](https://www.iso.org/ISO-house-style.html) · [GB/T 1.1—2020 用语解读](https://cmiftc14.caams.org.cn/cntitem?id=829)

## 单独开放外部信息

I01 和 I02 分别把吹扫的最短时间、检查的最长间隔放在独立附件。源条款只含附件标识。对照一没有附件，提示保留引用且标出缺口。对照二直接提供正确附件。对照三只允许一次按编号的精确查表，把找到的同一内容交给模型。后两组最终提示逐字符相等，均贪心生成。这个设计比较输入信息能否改变结论，查表成本单记。

| 条件 | 正确展开数值和界限 | 明确标出缺附件 |
| :-- | :-- | :-- |
| 无附件 | 0/2 | 2/2 |
| 固定提供正确附件 | 2/2 | 0/2 |
| 按编号查一次 | 2/2 | 0/2 |

I01 无附件时保留最小吹扫时间的附件引用，得到附件后补全为**不得少于 35 秒**。I02 无附件时保留检查间隔的附件引用，得到附件后补全为**不得超过 48 小时**。两题的固定附件与查表条件均生成了逐字相同的答复。后两组输入合计 228 token、输出合计 44 token，无附件组分别为 208 和 42。查表组另记录一次本地检索时长。该对照表明在这两个问题上，读取缺失材料改变了可交付内容，取得正确材料后模型能够纳入数值。[I01 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/traces/I01.json) · [I02 轨迹](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/traces/I02.json)

## 下一项最小实验

冻结现有原文、候选、聚合结果和验证选择，**只替换验收判据**。对保留相同意思的两种否定句式、同一数值上下限和「宜／应」最小对照进行逐项盲审。审阅时隐藏候选出自哪个协议，按规范强度、值域和作用对象标注，每项记录原文与译文中对应的片段。

要看的结果是：第一，T01 一类的等价表达能否从误拒恢复。第二，T07 中把建议改成义务的候选是否仍被视为覆盖。若术语语义复核后池里没有合格译文，应先改善材料或候选生成。若池里仍有合格译文、选中的却依然有错，应再比较按关键约束打分的选择器。这样可用同一池区分评估误差、生成缺口和选择损失。

## 复现与归档

在仓库根目录准备 Python 3.12 环境和权重、tokenizer 文件夹。Tokenizer 使用 ComfyUI 的 `qwen25_tokenizer`，其特殊聊天 token ID 和文件指纹与运行记录一起核对。权重与 tokenizer 从公开来源或本机缓存加载。执行时将路径替换成相应的本地路径。[Tokenizer 文件夹](https://github.com/Comfy-Org/ComfyUI/tree/master/comfy/text_encoders/qwen25_tokenizer) · [依赖清单](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/requirements.txt)

```bash
uv venv --python 3.12
uv pip install --python .venv/bin/python -r assignments/L04/requirements.txt
.venv/bin/python assignments/L04/P130-translation-protocols/run_translation.py \
  --weights /path/to/qwen3vl_4b_fp8_scaled.safetensors \
  --tokenizer /path/to/qwen25_tokenizer --threads 8 \
  --out assignments/L04/P130-translation-protocols/runs/local_replay
```

每题 JSON 保留输入、候选原文、三份候选的逐项合格结果、归并与选择过程、最终译文及资源计数。摘要分别统计开发集、测试集和附件对照。重跑时先对照模型指纹、样本、输出和 token，耗时会随硬件和系统负载变化。[完整轨迹](https://github.com/KULIANLEN/llm-course-homework/tree/main/assignments/L04/P130-translation-protocols/runs/recorded/traces) · [运行摘要](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L04/P130-translation-protocols/runs/recorded/summary.json)
