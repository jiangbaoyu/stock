# 每日股票池 Top10 排序系统使用说明

本项目基于现有量化框架，实现了一个自动化的股票池评分与排序系统。它能够综合基本面、技术趋势、估值位置及风险因素，为每日精选股票池提供量化建议。

## 🌟 核心特性

*   **双源数据保障**：Tushare Pro 为主，自动降级至 AkShare，基本面缺失自动进入 Partial 模式。
*   **多维量化评分**：
    *   基本面 (40%)：ROE、毛利率、负债率、增长性。
    *   趋势 (30%)：均线排列、MACD 动能。
    *   位置 (30%)：乖离率、RSI 区间。
    *   风险惩罚：最大回撤过大扣分。
*   **可解释性强**：每只股票均输出具体的 Buy/Sell/Hold 理由及分项得分。

## 📂 文件结构

新增/修改的核心文件：
*   `daily_top10.py`: **主入口脚本**，负责流程调度。
*   `pool_provider.py`: 负责读取和清洗股票池文件 (CSV/JSON)。
*   `fundamental_filter.py`: 处理财务数据获取、硬过滤及基本面打分。
*   `ranking_engine.py`: 核心打分引擎，计算总分并生成操作建议。
*   `config.py`: 新增了排序权重、阈值配置。
*   `data_fetcher.py`: 增强了财务数据获取的健壮性。

## 🚀 快速开始

### 1. 准备股票池文件

创建一个文件（例如 `my_pool.csv` 或 `my_pool.json`），放入您关注的股票代码。

**CSV 格式示例 (`my_pool.csv`)**:
```csv
ts_code
600519.SH
300750.SZ
000001.SZ
601318.SH
```

**JSON 格式示例 (`my_pool.json`)**:
```json
{
  "stocks": [
    "600519.SH",
    "300750.SZ",
    "000001.SZ",
    "601318.SH"
  ]
}
```

### 2. 运行排序系统

在终端中执行以下命令：

```bash
# 基础用法 (默认分析今天，输出 Top 10)
python3 daily_top10.py --pool my_pool.csv

# 指定日期和输出数量
python3 daily_top10.py --pool my_pool.csv --date 20241231 --top 5

# JSON 格式输入
python3 daily_top10.py --pool my_pool.json
```

### 3. 查看结果

运行完成后，系统会在 `reports/YYYYMMDD/` 目录下生成以下文件：

*   `top10.csv`: 评分最高的前 10 只股票（精简版）。
*   `ranking_full.csv`: 所有股票的详细评分数据。
*   `top10.json` / `ranking_full.json`: 对应的 JSON 格式数据。

**输出字段说明**:
*   `total_score`: 总分 (0-100)。
*   `action`: 建议操作 (BUY/HOLD/REDUCE/SELL)。
*   `target_weight`: 建议参考仓位。
*   `reasons`: 推荐或操作理由（如“上升趋势回踩均线”、“ROE表现优异”）。
*   `fundamental_score` 等: 分项得分。

## 📊 可视化看板

本项目提供了一个基于 Streamlit 的可视化看板，用于监控每日信号和回测结果。

### 安装依赖
```bash
pip install streamlit plotly
```

### 启动看板
```bash
streamlit run dashboard/app.py
```

启动后，浏览器会自动打开 `http://localhost:8501`，您可以看到：
1.  **每日选股信号**: 查看指定日期的 Top10 股票、评分详情及操作建议。
2.  **回测表现**: 如果您运行了 RQAlpha 回测，这里会展示净值曲线、最大回撤等核心指标。

## ⚠️ 风险提示

本系统输出结果仅基于历史数据和预设的量化规则生成，**不构成任何投资建议**。股市有风险，入市需谨慎。
