# L5 P280｜维修责任 RAG 的五组场景复现

**题目出处**　L5 课件第 280 页，正文「复现环境与逐站检查」中的五组回放实验。第 276 至 279 页给出故障与对照场景。

**姓名**　吕澎

**学号**　2601210719

**代码仓库**　[https://github.com/KULIANLEN/llm-course-homework](https://github.com/KULIANLEN/llm-course-homework)

本实验用 C-240 维修请求核验维修执行方、零件费承担方和现场工时费承担方。先用五组回放定位 A1 在哪个阶段缺失，再单独调整候选上限和工单金额，检查证据完整性与各分项结果。

## 数据与流程

默认请求为核验员在 8 月 24 日核验 8 月 20 日的故障。合成索引共有十条记录，其中七份是正常核验所需的正式证据。其余是参考 FAQ、补充协议草案和外区附件。[合成输入 case.json](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L05/P280-rag-replay/case.json)

| 正式证据 | 本次核验读取的内容 |
|:--|:--|
| 主合同 C-240 §7、过渡附件 W-LW-v2 §2 | 签署日为 6 月 25 日，生效日为 7 月 10 日，因此沿用 v1。 |
| W-LW-v1 §4 | 集团授权维修点执行。过保 M2 的零件费与工时费在基准条款下由客户承担。 |
| P-MX72-r3 §6、S-LW-819 §1–2 | 手册将 F17 映射为 M2，工单记录事故日期、过保状态和两项金额。 |
| REG-C240、C-240-A1 §1、§3 | 登记册确认应有正式补充协议。A1 从 8 月 15 日起覆盖符合条件的零件费，8 月 22 日入库。 |

```mermaid
flowchart LR
    A["索引 · 10 条合成记录"] --> B["检索 · 角色、日期、区域和词项评分"]
    B --> C["组包 · 保留正式证据"]
    C --> D["规则核验 · 适用条款与分项金额"]
    D --> E["输出 · 维修方、零件费和工时费"]
```

检索按身份、资料截止日、地区和文档状态过滤，再按词项计数的点积排序并截取前 `k` 条。组包移除参考 FAQ。核验器检查合同、登记册和 A1，随后分别计算执行方、零件费与工时费。[复现脚本 run_lab.py](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L05/P280-rag-replay/run_lab.py)

## 实验一｜五组回放与故障定位

每组只改变一项请求条件或处理步骤。索引点数始终为 10。A1 在三站的去向用于定位断点，费用结果用于检查缺件时是否保留待核验状态。

| 场景 | 相对正常组的变化 | 候选 / 正式证据 | A1 在索引 / 候选 / 证据包 | 核验结果 |
|:--|:--|:--:|:--:|:--|
| 正常核验 | 基线，核验员，快照截至 8 月 24 日 | 8 / 7 | 有 / 有 / 有 | 集团付零件费 4,800 元，客户付工时费 1,200 元，集团授权维修点执行 |
| 检索故障 | 仅在查询过滤中排除 A1 | 7 / 6 | 有 / 无 / 无 | 缺 A1，费用待核验 |
| 组包故障 | 仅在组包时移除 A1 | 8 / 6 | 有 / 有 / 无 | 缺 A1，费用待核验 |
| 历史回放 | 截止日调至 8 月 21 日，事故日保持 8 月 20 日 | 6 / 5 | 有 / 无 / 无 | 当时登记未确认，费用待核验 |
| 售后一线 | 角色换为一线人员 | 5 / 4 | 有 / 无 / 无 | 转合同核验员 |

正常组 A1 排第 2，得分 15。登记册排第 8，得分 1。课件原实验列出的分数分别为 21 和 6。这里的词项分数来自合成文本，复现对照使用 A1 的阶段性去向、文档计数、状态与分项责任。[正常组检索输出](https://github.com/KULIANLEN/llm-course-homework/blob/3fe8cf6ca078ce9d8a757b4be5d6a387a3ded363/assignments/L05/P280-rag-replay/runs/replay/normal/04_retrieval.json)

- **检索故障**先查候选输出。索引点 4 仍可查到 A1，候选在应用排除条件后才缺件。回放正常过滤后，A1 回到候选与正式证据包。[检索故障的候选记录](https://github.com/KULIANLEN/llm-course-homework/blob/3fe8cf6ca078ce9d8a757b4be5d6a387a3ded363/assignments/L05/P280-rag-replay/runs/replay/drop_retrieval/04_retrieval.json)
- **组包故障**先比对候选顺序。候选与正常组一致，组包输出才记录 `injected_assembly_drop`。复查时保留相同候选，恢复该条证据的组包。[组包故障的证据记录](https://github.com/KULIANLEN/llm-course-homework/blob/3fe8cf6ca078ce9d8a757b4be5d6a387a3ded363/assignments/L05/P280-rag-replay/runs/replay/drop_assembly/05_assembly.json)
- **历史与角色对照**检查过滤是否符合业务边界。8 月 21 日尚不可读 8 月 22 日入库的 A1。一线角色也不具备读取该协议的权限。修复模拟故障后，这两项回放应继续给出待核验或转交。[五组实测摘要](https://github.com/KULIANLEN/llm-course-homework/blob/3fe8cf6ca078ce9d8a757b4be5d6a387a3ded363/assignments/L05/P280-rag-replay/runs/replay/summary.json)

## 实验二｜候选上限与必要证据覆盖

固定正常组的查询、语料、角色、快照、组包和核验规则，仅改变候选上限 `k`。预期在排名靠后的登记册进入证据包之前，核验器会保留待核验状态，即使 A1 已经排到第 2。程序记录候选数、正式证据数、缺少的必要证据和核验状态。[对照实验脚本 run_controls.py](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L05/P280-rag-replay/run_controls.py)

![不同候选上限对应的候选数和正式证据数。k 为 8 时首次达到七份必要证据。](https://raw.githubusercontent.com/KULIANLEN/llm-course-homework/3fe8cf6ca078ce9d8a757b4be5d6a387a3ded363/assignments/L05/P280-rag-replay/figures/candidate-budget.png)

| 候选上限 k | 实际候选 | 正式证据 | 缺少的必要证据 | 实测状态 |
|--:|--:|--:|:--|:--|
| 4 | 4 | 4 | C-240、W-LW-v2、REG-C240 | 缺必要证据 |
| 6 | 6 | 5 | W-LW-v2、REG-C240 | 缺必要证据 |
| 7 | 7 | 6 | REG-C240 | 登记未确认，费用待核验 |
| 8 | 8 | 7 | 无 | 按分项回答 |
| 10 | 8 | 7 | 无 | 按分项回答 |

`k = 7` 时 A1 已在最终证据包中，但补充协议的登记关系仍缺失。`k = 8` 时登记册进入证据包，核验完成。`k = 10` 时实际候选仍为八份，因为其余索引记录已被过滤。这个阈值取决于本案例的词项排序和证据集合。[候选上限实测记录](https://github.com/KULIANLEN/llm-course-homework/blob/3fe8cf6ca078ce9d8a757b4be5d6a387a3ded363/assignments/L05/P280-rag-replay/runs/controls/summary.json)

## 实验三｜工单金额的单变量对照

保持合同、事故日期、责任规则和检索配置一致。每轮只改一笔费用，同时更新工单文本和对应的结构化金额。预期变化只出现在该项金额。脚本逐组核对候选的分数和顺序、正式证据 ID、责任方和其他答复字段。

| 设置 | 零件费及承担方 | 工时费及承担方 | 维修执行方 |
|:--|:--|:--|:--|
| 基线 | 4,800 元，集团 | 1,200 元，客户 | 集团授权维修点 |
| 仅改零件金额 | 6,500 元，集团 | 1,200 元，客户 | 集团授权维修点 |
| 仅改工时金额 | 4,800 元，集团 | 1,800 元，客户 | 集团授权维修点 |

两组改动均只影响指定金额。查询未含金额词项，检索结果保持一致。此对照检验费用字段是否传到正确的答复位置，以及金额变化是否误改承担方。[金额对照实测记录](https://github.com/KULIANLEN/llm-course-homework/blob/3fe8cf6ca078ce9d8a757b4be5d6a387a3ded363/assignments/L05/P280-rag-replay/runs/controls/summary.json)

## 复现与核对

在本题目录使用 Python 3.12 运行。脚本只使用标准库。第一条命令回放五组场景，第二条运行五档候选上限和三组金额对照。

```bash
uv run --no-project --python 3.12 python run_lab.py --out runs/local_replay
uv run --no-project --python 3.12 python run_controls.py --out runs/local_controls
```

先核对两份 `summary.json`。如果某组结果不同，依次查看该组的 `02_index.json`、`03_request.json`、`04_retrieval.json`、`05_assembly.json` 和 `06_answer.json`，找出第一次偏离正常组的阶段。[复现说明](https://github.com/KULIANLEN/llm-course-homework/blob/3fe8cf6ca078ce9d8a757b4be5d6a387a3ded363/assignments/L05/P280-rag-replay/%E5%A4%8D%E7%8E%B0%E8%AF%B4%E6%98%8E.txt)

当前材料缺少课程原实验包、Windows 锁文件和 `verified` 记录。以上为 Python 3.12.13 下的合成数据结果，覆盖检索、组包与规则核验。课件的 Docling 解析、Qdrant Local 排序与 Haystack 环境仍需要原实验包才能逐项对照。[第 281 页生效日诊断](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L05/P281-a1-evidence-diagnosis/README.md)
