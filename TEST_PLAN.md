# 测试与验证计划 (Test Plan)

为了确保 RQAlpha 量化系统的稳定性、正确性及策略有效性，我们制定了分层测试计划。本计划涵盖单元测试、集成测试、回测验证及持续监控四个维度。

## 1. 测试范围

*   **数据层**: 验证数据获取的完整性、清洗逻辑的正确性及“防前视偏差”机制。
*   **因子层**: 验证指标计算的准确性、Ranking 逻辑的稳定性。
*   **桥接层**: 验证 JSON/Parquet 数据与 RQAlpha 接口的兼容性。
*   **策略层**: 验证调仓逻辑、风控规则及交易成本模型。

## 2. 单元测试 (Unit Tests)

### 2.1 数据层 (`data_fetcher.py`)
*   **Test Case 1**: Tushare 接口失败时，是否正确降级至 AkShare。
*   **Test Case 2**: 财务数据缺失时，是否返回空的 DataFrame 并触发 Partial Mode。
*   **Test Case 3**: 本地缓存机制是否生效（第二次请求不联网）。

### 2.2 因子层 (`analyzer.py`, `ranking_engine.py`)
*   **Test Case 4**: MA/RSI/MACD 指标计算结果与标准库（如 TA-Lib）对比误差是否在允许范围内。
*   **Test Case 5**: 给定标准输入（如股价上涨、财务优秀），Ranking Engine 是否给出预期的 Buy 信号及高分。
*   **Test Case 6**: 触发硬过滤条件（如 ROE 过低），是否正确被 Gate 拦截。

### 2.3 桥接层 (`file_provider.py`)
*   **Test Case 7**: 读取标准 JSON 文件，能否正确解析为 `UniverseSnapshot` 对象。
*   **Test Case 8**: 读取缺失或格式错误的 JSON 文件，是否抛出预期的异常。

## 3. 集成测试 (Integration Tests)

### 3.1 每日流水线 (`daily_top10.py`)
*   **Scenario**: 使用 `pool_sample.csv` 运行每日任务。
*   **Check**:
    *   是否在 `reports/YYYYMMDD/` 生成了 `top10.json` 和 `ranking_full.csv`。
    *   输出的 JSON 字段是否完整（含 `action`, `target_weight`, `risk_flags`）。
    *   Top10 权重之和是否接近 1.0 (考虑 cash buffer)。

### 3.2 策略回测 (`rqalpha run`)
*   **Scenario**: 使用生成的历史信号文件运行 RQAlpha 回测。
*   **Check**:
    *   策略能否正常加载 `file_provider` 并读取数据。
    *   月度调仓日是否触发了 `rebalance` 逻辑。
    *   交易记录中是否有买入/卖出操作。
    *   **关键验证**: 检查是否出现了停牌股交易（应被过滤）或涨跌停强行成交（应有滑点或拒绝）。

## 4. 回测验证与对照组 (Backtest Validation)

### 4.1 敏感性测试 (Sensitivity Analysis)
*   **参数对照**:
    *   **Group A (基准)**: Top 10, 月度调仓, 佣金 0.03%。
    *   **Group B (高频)**: Top 10, 周度调仓。
    *   **Group C (宽松)**: Top 20, 月度调仓。
*   **目标**: 观察收益率与回撤的变化趋势，验证策略并非参数过拟合。

### 4.2 交易成本压力测试
*   **设置**: 将滑点从 0.1% 提高到 0.5%，将佣金提高到 0.1%。
*   **目标**: 验证策略在恶劣市场环境下的生存能力（净值是否大幅跳水）。

### 4.3 信号稳定性分析
*   **指标**:
    *   **Turnover (换手率)**: 每次调仓平均换手比例。
    *   **Stability**: Top 10 名单的平均留存率（本期 Top10 有多少是上期的）。
    *   **Coverage**: 策略选出的股票是否集中在特定行业（如全白酒），验证分散性。

## 5. 持续监控 (Incremental Monitoring)

*   **每日巡检**:
    *   检查 `daily_top10.py` 日志，统计 Warning/Error 数量。
    *   校验生成的 `top10.json` 中 `tradable=True` 的比例。
*   **告警规则**:
    *   若 Top10 中有效股票少于 5 只 -> 告警（可能数据源异常）。
    *   若 连续 3 天 Top10 名单完全一致 -> 告警（可能数据未更新）。

## 6. 执行计划

1.  **编写单元测试脚本**: 在 `tests/` 目录下创建 `test_data_fetcher.py`, `test_analyzer.py`。
2.  **构建 Mock 数据**: 为测试提供固定的行情与财务数据文件，确保测试结果可复现。
3.  **CI/CD 集成**: 将测试加入 GitHub Actions 或本地 Pre-commit Hook，确保每次代码提交前通过基础测试。
