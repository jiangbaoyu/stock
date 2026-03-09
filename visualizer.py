#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票数据可视化模块
"""
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import seaborn as sns
import pandas as pd
import numpy as np
import platform

# 智能设置中文字体
system_name = platform.system()
if system_name == 'Darwin':  # macOS
    plt.rcParams['font.sans-serif'] = ['Arial Unicode MS', 'PingFang SC', 'Heiti TC', 'SimHei']
elif system_name == 'Windows':  # Windows
    plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
else:  # Linux
    plt.rcParams['font.sans-serif'] = ['WenQuanYi Micro Hei', 'SimHei']

plt.rcParams['axes.unicode_minus'] = False

class StockVisualizer:
    """股票可视化器"""
    
    @staticmethod
    def plot_price_with_ma(df, title='股票价格与移动平均线', figsize=(14, 7), save_path=None):
        """
        绘制价格与移动平均线
        
        Args:
            df: 包含价格和MA列的DataFrame
            title: 图表标题
            figsize: 图表尺寸
            save_path: 保存路径
        """
        fig, ax = plt.subplots(figsize=figsize)
        
        # 绘制价格线
        ax.plot(df['trade_date'], df['close'], label='收盘价', linewidth=1.5, color='black')
        
        # 绘制移动平均线
        colors = {'MA5': 'blue', 'MA10': 'orange', 'MA20': 'green', 
                  'MA30': 'red', 'MA60': 'purple'}
        
        for col in df.columns:
            if col.startswith('MA') and col in colors:
                ax.plot(df['trade_date'], df[col], label=col, 
                       linewidth=1, color=colors[col], alpha=0.7)
        
        ax.set_title(title, fontsize=14, fontweight='bold')
        ax.set_xlabel('日期', fontsize=12)
        ax.set_ylabel('价格', fontsize=12)
        ax.legend(loc='upper left')
        ax.grid(True, alpha=0.3)
        
        # 格式化日期
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
        plt.xticks(rotation=45)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
        
        plt.show()
    
    @staticmethod
    def plot_volume(df, title='成交量', figsize=(14, 4), save_path=None):
        """
        绘制成交量图
        
        Args:
            df: 包含成交量数据的DataFrame
            title: 图表标题
            figsize: 图表尺寸
            save_path: 保存路径
        """
        fig, ax = plt.subplots(figsize=figsize)
        
        colors = ['red' if df['close'].iloc[i] >= df['open'].iloc[i] else 'green' 
                  for i in range(len(df))]
        
        ax.bar(df['trade_date'], df['vol'], color=colors, alpha=0.7)
        ax.set_title(title, fontsize=14, fontweight='bold')
        ax.set_xlabel('日期', fontsize=12)
        ax.set_ylabel('成交量', fontsize=12)
        ax.grid(True, alpha=0.3, axis='y')
        
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
        plt.xticks(rotation=45)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
        
        plt.show()
    
    @staticmethod
    def plot_technical_indicators(df, title='技术指标', figsize=(14, 10), save_path=None):
        """
        绘制技术指标（RSI、MACD）
        
        Args:
            df: 包含技术指标的DataFrame
            title: 图表标题
            figsize: 图表尺寸
            save_path: 保存路径
        """
        fig, axes = plt.subplots(3, 1, figsize=figsize, 
                                gridspec_kw={'height_ratios': [3, 1, 1]})
        
        # 子图1: 价格和布林带
        ax1 = axes[0]
        ax1.plot(df['trade_date'], df['close'], label='收盘价', linewidth=1.5, color='black')
        
        if 'BB_Upper' in df.columns:
            ax1.plot(df['trade_date'], df['BB_Upper'], label='上轨', 
                    linewidth=1, color='red', alpha=0.7, linestyle='--')
            ax1.plot(df['trade_date'], df['BB_Lower'], label='下轨', 
                    linewidth=1, color='green', alpha=0.7, linestyle='--')
            ax1.fill_between(df['trade_date'], df['BB_Lower'], df['BB_Upper'], 
                           alpha=0.1, color='blue')
        
        ax1.set_title(f'{title} - 价格与布林带', fontsize=12, fontweight='bold')
        ax1.legend(loc='upper left')
        ax1.grid(True, alpha=0.3)
        ax1.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        
        # 子图2: RSI
        ax2 = axes[1]
        if 'RSI' in df.columns:
            ax2.plot(df['trade_date'], df['RSI'], color='blue', linewidth=1.5)
            ax2.axhline(y=70, color='red', linestyle='--', alpha=0.5)
            ax2.axhline(y=30, color='green', linestyle='--', alpha=0.5)
            ax2.fill_between(df['trade_date'], 30, 70, alpha=0.1, color='gray')
            ax2.set_ylabel('RSI', fontsize=12)
            ax2.set_title('RSI 指标', fontsize=12, fontweight='bold')
            ax2.set_ylim(0, 100)
            ax2.grid(True, alpha=0.3)
            ax2.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        
        # 子图3: MACD
        ax3 = axes[2]
        if 'MACD' in df.columns:
            ax3.plot(df['trade_date'], df['MACD'], label='MACD', 
                    color='blue', linewidth=1.5)
            ax3.plot(df['trade_date'], df['MACD_Signal'], label='信号线', 
                    color='red', linewidth=1.5)
            
            colors = ['green' if val > 0 else 'red' for val in df['MACD_Hist']]
            ax3.bar(df['trade_date'], df['MACD_Hist'], color=colors, alpha=0.7, width=1)
            
            ax3.axhline(y=0, color='black', linestyle='-', alpha=0.3)
            ax3.set_ylabel('MACD', fontsize=12)
            ax3.set_title('MACD 指标', fontsize=12, fontweight='bold')
            ax3.legend(loc='upper left')
            ax3.grid(True, alpha=0.3)
            ax3.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
        
        plt.show()
    
    @staticmethod
    def plot_returns_distribution(df, title='收益率分布', figsize=(12, 5), save_path=None):
        """
        绘制收益率分布图
        
        Args:
            df: 包含收益率数据的DataFrame
            title: 图表标题
            figsize: 图表尺寸
            save_path: 保存路径
        """
        fig, axes = plt.subplots(1, 2, figsize=figsize)
        
        # 左侧：收益率时间序列
        ax1 = axes[0]
        ax1.plot(df['trade_date'], df['cumulative_return'] * 100, color='blue', linewidth=2)
        ax1.fill_between(df['trade_date'], df['cumulative_return'] * 100, 0, 
                        alpha=0.3, color='blue')
        ax1.set_title('累计收益率', fontsize=12, fontweight='bold')
        ax1.set_xlabel('日期', fontsize=12)
        ax1.set_ylabel('累计收益率 (%)', fontsize=12)
        ax1.grid(True, alpha=0.3)
        ax1.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45)
        
        # 右侧：收益率分布直方图
        ax2 = axes[1]
        returns = df['daily_return'].dropna() * 100
        ax2.hist(returns, bins=50, alpha=0.7, color='blue', edgecolor='black')
        ax2.axvline(x=returns.mean(), color='red', linestyle='--', 
                   label=f'均值: {returns.mean():.2f}%')
        ax2.set_title('日收益率分布', fontsize=12, fontweight='bold')
        ax2.set_xlabel('日收益率 (%)', fontsize=12)
        ax2.set_ylabel('频次', fontsize=12)
        ax2.legend()
        ax2.grid(True, alpha=0.3, axis='y')
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
        
        plt.show()
    
    @staticmethod
    def plot_correlation_heatmap(returns_df, title='股票收益率相关性热力图', 
                                figsize=(10, 8), save_path=None):
        """
        绘制相关性热力图
        
        Args:
            returns_df: 收益率矩阵DataFrame
            title: 图表标题
            figsize: 图表尺寸
            save_path: 保存路径
        """
        fig, ax = plt.subplots(figsize=figsize)
        
        correlation_matrix = returns_df.corr()
        
        sns.heatmap(correlation_matrix, annot=True, cmap='RdYlGn', center=0,
                   fmt='.2f', square=True, linewidths=0.5, cbar_kws={"shrink": 0.8})
        
        ax.set_title(title, fontsize=14, fontweight='bold', pad=20)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
        
        plt.show()


if __name__ == '__main__':
    # 测试代码
    import config
    from data_fetcher import StockDataFetcher
    from analyzer import TechnicalAnalyzer, StatisticAnalyzer
    
    # 获取数据
    fetcher = StockDataFetcher(config.TUSHARE_TOKEN)
    df = fetcher.get_daily_data(config.DEFAULT_STOCK_CODE, config.START_DATE, config.END_DATE)
    
    # 计算指标
    df = TechnicalAnalyzer.calculate_all_indicators(df)
    df = StatisticAnalyzer.calculate_returns(df)
    
    # 可视化
    visualizer = StockVisualizer()
    visualizer.plot_price_with_ma(df)
    visualizer.plot_volume(df)
    visualizer.plot_technical_indicators(df)
    visualizer.plot_returns_distribution(df)
