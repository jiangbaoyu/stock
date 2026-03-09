#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
长期买入池策略回测验证
验证过去几年的Top 10股票表现
"""

import argparse
import os
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Any, Tuple
import pickle
import json

import config_extended as cfg
import config
from data_fetcher import StockDataFetcher
from long_term_filter import MarketFilter
from long_term_analyzer import LongTermFundamentalAnalyzer
from ranking_engine import RankingEngine
from analyzer import TechnicalAnalyzer, StatisticAnalyzer

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('./logs/backtest.log', mode='a')
    ]
)
logger = logging.getLogger(__name__)


class LongTermBacktester:
    """长期持有策略回测器"""

    def __init__(self):
        """初始化回测器"""
        self.fetcher = StockDataFetcher(config.TUSHARE_TOKEN)
        self.market_filter = MarketFilter(self.fetcher)
        self.fundamental_analyzer = LongTermFundamentalAnalyzer(self.fetcher)
        self.ranking_engine = RankingEngine(mode='long_term')

        # 创建输出目录
        os.makedirs('./backtest_reports', exist_ok=True)
        os.makedirs('./logs', exist_ok=True)

    def backtest(
        self,
        start_date: str,
        end_date: str,
        rebalance_freq: str = 'quarterly'
    ) -> Dict[str, Any]:
        """
        执行历史回测

        Args:
            start_date: 回测开始日期 YYYYMMDD
            end_date: 回测结束日期 YYYYMMDD
            rebalance_freq: 调仓频率: monthly/quarterly/yearly

        Returns:
            Dict: 回测结果
        """
        logger.info(f"开始历史回测: {start_date} ~ {end_date}")

        # 1. 获取全市场股票
        all_stocks = self.market_filter.get_all_stocks()
        logger.info(f"全市场股票数量: {len(all_stocks)}")

        # 2. 生成回测日期序列
        rebalance_dates = self._generate_rebalance_dates(start_date, end_date, rebalance_freq)
        logger.info(f"调仓日期数: {len(rebalance_dates)}")

        # 3. 初始化回测数据
        portfolio_value = 100000  # 初始资金
        holdings = {}  # {ts_code: shares}
        results = []
        benchmark_data = []

        # 4. 执行回测
        for date_idx, rebalance_date in enumerate(rebalance_dates):
            logger.info(f"\n调仓日期: {rebalance_date}")

            # 获取截至该日期的历史数据（用于生成买入池）
            hist_start = (pd.to_datetime(rebalance_date) - pd.Timedelta(days=365 * 2)).strftime('%Y%m%d')

            # 生成买入池
            top10 = self._generate_pool_at_date(rebalance_date, hist_start)

            if top10 is None or top10.empty:
                continue

            # 记录买入池
            results.append({
                'date': rebalance_date,
                'top10_codes': top10['ts_code'].tolist(),
                'top10_scores': top10['total_score'].tolist(),
            })

            # 更新持仓（简单的等权配置）
            target_codes = set(top10['ts_code'].tolist())

            # 5. 计算调仓操作
            new_holdings = self._rebalance(holdings, target_codes, portfolio_value, rebalance_date)

            # 6. 记录持仓
            holdings = new_holdings['holdings']
            portfolio_value = new_holdings['portfolio_value']

            # 7. 记录业绩
            results.append({
                'date': rebalance_date,
                'portfolio_value': portfolio_value,
                'return': (portfolio_value - 100000) / 100000,
                'holdings': holdings.copy(),
            })

        # 8. 计算回测指标
        summary = self._calculate_summary(results)

        # 9. 保存结果
        self._save_backtest_results(results, summary, start_date, end_date)

        return {
            'results': results,
            'summary': summary,
        }

    def _generate_rebalance_dates(
        self,
        start_date: str,
        end_date: str,
        freq: str
    ) -> List[str]:
        """
        生成调仓日期

        Args:
            start_date: 开始日期
            end_date: 结束日期
            freq: 频率

        Returns:
            List[str]: 调仓日期列表
        """
        start = pd.to_datetime(start_date)
        end = pd.to_datetime(end_date)

        if freq == 'monthly':
            freq = 'MS'
        elif freq == 'quarterly':
            freq = 'QS'
        elif freq == 'yearly':
            freq = 'AS'
        else:
            freq = 'QS'

        dates = pd.date_range(start=start, end=end, freq=freq)
        return [d.strftime('%Y%m%d') for d in dates]

    def _generate_pool_at_date(self, date: str, hist_start: str) -> pd.DataFrame:
        """
        生成指定日期的买入池

        Args:
            date: 日期
            hist_start: 历史数据起始日期

        Returns:
            DataFrame: Top 10股票
        """
        # 获取通过筛选的股票
        filter_result = self.market_filter.filter_market()

        if filter_result.filtered_count == 0:
            return None

        ts_codes = filter_result.passed_stocks['ts_code'].tolist()

        # 批量分析
        results = []
        for ts_code in ts_codes[:100]:  # 限制数量以提高速度
            try:
                # 获取历史数据
                df = self.fetcher.get_daily_data(ts_code, hist_start, date)

                if df.empty or len(df) < 60:
                    continue

                # 计算技术指标
                df = TechnicalAnalyzer.calculate_all_indicators(df)

                # 基本面分析
                fundamental_res = self.fundamental_analyzer.analyze(ts_code, '')

                if not fundamental_res.pass_gate:
                    continue

                # 综合评分
                ranking_res = self.ranking_engine.score(ts_code, df, fundamental_res)

                results.append({
                    'ts_code': ts_code,
                    'total_score': ranking_res.total_score,
                })

            except Exception as e:
                logger.warning(f"{ts_code} 分析失败: {e}")
                continue

        if not results:
            return None

        # 排序并返回Top 10
        df_results = pd.DataFrame(results)
        df_results = df_results.sort_values('total_score', ascending=False).head(cfg.POOL_SIZE)

        return df_results

    def _rebalance(
        self,
        current_holdings: Dict[str, float],
        target_codes: set,
        portfolio_value: float,
        date: str
    ) -> Dict[str, Any]:
        """
        调仓操作

        Args:
            current_holdings: 当前持仓 {ts_code: shares}
            target_codes: 目标股票代码
            portfolio_value: 当前组合价值
            date: 调仓日期

        Returns:
            Dict: 调仓结果
        """
        # 简单等权配置
        weight_per_stock = 1.0 / len(target_codes) if target_codes else 0
        value_per_stock = portfolio_value * weight_per_stock

        # 获取当前价格
        new_holdings = {}
        total_cost = 0

        for ts_code in target_codes:
            try:
                # 获取当日收盘价
                df = self.fetcher.get_daily_data(ts_code, date, date)
                if df.empty:
                    continue

                price = df.iloc[-1]['close']
                shares = value_per_stock / price

                new_holdings[ts_code] = shares
                total_cost += shares * price

            except Exception as e:
                logger.warning(f"{ts_code} 调仓失败: {e}")

        return {
            'holdings': new_holdings,
            'portfolio_value': total_cost,
        }

    def _calculate_summary(self, results: List[Dict]) -> Dict[str, Any]:
        """
        计算回测汇总指标

        Args:
            results: 回测结果列表

        Returns:
            Dict: 汇总指标
        """
        if not results:
            return {}

        df = pd.DataFrame(results)

        # 转换日期
        df['date'] = pd.to_datetime(df['date'], format='%Y%m%d')
        df = df.sort_values('date')

        # 初始和最终价值
        initial_value = df['portfolio_value'].iloc[0]
        final_value = df['portfolio_value'].iloc[-1]

        # 收益率
        total_return = (final_value - initial_value) / initial_value
        years = (df['date'].iloc[-1] - df['date'].iloc[0]).days / 365.25
        annual_return = (final_value / initial_value) ** (1 / years) - 1

        # 每日收益率
        df['daily_return'] = df['portfolio_value'].pct_change()

        # 波动率
        volatility = df['daily_return'].std() * np.sqrt(252)

        # 夏普比率
        risk_free_rate = 0.03  # 假设无风险利率3%
        excess_returns = df['daily_return'].mean() * 252 - risk_free_rate
        sharpe_ratio = excess_returns / volatility if volatility > 0 else 0

        # 最大回撤
        cumulative_returns = (1 + df['daily_return']).cumprod()
        running_max = cumulative_returns.cummax()
        drawdown = (cumulative_returns - running_max) / running_max
        max_drawdown = drawdown.min()

        # 胜率
        positive_days = (df['daily_return'] > 0).sum()
        win_rate = positive_days / len(df) if len(df) > 0 else 0

        summary = {
            'initial_value': initial_value,
            'final_value': final_value,
            'total_return': total_return,
            'total_return_pct': total_return * 100,
            'annual_return': annual_return,
            'annual_return_pct': annual_return * 100,
            'volatility': volatility,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown': max_drawdown,
            'max_drawdown_pct': max_drawdown * 100,
            'win_rate': win_rate,
            'trading_days': len(df),
        }

        return summary

    def _print_summary(self, summary: Dict[str, Any]):
        """打印回测汇总"""
        print("\n" + "="*60)
        print("回测结果汇总")
        print("="*60)
        print(f"初始资金: {summary['initial_value']:,.0f}")
        print(f"最终资金: {summary['final_value']:,.0f}")
        print(f"总收益率: {summary['total_return_pct']:.2f}%")
        print(f"年化收益率: {summary['annual_return_pct']:.2f}%")
        print(f"年化波动率: {summary['volatility']:.2f}")
        print(f"夏普比率: {summary['sharpe_ratio']:.2f}")
        print(f"最大回撤: {summary['max_drawdown_pct']:.2f}%")
        print(f"胜率: {summary['win_rate']*100:.1f}%")
        print(f"交易天数: {summary['trading_days']}")
        print("="*60 + "\n")

    def _save_backtest_results(
        self,
        results: List[Dict],
        summary: Dict[str, Any],
        start_date: str,
        end_date: str
    ):
        """
        保存回测结果

        Args:
            results: 回测结果
            summary: 汇总指标
            start_date: 开始日期
            end_date: 结束日期
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        base_name = f"backtest_{start_date}_{end_date}_{timestamp}"

        # 保存CSV
        csv_path = f'./backtest_reports/{base_name}.csv'
        df = pd.DataFrame(results)
        df.to_csv(csv_path, index=False, encoding='utf-8-sig')

        # 保存JSON
        json_path = f'./backtest_reports/{base_name}.json'
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump({'results': results, 'summary': summary}, f, ensure_ascii=False, indent=2)

        # 保存pickle
        pickle_path = f'./backtest_reports/{base_name}.pkl'
        with open(pickle_path, 'wb') as f:
            pickle.dump({'results': results, 'summary': summary}, f)

        logger.info(f"回测结果已保存: {csv_path}")
        logger.info(f"回测结果已保存: {json_path}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="长期持有买入池策略回测")
    parser.add_argument('--start', type=str, required=True, help="回测开始日期 (YYYYMMDD)")
    parser.add_argument('--end', type=str, required=True, help="回测结束日期 (YYYYMMDD)")
    parser.add_argument('--freq', type=str, default='quarterly',
                       choices=['monthly', 'quarterly', 'yearly'],
                       help="调仓频率")
    parser.add_argument('--years', type=int, default=3,
                       help="回测年数（自动计算end_date）")

    args = parser.parse_args()

    # 如果指定years，计算end_date
    if args.years:
        start = datetime.strptime(args.start, '%Y%m%d')
        end = start + timedelta(days=365 * args.years)
        args.end = end.strftime('%Y%m%d')

    # 创建回测器并运行
    backtester = LongTermBacktester()
    result = backtester.backtest(args.start, args.end, args.freq)

    # 打印汇总
    if result and result.get('summary'):
        backtester._print_summary(result['summary'])


if __name__ == '__main__':
    main()
