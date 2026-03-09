# 股票数据分析项目

基于 Tushare 的股票市场数据分析工具包。支持技术分析、基本面筛选和长期持有策略。

---

## 快速导航

| 功能 | 模块 | 说明 |
|------|------|------|
| 🔍 全市场筛选 | `long_term_filter.py` | 从全A股筛选优质股票 |
| 📊 基本面分析 | `long_term_analyzer.py` | 长期持有基本面评分(5-10年) |
| 🏆 排序引擎 | `ranking_engine.py` | 支持原始/长期两种模式 |
| 💼 持仓跟踪 | `position_tracker.py` | 记录和管理长期持仓 |
| 📅 年度检视 | `annual_review.py` | 检视基本面变化 |
| 📈 长期买入池 | `long_term_pool.py` | 每日生成Top10长期买入池 |
| 🎯 风险评估 | `risk_assessor.py` | 评估持仓风险并预警 |
| 🔁 备份管理 | `backup_manager.py` | 数据库备份与恢复 |
| 📊 对比分析 | `comparison_analyzer.py` | 与指数/同类对比 |
| 📝 日志分析 | `log_analyzer.py` | 分析历史决策准确率 |
| 🔄 批量更新 | `batch_updater.py` | 批量更新数据/缓存 |
| ⚡ 性能优化 | `performance_optimizer.py` | 多线程/缓存优化 |

---

## 项目结构

```
.
├── config.py              # 原始配置
├── config_extended.py      # 长期持有配置（新增）
├── data_fetcher.py        # 数据获取模块
├── analyzer.py            # 技术分析模块
├── visualizer.py          # 可视化模块
├── long_term_filter.py    # 全市场筛选（新增）
├── long_term_analyzer.py  # 长期基本面分析（新增）
├── position_tracker.py    # 持仓跟踪（新增）
├── annual_review.py       # 年度检视（新增）
├── long_term_pool.py      # 长期买入池主程序（新增）
├── risk_assessor.py       # 风险评估（新增）
├── backup_manager.py      # 备份管理（新增）
├── comparison_analyzer.py # 对比分析（新增）
├── log_analyzer.py       # 日志分析（新增）
├── batch_updater.py      # 批量更新工具（新增）
├── performance_optimizer.py # 性能优化（新增）
├── db_init.py            # 数据库初始化（新增）
├── backtest_long_term.py # 长期策略回测（新增）
├── dashboard/             # Streamlit 看板
│   └── app.py           # 支持长期买入池页面（已扩展）
├── reports/               # 分析报告输出
│   ├── long_term/        # 长期买入池报告（新增）
│   └── YYYYMMDD/
├── tests/                 # 单元测试（新增）
│   ├── test_long_term_filter.py
│   ├── test_long_term_analyzer.py
│   └── test_integration.py
├── example_single_stock.py    # 单股票分析示例
├── example_multi_stock.py     # 多股票对比示例
├── requirements.txt       # 依赖文件
└── README.md             # 使用说明
```

---

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 Tushare Token

编辑 `config.py`，将你的 Tushare token 填入：

```python
TUSHARE_TOKEN = "你的token_here"
```

### 3. 初始化数据库

```bash
python db_init.py --init
```

### 4. 运行长期买入池生成

**生成今日Top10长期买入池:**
```bash
python3 long_term_pool.py
```

**指定日期和输出数量:**
```bash
python3 long_term_pool.py --date 20241231 --top 5 --email
```

### 5. 启动看板

```bash
streamlit run dashboard/app.py
```

在"3. 长期持有买入池"页面可以查看：
- 今日Top10股票
- 持仓状态
- 风险评估
- 年度检视记录

---

## 长期持有买入池系统

### 系统特点

- **持有周期**: 5-10年超长持有
- **筛选规模**: 每天从全A股筛选10只
- **评分权重**: 基本面60% + 技术15% + 估值25%
- **排除规则**: 自动排除ST股、科创板、北交所

### 核心参数配置

在 `config_extended.py` 中可配置：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| POOL_SIZE | 10 | 买入池规模 |
| HOLDING_PERIOD_YEARS | (5, 10) | 持有周期 |
| FILTER_RULES | 见配置 | 排除规则 |
| LONG_TERM_WEIGHTS | 见配置 | 长期模式权重 |

### 使用流程

```python
# 1. 生成长期买入池
python3 long_term_pool.py

# 2. 持仓跟踪
python3 position_tracker.py

# 3. 年度检视
python3 annual_review.py --scheduled

# 4. 风险评估
python3 risk_assessor.py --assess
```

---

## 功能模块

### 1. 数据获取 (data_fetcher.py)

- `get_daily_data()` - 获取日线行情
- `get_stock_basic()` - 获取股票基础信息
- `get_index_daily()` - 获取指数数据
- `get_fina_indicator()` - 获取财务指标
- `get_trade_calendar()` - 获取交易日历

**特性**: 双源支持（Tushare + AkShare自动降级）、本地缓存

### 2. 技术分析 (analyzer.py)

**技术指标**:
- MA - 移动平均线
- RSI - 相对强弱指数
- MACD - 指数平滑异同移动平均线
- Bollinger Bands - 布林带
- KDJ - 随机指标

**统计分析**:
- 收益率计算
- 波动率计算
- 夏普比率
- 最大回撤
- 胜率统计

### 3. 可视化 (visualizer.py)

- `plot_price_with_ma()` - 价格与移动平均线
- `plot_volume()` - 成交量图
- `plot_technical_indicators()` - 技术指标图
- `plot_returns_distribution()` - 收益率分布
- `plot_correlation_heatmap()` - 相关性热力图

---

## 配置文件说明

```python
# Tushare API Token
TUSHARE_TOKEN = "你的token_here"

# 数据存储路径
DATA_DIR = "./data"
CACHE_DIR = "./cache"

# 默认股票代码（示例：贵州茅台）
DEFAULT_STOCK_CODE = "600519.SH"

# 分析时间范围
START_DATE = "20200101"
END_DATE = "20241231"

# 技术指标参数
MA_PERIODS = [5, 10, 20, 30, 60, 120]  # 移动平均线周期
RSI_PERIOD = 14
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9
```

---

## 股票代码格式

Tushare 使用带后缀的股票代码格式：
- 上交所股票：代码.SH（如 600519.SH）
- 深交所股票：代码.SZ（如 000001.SZ）
- 创业板股票：代码.SZ（如 300750.SZ）

---

## 注意事项

1. **API 限制**: Tushare 免费版有访问频率限制，建议添加适当的延迟
2. **数据缓存**: 数据会自动缓存到 `./cache` 目录，避免重复请求
3. **网络连接**: 确保网络可以访问 Tushare 服务器
4. **风险提示**: 本系统输出结果仅基于历史数据和预设的量化规则生成，**不构成任何投资建议**

---

## 扩展开发

可以基于此项目开发：
- 选股策略回测
- 多因子模型
- 机器学习预测
- 自动化交易信号
- 财报分析工具

---

## 技术支持

- Tushare 官网：https://tushare.pro
- Tushare 文档：https://tushare.pro/document/2
