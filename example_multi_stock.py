#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
示例2：多股票对比分析
演示如何对比分析多只股票的表现
"""
import pandas as pd
import config
from data_fetcher import StockDataFetcher
from analyzer import TechnicalAnalyzer, StatisticAnalyzer
from visualizer import StockVisualizer

def analyze_multiple_stocks(stock_codes, start_date, end_date):
    """
    分析多只股票并对比
    
    Args:
        stock_codes: 股票代码列表
        start_date: 开始日期
        end_date: 结束日期
    """
    print(f"开始对比分析 {len(stock_codes)} 只股票")
    print(f"时间范围: {start_date} - {end_date}")
    print("=" * 50)
    
    fetcher = StockDataFetcher(config.TUSHARE_TOKEN)
    
    all_data = {}
    all_returns = pd.DataFrame()
    performance_summary = []
    
    for ts_code in stock_codes:
        print(f"\n正在处理: {ts_code}...")
        
        # 获取数据
        df = fetcher.get_daily_data(ts_code, start_date, end_date)
        
        if df.empty:
            print(f"警告: {ts_code} 无数据，跳过")
            continue
        
        # 计算指标
        df = TechnicalAnalyzer.calculate_all_indicators(df)
        df = StatisticAnalyzer.calculate_returns(df)
        
        all_data[ts_code] = df
        
        # 记录收益率
        returns_series = df.set_index('trade_date')['daily_return']
        all_returns[ts_code] = returns_series
        
        # 计算性能指标
        metrics = StatisticAnalyzer.calculate_performance_metrics(df)
        metrics['股票代码'] = ts_code
        performance_summary.append(metrics)
    
    # 显示性能对比表
    print("\n" + "=" * 50)
    print("性能对比汇总:")
    print("=" * 50)
    
    performance_df = pd.DataFrame(performance_summary)
    performance_df = performance_df.set_index('股票代码')
    print(performance_df.round(2))
    
    # 绘制相关性热力图
    if len(all_returns.columns) > 1:
        print("\n绘制收益率相关性热力图...")
        StockVisualizer.plot_correlation_heatmap(
            all_returns, 
            title='多股票收益率相关性'
        )
    
    return all_data, performance_df


if __name__ == '__main__':
    # 分析几只知名股票
    stock_list = [
        '600519.SH',  # 贵州茅台
        '000001.SZ',  # 平安银行
        '000858.SZ',  # 五粮液
        '002594.SZ',  # 比亚迪
        '300750.SZ',  # 宁德时代
    ]
    
    all_data, performance = analyze_multiple_stocks(
        stock_list, 
        config.START_DATE, 
        config.END_DATE
    )
    
    print("\n分析完成!")
