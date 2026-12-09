# L5 P281｜A1 齐备后仍失答的最小替换实验

**题目出处**　L5 课件第 281 页，正文思考题「如果候选和完整证据包均有 A1，答复仍错，你下一次只改什么？」

**姓名**　吕澎

**学号**　2601210719

**代码仓库**　[https://github.com/KULIANLEN/llm-course-homework](https://github.com/KULIANLEN/llm-course-homework)

## 下一次只改什么

先在同一次请求上记录从 A1 读出的合同号、设备、故障类别、过保状态、生效日和覆盖项目，并核对它们与工单及手册是否一致。若字段齐备且值正确，下一次只替换一个可检验的判断条件。这里选择**生效日起点的日期比较**，对照包含生效当天的 `event >= starts` 与故意排除当天的 `event > starts`。[规则核验脚本 run_lab.py](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L05/P280-rag-replay/run_lab.py)

## 对照设计

A1 自 8 月 15 日起覆盖符合条件的故障，于 8 月 22 日入库。事故日决定责任条款是否适用，资料截止日决定这次查询能否看到 A1。本实验固定 8 月 24 日的资料快照，因此三次事故日期对照均可以读到 A1。

| 实验要素 | 处理方式 |
|:--|:--|
| 观测日期 | 分别设为 8 月 14、15、16 日，并同步更新配套工单日期。 |
| 日期内对照 | 同一日期只执行一次检索和组包。两个比较符读取同一份证据包，并核对输入的 SHA-256。 |
| 固定条件 | C-240、MX-72、F17 / M2、过保、核验员角色及 8 月 24 日快照。 |
| 预期变化 | 两种比较符应只在生效当天产生分歧，且分歧只影响零件费承担方。 |
| 观测量 | A1 是否在候选与证据包中、规则是否适用、零件费承担方、工时费承担方和维修执行方。 |

实验将日期比较作为规则核验器的参数，调用同一个核验函数。每次运行后再次检查证据包哈希，确认比较过程没有改写输入。故障规则用于模拟边界错误。[成对对照脚本 run_boundary_diagnostics.py](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L05/P281-a1-evidence-diagnosis/run_boundary_diagnostics.py)

## 实测结果

![三天的零件费承担方对照。两种规则仅在 8 月 15 日产生分歧。](https://raw.githubusercontent.com/KULIANLEN/llm-course-homework/3fe8cf6ca078ce9d8a757b4be5d6a387a3ded363/assignments/L05/P281-a1-evidence-diagnosis/figures/effective-date-comparison.png)

| 事故与工单日期 | 两次判断使用的证据哈希前缀 | 包含当天 `>=` | 排除当天 `>` | 观察 |
|:--|:--|:--|:--|:--|
| 8 月 14 日 | `ee18593408` | 客户 | 客户 | 生效前均采用基准责任 |
| 8 月 15 日 | `430612783e` | 集团 | 客户 | 同一证据下，比较符改变了零件费承担方 |
| 8 月 16 日 | `0c0f2d0cdd` | 集团 | 集团 | 生效后两种规则均采用 A1 |

三组证据包都包含 A1，零件费金额始终为 4,800 元。现场工时费始终为 1,200 元且由客户承担，维修始终由集团授权维修点执行。8 月 15 日的错误由生效日边界判断触发，证据包、金额和覆盖项目在这一对比较中保持一致。[三组对照的实测摘要](https://github.com/KULIANLEN/llm-course-homework/blob/3fe8cf6ca078ce9d8a757b4be5d6a387a3ded363/assignments/L05/P281-a1-evidence-diagnosis/runs/diagnostics/summary.json)

## 如何用这组对照排查

1. **先看 A1 是否进了最终证据包。** 如果只在候选中出现，应检查组包阶段。P280 的两组故障提供了对应日志。[P280 检索与组包复现](https://github.com/KULIANLEN/llm-course-homework/blob/main/assignments/L05/P280-rag-replay/README.md)
2. **证据齐备时检查字段。** 若抽出的生效日或覆盖项目与原文不一致，应由字段读取和条款理解开始查。若字段一致且只在生效当天失答，优先核对比较符与日期的标准化。
3. **确认哪一项结果发生变化。** A1 只覆盖零件费。若零件费判断正确而工时费或执行方被同时改动，应继续核对分项覆盖逻辑。

这组结果验证了合成条件下的边界诊断方法。定位一条实际错误答复还需要它的请求、完整证据包和输出记录，才能先确认问题发生在字段读取还是规则合并。

## 复现

在本题目录使用 Python 3.12。第一条命令复跑原有的两个边界日期，第二条复跑三个日期下共六次规则判断。

```bash
uv run --no-project --python 3.12 python ../P280-rag-replay/run_lab.py --suite boundary --out runs/local_boundary
uv run --no-project --python 3.12 python run_boundary_diagnostics.py --out runs/local_diagnostics
```

推荐先看 `diverging_dates` 是否只有 `2026-08-15`，再核对同一日期下的两个 `evidence_sha256` 与分项答复。[原有双日期回放](https://github.com/KULIANLEN/llm-course-homework/blob/3fe8cf6ca078ce9d8a757b4be5d6a387a3ded363/assignments/L05/P281-a1-evidence-diagnosis/runs/boundary/summary.json) · [新增规则对照记录](https://github.com/KULIANLEN/llm-course-homework/blob/3fe8cf6ca078ce9d8a757b4be5d6a387a3ded363/assignments/L05/P281-a1-evidence-diagnosis/runs/diagnostics/summary.json)
