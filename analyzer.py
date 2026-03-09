#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票数据分析模块 - 技术指标计算
"""
import pandas as pd
import numpy as np

class TechnicalAnalyzer:
    """技术分析器"""
    
    @staticmethod
    def calculate_ma(df, periods=[5, 10, 20, 30, 60]):
        """
        计算移动平均线
        
        Args:
            df: 包含 'close' 列的 DataFrame
            periods: 周期列表
            
        Returns:
            DataFrame: 添加了 MA 列的 DataFrame
        """
        for period in periods:
            df[f'MA{period}'] = df['close'].rolling(window=period).mean()
        return df
    
    @staticmethod
    def calculate_rsi(df, period=14):
        """
        计算 RSI 指标
        
        Args:
            df: 包含 'close' 列的 DataFrame
            period: RSI 周期
            
        Returns:
            DataFrame: 添加了 RSI 列的 DataFrame
        """
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        df['RSI'] = 100 - (100 / (1 + rs))
        return df
    
    @staticmethod
    def calculate_macd(df, fast=12, slow=26, signal=9):
        """
        计算 MACD 指标
        
        Args:
            df: 包含 'close' 列的 DataFrame
            fast: 快线周期
            slow: 慢线周期
            signal: 信号线周期
            
        Returns:
            DataFrame: 添加了 MACD 列的 DataFrame
        """
        exp1 = df['close'].ewm(span=fast, adjust=False).mean()
        exp2 = df['close'].ewm(span=slow, adjust=False).mean()
        df['MACD'] = exp1 - exp2
        df['MACD_Signal'] = df['MACD'].ewm(span=signal, adjust=False).mean()
        df['MACD_Hist'] = df['MACD'] - df['MACD_Signal']
        return df
    
    @staticmethod
    def calculate_bollinger_bands(df, period=20, std_dev=2):
        """
        计算布林带
        
        Args:
            df: 包含 'close' 列的 DataFrame
            period: 周期
            std_dev: 标准差倍数
            
        Returns:
            DataFrame: 添加了布林带列的 DataFrame
        """
        df['BB_Middle'] = df['close'].rolling(window=period).mean()
        bb_std = df['close'].rolling(window=period).std()
        df['BB_Upper'] = df['BB_Middle'] + (bb_std * std_dev)
        df['BB_Lower'] = df['BB_Middle'] - (bb_std * std_dev)
        return df
    
    @staticmethod
    def calculate_kdj(df, n=9, m1=3, m2=3):
        """
        计算 KDJ 指标
        
        Args:
            df: 包含 'high', 'low', 'close' 列的 DataFrame
            n: RSV 计算周期
            m1: K 值平滑周期
            m2: D 值平滑周期
            
        Returns:
            DataFrame: 添加了 KDJ 列的 DataFrame
        """
        low_list = df['low'].rolling(window=n, min_periods=n).min()
        high_list = df['high'].rolling(window=n, min_periods=n).max()
        rsv = (df['close'] - low_list) / (high_list - low_list) * 100
        
        df['K'] = rsv.ewm(com=m1-1, adjust=False).mean()
        df['D'] = df['K'].ewm(com=m2-1, adjust=False).mean()
        df['J'] = 3 * df['K'] - 2 * df['D']
        return df
    
    @staticmethod
    def calculate_all_indicators(df):
        """
        计算所有技术指标
        
        Args:
            df: 股票数据 DataFrame
            
        Returns:
            DataFrame: 包含所有技术指标的 DataFrame
        """
        df = df.copy()
        df = TechnicalAnalyzer.calculate_ma(df)
        df = TechnicalAnalyzer.calculate_rsi(df)
        df = TechnicalAnalyzer.calculate_macd(df)
        df = TechnicalAnalyzer.calculate_bollinger_bands(df)
        df = TechnicalAnalyzer.calculate_kdj(df)
        return df


class StatisticAnalyzer:
    """统计分析器"""
    
    @staticmethod
    def calculate_returns(df):
        """
        计算收益率
        
        Args:
            df: 包含 'close' 列的 DataFrame
            
        Returns:
            DataFrame: 添加了收益率列的 DataFrame
        """
        df['daily_return'] = df['close'].pct_change()
        df['cumulative_return'] = (1 + df['daily_return']).cumprod() - 1
        return df
    
    @staticmethod
    def calculate_volatility(df, window=20):
        """
        计算波动率
        
        Args:
            df: 包含 'daily_return' 列的 DataFrame
            window: 计算窗口
            
        Returns:
            DataFrame: 添加了波动率列的 DataFrame
        """
        df[f'volatility_{window}'] = df['daily_return'].rolling(window=window).std() * np.sqrt(252)
        return df
    
    @staticmethod
    def calculate_performance_metrics(df):
        """
        计算性能指标
        
        Args:
            df: 包含收益率的 DataFrame
            
        Returns:
            dict: 性能指标字典
        """
        returns = df['daily_return'].dropna()
        
        metrics = {
            '总收益率': df['cumulative_return'].iloc[-1] * 100 if not df.empty else 0,
            '年化收益率': returns.mean() * 252 * 100,
            '年化波动率': returns.std() * np.sqrt(252) * 100,
            '夏普比率': (returns.mean() * 252) / (returns.std() * np.sqrt(252)) if returns.std() != 0 else 0,
            '最大回撤': StatisticAnalyzer.calculate_max_drawdown(df) * 100,
            '胜率': (returns > 0).sum() / len(returns) * 100 if len(returns) > 0 else 0
        }
        
        return metrics
    
    @staticmethod
    def calculate_max_drawdown(df):
        """
        计算最大回撤
        
        Args:
            df: 包含 'cumulative_return' 或 'close' 的 DataFrame
            
        Returns:
            float: 最大回撤值
        """
        if 'cumulative_return' in df.columns:
            cumulative = (1 + df['daily_return']).cumprod()
        else:
            cumulative = df['close'] / df['close'].iloc[0]
        
        running_max = cumulative.cummax()
        drawdown = (cumulative - running_max) / running_max
        return drawdown.min()


if __name__ == '__main__':
    # 测试代码
    import config
    from data_fetcher import StockDataFetcher
    
    fetcher = StockDataFetcher(config.TUSHARE_TOKEN)
    df = fetcher.get_daily_data(config.DEFAULT_STOCK_CODE, config.START_DATE, config.END_DATE)
    
    # 计算技术指标
    df = TechnicalAnalyzer.calculate_all_indicators(df)
    
    # 计算收益率
    df = StatisticAnalyzer.calculate_returns(df)
    
    print(df.head(10))
    
    # 显示性能指标
    metrics = StatisticAnalyzer.calculate_performance_metrics(df)
    print("\n性能指标:")
    for key, value in metrics.items():
        print(f"{key}: {value:.2f}")
