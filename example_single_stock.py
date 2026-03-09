#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
示例1：单股票技术分析
演示如何获取单只股票数据并进行技术分析
"""
import config
from data_fetcher import StockDataFetcher
from analyzer import TechnicalAnalyzer, StatisticAnalyzer
from visualizer import StockVisualizer

def analyze_single_stock(ts_code, start_date, end_date):
    """
    分析单只股票
    
    Args:
        ts_code: 股票代码（如 '600519.SH'）
        start_date: 开始日期（YYYYMMDD）
        end_date: 结束日期（YYYYMMDD）
    """
    print(f"开始分析股票: {ts_code}")
    print(f"时间范围: {start_date} - {end_date}")
    print("=" * 50)
    
    # 1. 初始化数据获取器
    fetcher = StockDataFetcher(config.TUSHARE_TOKEN)
    
    # 2. 获取日线数据
    print("\n1. 获取日线数据...")
    df = fetcher.get_daily_data(ts_code, start_date, end_date)
    print(f"获取到 {len(df)} 条数据")
    
    # 3. 计算技术指标
    print("\n2. 计算技术指标...")
    df = TechnicalAnalyzer.calculate_all_indicators(df)
    
    # 4. 计算收益率
    print("3. 计算收益率...")
    df = StatisticAnalyzer.calculate_returns(df)
    df = StatisticAnalyzer.calculate_volatility(df)
    
    # 5. 显示最新数据
    print("\n4. 最新数据预览:")
    print(df[['trade_date', 'open', 'high', 'low', 'close', 'vol', 
              'MA5', 'MA20', 'RSI', 'MACD']].tail())
    
    # 6. 计算并显示性能指标
    print("\n5. 性能指标:")
    metrics = StatisticAnalyzer.calculate_performance_metrics(df)
    for key, value in metrics.items():
        print(f"  {key}: {value:.2f}%")
    
    # 7. 可视化
    print("\n6. 生成可视化图表...")
    visualizer = StockVisualizer()
    
    # 价格与移动平均线
    visualizer.plot_price_with_ma(df, title=f'{ts_code} 价格与移动平均线')
    
    # 成交量
    visualizer.plot_volume(df, title=f'{ts_code} 成交量')
    
    # 技术指标
    visualizer.plot_technical_indicators(df, title=f'{ts_code} 技术指标')
    
    # 收益率分布
    visualizer.plot_returns_distribution(df, title=f'{ts_code} 收益率分析')
    
    print("\n分析完成!")
    return df


if __name__ == '__main__':
    # 分析贵州茅台（600519.SH）
    stock_code = config.DEFAULT_STOCK_CODE
    df = analyze_single_stock(stock_code, config.START_DATE, config.END_DATE)
