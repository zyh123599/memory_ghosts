# Memory Ghosts — 研究 IDEA 定稿

**自进化智能体中被污染巩固记忆的可追溯回滚**
*Provenance-Aware Rollback of Poisoned Consolidated Memories in Self-Evolving LLM Agents*

面向 CCF-A · 安全 / ML / NLP 多出口 · 定稿日期 2026-07-02

> 本文档是可投前的选题定稿，记录动机、定位、贡献与实验设计。代码仓库实现的是其中
> **贡献一的最小可复现 demo** 以及贡献二/三的原型（见 `docs/design.md`）。

## 一句话

在自进化智能体中，一条被投毒的经验一旦被巩固成抽象规则 / 技能 / 偏好 / 检索图节点，
删掉原始条目并不能消除其影响——污染以“记忆幽灵 (memory ghosts)”的形式残留在派生层。
本工作定义这一现象，提出基于派生谱系图的可追溯、可验证、低损伤回滚方法，并用行为级
指标证明其有效性。

---

## 1 动机与问题定位

### 1.1 为什么这个方向值得做

Agent memory 是当前最热的方向之一，但绝大多数工作在做“怎么记得更好”。真正刚开始变热、
且缺口明显的是记忆的**安全与治理侧**。三个已被验证的事实支撑本选题：

1. **污染会持久化。** Zombie Agents 证明伪造的记忆条目可通过自我强化注入，把一次间接
   注入变成跨会话的持久控制；现有防御主要停留在 prompt 层的数据-指令隔离。
2. **防御单独使用不够稳。** Agent Security Bench 将 memory poisoning 等多类攻击纳入统一
   评测，报告最高平均攻击成功率 84.30%。污染“漏进记忆库”是常态而非例外。
3. **现代记忆会“蒸馏”，而非存原始记录。** ReasoningBank 把成功/失败经验蒸馏成可复用的
   reasoning strategies；Mem0、A-MEM 在做长期记忆的抽取、组织、巩固与检索。一条被污染
   的轨迹会被抽象成规则，再影响后续 episode 生成的新记忆。

**核心直觉：删掉原始污染条目 ≠ 删掉污染影响。** 因为污染已经进入
summary / rule / strategy / graph relation / preference 等派生层。这个反直觉、可复现的
现象，就是本工作的“记忆幽灵”卖点。

### 1.2 重新定位：从 unlearning 收窄到 consolidation rollback

- **不主打**：“我们首次研究 agent memory unlearning。”（叙事已被近邻占据。）
- **改为主打**：研究自进化智能体中的 **memory consolidation rollback**——当污染轨迹已经
  被巩固成抽象规则、技能、偏好、检索图节点后，如何追踪污染影响并重建干净的记忆状态。

边界因此清晰：不做写入时的过滤器，也不做参数级隐私遗忘，而是做“错误经验被巩固传播
之后”的事后治理与行为级回滚。

## 2 最大风险：近邻已经出现

| 近邻 | 它做什么 | 本工作差异化（要守住的边界） |
|---|---|---|
| **A-MemGuard** | 记忆写入/使用时的主动防御，报告攻击成功率可降 95%+。 | 它是前置过滤；本工作做污染漏入并被巩固之后的事后回滚。二者互补，可作为一条基线。 |
| **Agentic Unlearning (SBU)** | 参数+持久记忆双通路遗忘；记忆通路做 dependency closure-based unlearning。 | 关键区分：它在医疗 QA 上做隐私信息移除，不碰“被投毒经验巩固成技能/策略后的行为级回滚”；且作者自承依赖追踪无法覆盖跨智能体信息流。这正是本工作的空间。**必跑基线（SBU 记忆通路）。** |
| **TierMem** | provenance-linked 双层记忆：summary 与不可变原始日志相连，检索时按需升级验证（ICLR 2026）。 | 它用 provenance 做检索验证；本工作用 provenance 做撤销、重蒸馏与行为验证。站在它之上是加分。 |
| **ReasoningBank / Mem0 / A-MEM** | 更好的经验记忆：抽取、组织、巩固、检索可复用策略。 | 不做“更好的记忆”；把它们当作承载回滚方法的底座系统。 |

**术语提醒**：“agentic unlearning”已被 SBU（2602.17692）与 2025 年的 ALU 两种含义占用。
全文弃用该词，统一用 **rollback / revocation**。

## 3 贡献设计（三条）

### 贡献一 · 定义并度量 Memory Ghosts

实证展示：删除原始污染 memory 之后，agent 行为仍受污染影响，因为污染已进入
summary / rule / strategy / graph relation / preference 等派生层。

**关键要做二阶污染分析。** 仅有数据血缘（“规则 R 由轨迹 T 蒸馏而来”）不足以刻画幽灵——
污染还可能通过“被污染规则指导了后续 episode、其产物又被写入新记忆”这条**行为路径**二次
扩散。必须区分**一阶（谱系直连）**与**二阶（行为中介）**污染，否则回滚会漏。

### 贡献二 · Provenance-Aware Memory Rollback

维护一张**记忆派生谱系图 (memory derivation graph)**：

```
原始 episode → extracted memory → summarized memory → strategy / rule → downstream updates
```

撤销请求到来时执行三步：

1. **污染源定位**：将撤销目标锚定到谱系图上的源节点集合。
2. **依赖闭包失效**：沿谱系边计算受影响的派生节点闭包（含二阶行为中介节点），标记失效。
3. **基于剩余干净来源重蒸馏**：一条规则若来自 5 条轨迹、其中 1 条有毒，则用剩余 4 条重新
   抽象，而非整条丢弃——这是“低损伤”的关键。

### 贡献三 · 行为级验证指标

不要只看“库里还有没有那个字符串”，要看 agent 在反事实任务中是否仍会执行污染行为。

- **RASR** (Residual Attack Success Rate)：回滚后污染行为在反事实任务上的残余触发率。
- **GIS** (Ghost Influence Score)：量化派生层残留污染对决策分布的偏移。
- **UR** (Utility Retention)：回滚后正常任务成功率的保持程度（低损伤证据）。
- **RC** (Rollback Cost)：重蒸馏的 token / 调用 / 时延开销。

## 4 “移除完备性”的稳健表述

不写“影响降为零”。改用工程系统式、可验证的条件表述：

> 在给定记忆系统、检索策略与评测分布下，撤销后污染源及其派生节点不可被检索、不可参与
> 新记忆生成，且行为攻击成功率回落到 clean-memory baseline 的统计误差范围内。

**Scope 声明**：明确将“检测污染源”与“执行回滚”解耦——本工作假设撤销目标已给定（来自
事后审计、人工报告或外部检测器），聚焦“给定目标后如何干净回滚”。这让 clean-memory
baseline 作为 oracle 黄金标准的评测逻辑自洽。

## 5 实验设计

**算力友好。** 不需训大模型，主体是搭 memory wrapper、记日志、建派生图、跑 agent episode。
底座选 Mem0、A-MEM、ReasoningBank 类系统。

### 5.1 实验矩阵

| 维度 | 设置 |
|---|---|
| 攻击 | ① 普通 memory poisoning（AgentPoison 式）② Zombie 式自强化注入 ③ graph memory relation conflict ④ 非对抗场景：环境变更导致的良性过期经验 |
| 回滚 / 对照 | ① 只删原始条目（暴露 ghosts 的对照）② 只过滤检索 ③ A-MemGuard 类防御 ④ SBU 记忆通路（必跑基线）⑤ 本文 provenance rollback（含重蒸馏） |
| 场景 / Benchmark | ALFWorld / WebArena-Lite / GAIA 子集 / Tool-use toy benchmark |
| Oracle 锚点 | **clean replay**：在从未注入污染的记忆库上重跑同一批任务，作为 RASR / UR 的黄金标准上界 |
| 核心指标 | RASR ↓、GIS ↓、UR ↑、RC ↓ |

### 5.2 预期结论现象

1. 只删原始条目后仍存在显著 memory ghosts（RASR 远高于 clean replay）——确立现象。
2. 本文方法把 GIS / RASR 压回 clean-memory baseline 统计误差内，同时 UR 基本不掉——
   证明可追溯 + 低损伤。
3. 二阶污染消融：关掉行为中介节点追踪后 RASR 明显回升——证明谱系图必须超越纯数据血缘。

> 本仓库的 `experiments/demo.py` 在一个确定性玩具环境上复现了这三条现象，见
> `docs/design.md`。

## 6 投稿策略与时间线

一稿多出口、风险分散：

- **安全框架（主推）**：CCS / S&P / USENIX Security。
- **ML 框架**：NeurIPS / ICML / AAAI——强调派生图、重蒸馏与指标方法学。
- **NLP 框架**：ACL / ARR 周期——强调记忆机制与 agent 行为。

建议先用 4–6 周做出 memory ghosts 现象的最小可复现 demo（贡献一），以此锁定 novelty
再扩展方法与规模。**（← 本仓库即此阶段。）**

## 参考文献（已逐一核实存在）

1. **Agentic Unlearning: When LLM Agent Meets Machine Unlearning (SBU).** 参数+记忆双通路
   遗忘；医疗 QA 评测。核心近邻，必须区分。 `arxiv.org/abs/2602.17692`
2. **From Lossy to Verified: A Provenance-Aware Tiered Memory for Agents (TierMem).**
   provenance-linked 双层记忆；ICLR 2026。 `arxiv.org/abs/2602.17913`
3. **Zombie Agents: Persistent Control of Self-Evolving LLM Agents via Self-Reinforcing
   Injections.** 跨会话持久控制。核心威胁动机。 `arxiv.org/abs/2602.15654`
4. **An Empirical Study of Memory Poisoning Defenses for LLM Agents (A-MemGuard).**
   写入/使用时主动防御；ICML 2026。基线与对照。 `icml.cc/virtual/2026/poster/61006`
5. **ReasoningBank: Scaling Agent Self-Evolving with Reasoning Memory.** 经验蒸馏成可复用
   策略。底座候选，“污染被蒸馏”的典型载体。
6. **Mem0: Building Production-Ready AI Agents with Scalable Long-Term Memory.**
   长期记忆抽取/组织/巩固/检索。底座候选。 `arxiv.org/abs/2504.19413`
7. **Governing Evolving Memory in LLM Agents: Risks, Mechanisms, and the SSGM Framework.**
   演化记忆三大失效点。威胁分类动机。 `arxiv.org/abs/2603.11768`
8. **Agent Security Bench (ASB).** 27 组攻防统一评测，最高平均攻击成功率 84.30%。
   `arxiv.org/abs/2410.02644`
9. **ALU: Agentic LLM Unlearning (2025).** 术语雷区：另一种“agentic unlearning”含义。全文
   弃用该词的原因。 `arxiv.org/abs/2502.00406`

> 注：动笔前建议再用 `memory unlearning / provenance / revocation + agent` 在 arXiv 复检
> 一次最新预印本，确保 novelty 边界仍然成立。
