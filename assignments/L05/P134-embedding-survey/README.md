# L5 P134｜2026 年高性能与主流嵌入模型调研

**题目出处**　L5 课件第 134 页，正文思考题「2026 高性能与主流嵌入模型调研」。第 135 页为模型概览。

**姓名**　吕澎

**学号**　2601210719

对应课件第 130至135 页。以 2025 年底课件列举的模型为基线，核查截至 2026 年 12 月 9 日可查的官方文档、开放权重模型卡和技术报告。这里的“主流”指有清晰部署路径、可作为本题应用的候选，覆盖多语言文本、轻量推理、视觉文档与代码检索。

| 候选模型 | 部署、输入与向量规格 | 适合验证的场景 |
|:------------------------|:-----------------------------------|:----------------------------------|
| OpenAI text-embedding-3-small / large | 文本 API，单条输入上限 8,192 token，默认 1,536 / 3,072 维，可指定维度。 | 两档云端文本基线，测维度缩减、语料迁移和跨语言召回。［1］ |
| Gemini Embedding 2 | 云端多模态 API，输入上限 8,192 token，原生 3,072 维，可缩短输出。支持文本、图像、视频、音频和 PDF。 | 查询与扫描页、图表、语音片段的跨模态检索，按 API 文档单独核对各模态限制。［2］［3］ |
| Cohere Embed 5 Pro / Fast | 云端文本和图像，128K 上下文，支持 256 至 2,048 维，Pro 与 Fast 共享向量空间。 | 长文档与图像混合语料，以 Pro 建库、Fast 编码查询，实测延迟和召回。［4］ |
| Qwen3-Embedding-0.6B / 4B / 8B | 自托管文本模型，均支持 32K，输出最高分别为 1,024 / 2,560 / 4,096 维。 | 企业内部中英检索。先测 0.6B 与 4B 配合重排，再评估 8B 的增益。［5］ |
| BGE-M3 | 自托管文本模型，8,192 token，1,024 维稠密输出，另支持稀疏与多向量检索。 | 在同一语料比较纯稠密与混合检索，重点覆盖术语、编号和短查询。［6］ |
| EmbeddingGemma 2 | 开放权重，完整多模态 740M 参数，文本组件 270M，8,192 token，128 / 256 / 512 / 768 维。 | 资源受限的本地文本与图片检索，分别评估不同维度和可选编码器。［7］ |
| Voyage voyage-code-4 | 代码检索 API，32,000 token，默认 1,024 维，可选 256 / 512 / 2,048 维。 | 用自然语言找实现、用符号或代码片段找关联文件，作为专用对照。［8］ |


## 公开结果怎样支撑选型

**同一张公开表内可以量化规模收益。** Qwen 在其 2025 年 6 月公开的 MTEB 多语言结果表中列出了下列值。用它认识基线之间的差异，并结合当前榜单任务覆盖检查，不从旧快照推断 2026 年的实时名次。［5］［9］

| 模型 | 多语言任务均分 | 检索子项 |
|:--|--:|--:|
| text-embedding-3-large | 58.93 | 59.27 |
| BGE-M3 | 59.56 | 54.60 |
| Qwen3-Embedding-0.6B | 64.33 | 64.64 |
| Qwen3-Embedding-4B | 69.45 | 69.60 |
| Qwen3-Embedding-8B | 70.58 | 70.88 |

这组公开结果中，Qwen3 的检索子项从 0.6B 到 4B 提高 4.96 分，从 4B 到 8B 再提高 1.28 分。如果在本地业务集上也出现类似的边际收益，应先验证 4B 能否满足质量和延迟目标。BGE-M3 作为混合检索组件的能力还需验证稀疏与稠密融合，表中的单个分值不足以替代整套管线评估。［5］［6］

**2026 年更新的代表性变化。** Google 公布的同表对照中，Gemini Embedding 2 和 Gemini Embedding 001 的多语言 MTEB 任务均分为 69.9 和 68.4，代码任务均分为 84.0 和 76.0。EmbeddingGemma 2 模型卡在其自身测试中报告多语言 v2 均分从一代的 61.15 到二代的 61.36，代码 v1 从 68.76 到 78.68。两组对照各自说明升级收益。对于扫描文档，可另外测试保留词元级向量的 Perplexity `pplx-embed-v2-late`，并记录多向量索引的容量和查询开销。跨来源比较需要核对任务版本、覆盖率、输入指令、输出维度和训练集重叠。［2］［7］［9］［10］

## 面向业务的对照实验设计

- 抽取 **240 条**脱敏查询作为拟议评测集，分为精确编号、单语改写、跨语检索和多证据问题四组，各 60 条。加入过期版本、他项目同名术语及相近编号作为难负例。由双人分别标注可用原文和版本，仲裁分歧。按项目与时间切分调参集和测试集，并剔除近重复条目。
- 固定语料快照、切块、权限过滤、候选预算和重排器。先对比 BM25、BGE-M3、Qwen3-0.6B 与 4B，再对入围者加入稠密加关键词融合及同一重排器。各模型采用文档建议的 query / document 编码模式，并单独记录原生维度与压缩维度。以暴力近邻抽样检查 ANN 召回，避免把索引近似损失归因于嵌入。
- 报告 Recall@20 与 nDCG@10，多证据题另外记必需证据全部进入前 20 的查询比例。按语对和题型分层，报告查询级配对 bootstrap 区间、P95 检索延迟、离线吞吐与重建索引成本。以 300 万条 float32 向量估算原始向量占用，1,024 维约 12.29 GB，2,560 维约 30.72 GB，另计索引、元数据和副本。

在第 174 页给定的团队资源下，先并行试验 **BM25 + Qwen3-Embedding-0.6B** 和 **BGE-M3 混合检索**。如果跨语检索或多证据覆盖低于验收目标，再用 4B 对照增益。表内公开分数属于文献数据，本段为拟议业务试验。

## 参考资料

- ［1］OpenAI. Vector embeddings. [API 文档](https://developers.openai.com/api/docs/guides/embeddings)
- ［2］Google DeepMind. Gemini Embedding 2. [官方模型与对照结果](https://deepmind.google/models/gemini/embedding/)
- ［3］Google. Gemini API Embeddings. [输入限制与接口文档](https://ai.google.dev/gemini-api/docs/embeddings)
- ［4］Cohere. Embed 5. [模型规格](https://docs.cohere.com/docs/models#embed) · [发布说明](https://cohere.com/blog/embed-5)
- ［5］Qwen Team. Qwen3-Embedding. [模型与评测表](https://github.com/QwenLM/Qwen3-Embedding)
- ［6］BAAI. BGE-M3. [官方模型卡](https://huggingface.co/BAAI/bge-m3)
- ［7］Google DeepMind. EmbeddingGemma 2. [官方模型卡](https://huggingface.co/google/embeddinggemma-2)
- ［8］Voyage AI. Text Embeddings. [模型与参数文档](https://docs.voyageai.com/docs/embeddings)
- ［9］Enevoldsen et al. MMTEB. [论文](https://arxiv.org/abs/2502.13595) · [官方排行榜](https://huggingface.co/spaces/mteb/leaderboard)
- ［10］Perplexity. Multimodal Embeddings Beyond a Single Vector. [技术说明](https://www.perplexity.ai/en-GB/hub/blog/multimodal-embeddings-beyond-a-single-vector)
