from data_fetcher import StockDataFetcher
import config
import pandas as pd

# 初始化 Fetcher
fetcher = StockDataFetcher(config.TUSHARE_TOKEN)

# 强制使用 Fallback (或者通过代码 600036.SH 触发，如果 token 权限不够)
print("测试获取 600036.SH 财务数据...")
df = fetcher.get_fina_indicator("600036.SH")

if not df.empty:
    print("成功获取数据 (前5行):")
    print(df[['end_date', 'roe', 'grossprofit_margin', 'debt_to_assets', 'netprofit_yoy']].head())
else:
    print("获取失败，返回为空")
