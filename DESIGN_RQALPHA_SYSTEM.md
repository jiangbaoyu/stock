# RQAlpha 核心量化操作系统设计方案

## 1. 系统概述

本方案旨在构建一个以 **RQAlpha** 为策略内核、**Tushare/AkShare** 为数据基座的可持续迭代量化系统。该系统不仅仅是一个回测工具，而是一个集“选股研究、策略回测、模拟交易、信号预埋”为一体的**股市操作系统**。

### 核心原则
*   **统一性**：统一的数据接口、因子定义、评估体系。
*   **开放性**：不依赖黑盒数据，数据源完全可控（Tushare/AkShare）。
*   **可量化**：所有选股逻辑转化为可回测的因子。
*   **闭环运行**：支持每日自动增量运行，产出交易信号。

---

## 2. 总体架构设计

系统采用 **分层解耦** 架构，将研究（Research）与策略执行（Execution）分离。

```mermaid
graph TD
    subgraph "Data Layer (数据基座)"
        A[Tushare/AkShare] -->|Fetcher| B[本地缓存 (Pickle/CSV)]
        B -->|Cleaning| C[Feature Store (清洗后的因子库)]
    end

    subgraph "Factor Layer (因子工厂)"
        C -->|Analyzer| D[技术指标 (MA/RSI/MACD)]
        C -->|Fundamental| E[基本面指标 (ROE/增长率/负债)]
        D & E -->|Ranking Engine| F[每日 Top10 股票池]
    end

    subgraph "Strategy Layer (RQAlpha 内核)"
        F -->|Input| G[RQAlpha 策略引擎]
        G -->|Mod: sys_accounts| H[账户/持仓管理]
        G -->|Mod: sys_risk| I[事前风控]
        G -->|Mod: sys_simulation| J[撮合回测]
        G -->|Mod: sys_analyser| K[交易记录/净值曲线]
    end

    subgraph "App Layer (应用层)"
        K -->|Output| L[可视化看板 (Web/GUI)]
        F -->|Output| M[每日信号报告]
        L & M --> N[交易决策]
    end
```

### 2.2 增强设计原则 (V2)

1.  **数据正确性 (Point-in-Time Correctness)**:
    *   **防前视偏差**：Feature Store 记录 `publish_date` (财报披露日) 和 `asof_date` (数据生效日)。回测时严格仅使用 `publish_date <= current_date` 的数据。
    *   **复权与分红**：研究层因子计算统一使用 **后复权** (Adq) 价格以保持趋势连续性；RQAlpha 回测层使用 **不复权** 价格 + 自动分红再投资 (Dividend Reinvestment) 以模拟真实账户权益。

2.  **信号可执行性 (Actionability)**:
    *   `top10.json` 扩展字段：增加 `tradable` (是否停牌/涨跌停), `risk_flags` (ST/退市预警), `fallback_action` (不可交易时的替代方案)。
    *   避免“纸面富贵”：在回测中模拟流动性冲击和成交失败。

3.  **回测逼真度 (Realism)**:
    *   **基线成本模型**：配置标准的手续费 (0.03%)、印花税 (0.1%)、滑点 (0.1%)。
    *   **对照组**：设置乐观/保守两套参数进行敏感性测试。

4.  **长期投资再平衡 (Long-term Rebalancing)**:
    *   **换仓抑制**：引入 `buffer_zone` (缓冲带)，例如 Top 10 策略，只有当持仓跌出 Top 15 时才卖出，避免频繁换手。
    *   **再平衡阈值**：仅当实际权重偏离目标权重超过 `threshold` (e.g. 20%) 时才触发调仓。

5.  **评估体系增强 (Robustness)**:
    *   新增 **稳定性指标**：Top10 入选次数、平均在榜周期、换手率。
    *   **分层归因**：分解收益来源（基本面因子贡献 vs 市场Beta贡献）。

6.  **实验可复现性 (Reproducibility)**:
    *   每次实验自动快照：代码版本 (Git Hash)、配置参数、数据版本。
    *   输出归档至 `experiments/exp_YYYYMMDD_HHMM_<tag>/`。

7.  **增量监控 (Incremental Monitoring)**:
    *   每日作业状态检查：数据新鲜度、Top10 完整性、权重和校验。
    *   异常告警机制 (Log/Email/IM)。

---

## 3. 工程目录结构 (V2)

建议将工程拆分为两个协同的子系统：`core_research` (因子挖掘) 和 `rqalpha_strategies` (策略托管)。

```text
stock_system/
├── core_research/                 # [核心研究层] 数据与因子
│   ├── data/                      # 原始数据缓存
│   ├── config.py                  # 全局配置
│   ├── data_fetcher.py            # 双源数据获取
│   ├── analyzer.py                # 技术/统计分析库
│   ├── fundamental_filter.py      # 基本面筛选
│   ├── ranking_engine.py          # 打分排序引擎
│   ├── pool_provider.py           # 股票池管理
│   ├── daily_top10.py             # 每日调度脚本 (产出 Top10)
│   └── reports/                   # 产出物 (artifacts)
│       └── YYYYMMDD/
│           ├── ranking_full.csv   # 全量排名
│           └── top10.json         # 策略输入信号
│
├── rqalpha_strategies/            # [策略执行层] RQAlpha 托管
│   ├── configs/                   # 回测配置文件
│   │   └── long_top10_monthly.yml
│   ├── strategies/                # 具体策略代码
│   │   └── long_top10_monthly.py  # 核心策略：读取 Top10 并调仓
│   ├── data_bridge/               # 数据桥接
│   │   ├── interfaces.py          # 接口定义
│   │   └── file_provider.py       # 读取 core_research 的产出
│   └── reports/                   # 回测结果 (pickle/csv/plot)
│
├── dashboard/                     # [可视化层] (后期建设)
│   └── app.py                     # Streamlit/Web 前端
│
└── requirements.txt
```

---

## 4. 关键模块设计

### 4.1 数据桥接 (Data Bridge)

为了保持开放性，不强制依赖 RQAlpha 的 Bundle（虽推荐使用以获得更快的速度），初期采用 **External Data Injection** 模式。

*   **行情数据**：建议使用 RQAlpha 的标准 Bundle（每日更新），或者通过 `UserFuncDataSource` 动态加载 CSV。
*   **信号数据**：策略通过 `data_bridge.file_provider.FileUniverseProvider` 读取 `core_research/reports/{date}/top10.json`，获取当日目标持仓。

### 4.2 策略逻辑 (long_top10_monthly.py)

这是一个通用的 **Rank-Based Rebalance** 策略模板：

```python
def init(context):
    # 初始化数据提供者
    context.provider = FileUniverseProvider(artifacts_root)
    # 月度调仓
    scheduler.run_monthly(rebalance, tradingday=1)

def rebalance(context, bar_dict):
    # 1. 获取当期目标持仓
    snapshot = context.provider.get_snapshot(context.now.date())
    
    # 2. 更新关注池
    update_universe(snapshot.universe)
    
    # 3. 执行调仓
    for target in snapshot.targets:
        order_target_percent(target.order_book_id, target.weight)
```

### 4.3 因子迭代与评估

*   **因子库化**：将 `analyzer.py` 中的指标计算解耦，形成独立的因子库。
*   **评估体系**：利用 RQAlpha 的 `sys_analyser` 输出的 `result.pkl`，分析：
    *   Alpha/Beta 收益
    *   最大回撤 (Max Drawdown)
    *   信息比率 (Information Ratio)
    *   换手率 (Turnover)

---

## 5. 实施路线图 (Roadmap)

### Phase 1: 最小闭环 (1-2周)
*   **目标**：打通 `core_research` -> `rqalpha` 的数据流。
*   **任务**：
    1.  [已完成] 完善 `daily_top10.py`，使其能生成 Top10 信号文件。
    2.  [已完成] 搭建 RQAlpha 策略工程骨架 (`strategies`, `configs`, `data_bridge`)。
    3.  [进行中] 验证回测结果的合理性。

### Phase 2: 实验与优化 (2-4周)
*   **目标**：通过回测优化选股参数。
*   **任务**：
    1.  引入参数网格搜索（如 MA 周期、基本面权重）。
    2.  对比不同调仓频率（周度 vs 月度）的收益表现。
    3.  建立 `experiments/` 目录，归档每次实验的配置与结果。

### Phase 3: 系统化与展示 (1-2个月)
*   **目标**：构建“操作系统”体验。
*   **任务**：
    1.  实现每日自动增量运行脚本（Crontab）。
    2.  开发简易 Web 看板 (Streamlit)，展示今日 Top10、持仓建议及历史净值曲线。
    3.  集成 RQAlpha 的增量回测模式，每日更新实盘模拟净值。

### Phase 4: 实盘预埋 (远期)
*   **目标**：接入实盘交易。
*   **任务**：
    1.  接入券商 API 或模拟交易接口。
    2.  完善异常监控与报警机制。

---

## 6. 总结

本方案的核心价值在于 **“分离”与“连接”**：
*   **分离**：将复杂的选股逻辑剥离在 RQAlpha 之外，使用 Python 原生生态进行灵活研究。
*   **连接**：通过标准化的 JSON/Parquet 接口，将选股结果注入 RQAlpha，利用其专业的交易内核进行验证与执行。

这将助您构建一个既具备专业量化回测能力，又拥有无限策略扩展空间的**个人量化操作系统**。
