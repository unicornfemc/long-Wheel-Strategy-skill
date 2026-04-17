# 长期期权滚轮策略 · Cross-Market Wheel Strategy

> 卖波动率，收权利金，循环不止。

## What is This?

独立技能包：从零构建跨市场ETF期权标的筛选与Wheel Strategy执行框架。

基于 Alex 的「道·法·术·势·器」投资体系（母Skill：alexma-invest v2.1），专注于期权滚轮策略的标的筛选与执行建议。整合美股/港股/A股三市场实时数据，自动筛选Top 5最优标的，输出完整分析报告。

---

## Features | 功能

### 核心能力

- **三市场并行扫描**：美股（中概ETF）+ 港股 + A股，同时获取关键数据
- **量化评分模型**：四维加权（IV 40% + 流动性 20% + 权利金率 25% + 标的质地 15%）
- **五步标的筛选漏斗**：宽基ETF → 期权流动性 → 无过度杠杆 → IV≥25% → 权利金率≥8%
- **Top 5 标的报告**：排名 + 仓位配置 + 入场时机判断
- **诚实数据原则**：搜不到的数据如实标注，不编造

### 支持市场

| 市场 | 代表标的 | 期权可用性 | Wheel可行性 |
|------|---------|-----------|-----------|
| 美股 | KWEB、MCHI、ASHR、FXI | ✅ ETF期权成熟 | ⭐⭐⭐⭐⭐ 最佳 |
| A股 | 510300、510050、510500 | ⚠️ 需50万准入 | ⭐⭐⭐ 门槛高但可行 |
| 港股 | 盈富基金（02800）| ❌ 无ETF期权 | ❌ 排除，窝轮不可替代 |

### 当前最优标的（2026-04-17）

| 排名 | 标的 | 市场 | IV | 年化权利金率 | 综合评分 |
|------|------|------|-----|------------|---------|
| 🥇 | KWEB（中概互联网）| 美股 | 38% | 18.5% | 87分 |
| 🥈 | MCHI（MSCI中国）| 美股 | 30% | 16.8% | 78分 |
| 🥉 | 510300（沪深300ETF）| A股 | 22% | 15.2% | 62分 |
| 4 | 恒生科技ETF（A股通）| 港股 | 35% | 15-22% | — |
| 5 | 510050（上证50ETF）| A股 | 18-22% | 12-20% | — |

> ⚠️ 数据截至2026-04-17，均为估算值。实盘操作前请以券商软件实时行情为准。

---

## Usage | 使用方式

### 触发关键词

```
滚轮策略 / Wheel Strategy / 卖出现金担保看跌期权 / Covered Call循环
期权权利金 / ETF期权筛选 / Triple Income / KWEB / MCHI / 510300
```

### 调用方式

在OpenClaw中直接描述需求，例如：
- "帮我筛选适合滚轮策略的ETF标的"
- "搜索中概股ETF的当前IV和权利金"
- "分析A股510300ETF的Wheel Strategy可行性"
- "当前最值得建仓的Wheel标的是哪几个？"

---

## Framework | 框架结构

### 标准化工作流

```
Step 1: 三市场并行扫描（美股/港股/A股）
Step 2: 量化计算（四维评分模型）
Step 3: 五步漏斗筛选
Step 4: 输出Top 5报告 + 仓位配置建议
```

### 三阶段执行参数

| 阶段 | 操作 | 核心参数 |
|------|------|---------|
| 阶段一 | Cash-Secured Put | 行权价=现价×0.70~0.80，到期6-12月，保证金≤65% |
| 阶段二 | Covered Call | 行权价=成本×1.10~1.20，持续收取权利金 |
| 阶段三 | 循环判定 | 作废→开新Put；行权→持有→卖Call；指派→卖股→回到阶段一 |

### 两个核心边界

1. **清零风险** → 只选宽基ETF（成分股≥50家），不选个股，不选3x杠杆ETF
2. **弹性不足** → IV < 25% 的标的直接排除，不适合执行Wheel

---

## File Structure | 目录结构

```
long-Wheel-Strategy-skill/
├── SKILL.md                        # 核心技能文件 / Core skill file
├── README.md                       # 中英双语说明文档 / Bilingual documentation
├── market_data.json                # 市场数据快照（含期权链示例）/ Market data snapshot (incl. option chain samples)
├── calculate_wheel_metrics.py      # 权利金估算与评分计算工具 / Premium estimation & scoring calculator
├── test-prompts.json               # 测试用例集 / Test prompt set
└── references/                     # 调研参考资料 / Research reference materials
    ├── 01-us-market.md            # 美股市场数据 / US Market data
    ├── 02-hk-market.md            # 港股市场数据 / HK Market data
    ├── 03-cn-market.md            # A股市场数据 / CN Market data
    ├── 04-quant-indicators.md     # 量化指标计算 / Quantitative indicators
    └── 05-final-report.md         # 综合分析报告 / Final analysis report
```

---

## Data Honesty | 数据诚实

| 数据类型 | 处理方式 |
|---------|---------|
| 实时IV | ⚠️ 估算值（非精确数据） |
| 实时权利金 | ⚠️ 基于IV的理论估算 |
| 精确价格 | ✅ 以搜索到的最新数据为准 |
| 无法获取的数据 | 标注「无法获取，需实时验证」 |

> 推荐数据源：IBKR / TD Ameritrade / 富途牛牛 / thinkorswim

---

## 与母Skill的关系

```
alexma-invest（道·法·术·势·器框架，v2.1）
    └── 器层 → 滚轮策略（Wheel Strategy）
              └── 长期期权滚轮策略-skill（本Skill）
```

母Skill负责投资框架与思想体系，本Skill专注于Wheel Strategy的标的筛选与执行落地。

---

## Author & License

- **Author**：Alex
- **Skill Version**：v1.0
- **Market Data Date**：2026-04-17
- **母Skill**：alexma-invest v2.1

*本技能包内容仅供参考，不构成投资建议。所有数据均为估算值，实盘操作请以券商软件实时行情为准。*
