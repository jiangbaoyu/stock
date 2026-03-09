#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
对比分析模块
将买入池与基准指数/同类股票进行对比
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple

import config_extended as cfg
from data_fetcher import StockDataFetcher

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ComparisonAnalyzer:
    """对比分析器"""

    def __init__(self, fetcher: StockDataFetcher = None):
        """
        初始化对比分析器

        Args:
            fetcher: 数据获取器
        """
        self.fetcher = fetcher or StockDataFetcher(config.TUSHARE_TOKEN)

    def compare_with_index(
        self,
        pool_df: pd.DataFrame,
        index_codes: List[str] = None,
        start_date: str = None,
        end_date: str = None
    ) -> Dict[str, Any]:
        """
        与指数对比

        Args:
            pool_df: 买入池数据
            index_codes: 指数代码列表
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            Dict: 对比结果
        """
        if index_codes is None:
            index_codes = ['000300.SH', '000905.SH']  # 沪深300, 中证500

        if end_date is None:
            end_date = datetime.now().strftime('%Y%m%d')

        if start_date is None:
            start_date = (datetime.now() - timedelta(days=365)).strftime('%Y%m%d')

        results = {
            'pool_codes': pool_df['ts_code'].tolist(),
            'pool_avg_score': pool_df['total_score'].mean(),
            'indices': [],
            'comparison': {},
        }

        # 获取指数数据
        for index_code in index_codes:
            try:
                index_data = self.fetcher.get_index_daily(index_code, start_date, end_date)

                if index_data.empty:
                    continue

                # 计算指数表现
                index_data['return'] = index_data['close'].pct_change()
                index_cum_return = (1 + index_data['return']).cumprod().iloc[-1] - 1
                annual_return = (index_cum_return + 1) ** (1 / 1) - 1

                results['indices'].append({
                    'code': index_code,
                    'cumulative_return': index_cum_return,
                    'annual_return': annual_return,
                })

            except Exception as e:
                logger.warning(f"获取指数数据失败 {index_code}: {e}")

        # 生成对比结论
        if results['indices']:
            avg_index_return = np.mean([i['annual_return'] for i in results['indices']])

            if results['pool_avg_score'] > 60 and avg_index_return < 0:
                results['comparison']['conclusion'] = 'pool_outperforms'
                results['comparison']['message'] = '买入池得分较高，市场表现一般，可能存在超额收益机会'
            elif results['pool_avg_score'] > 60 and avg_index_return > 0.1:
                results['comparison']['conclusion'] = 'market_hot'
                results['comparison']['message'] = '市场表现较好，可关注买入池个股机会'
            else:
                results['comparison']['conclusion'] = 'balanced'
                results['comparison']['message'] = '买入池与市场表现相对平衡'

        return results

    def compare_with_peers(
        self,
        pool_df: pd.DataFrame,
        peer_stocks: List[str] = None
    ) -> Dict[str, Any]:
        """
        与同类股票对比

        Args:
            pool_df: 买入池数据
            peer_stocks: 同类股票代码

        Returns:
            Dict: 对比结果
        """
        if peer_stocks is None:
            # 简化：从买入池的同类股票中选取
            return {'status': 'peer_not_provided'}

        # TODO: 实现同类对比逻辑
        return {
            'status': 'not_implemented',
            'message': '同类对比功能待实现'
        }

    def compare_performance(
        self,
        pool_df: pd.DataFrame,
        benchmark_df: pd.DataFrame = None
    ) -> Dict[str, Any]:
        """
        对比业绩表现

        Args:
            pool_df: 买入池数据
            benchmark_df: 基准数据

        Returns:
            Dict: 业绩对比结果
        """
        results = {
            'pool_stats': {},
            'outperformance': {},
        }

        # 买入池统计
        results['pool_stats'] = {
            'avg_score': pool_df['total_score'].mean(),
            'max_score': pool_df['total_score'].max(),
            'min_score': pool_df['total_score'].min(),
            'score_std': pool_df['total_score'].std(),
            'top_3_count': len(pool_df[pool_df['total_score'] >= 70]),
        }

        # 超额收益分析
        if benchmark_df is not None and not benchmark_df.empty:
            # 这里需要历史价格数据来计算实际收益
            results['outperformance'] = {
                'status': 'requires_price_data',
            }

        return results

    def generate_comparison_report(
        self,
        comparison_results: Dict[str, Any],
        report_date: str = None
    ) -> str:
        """
        生成对比分析报告

        Args:
            comparison_results: 对比结果
            report_date: 报告日期

        Returns:
            str: 报告文本
        """
        if report_date is None:
            report_date = datetime.now().strftime('%Y-%m-%d')

        report_lines = [
            "="*60,
            f"对比分析报告 - {report_date}",
            "="*60,
            "",
            f"【买入池概览】",
            f"  股票数量: {len(comparison_results.get('pool_codes', []))}",
            f"  平均得分: {comparison_results.get('pool_avg_score', 0):.1f}",
            "",
            f"【市场基准对比】",
        ]

        # 指数对比
        indices = comparison_results.get('indices', [])
        if indices:
            for idx in indices:
                report_lines.append(
                    f"  {idx['code']}: 年化收益 {idx['annual_return']*100:.2f}%"
                )

        # 对比结论
        comparison = comparison_results.get('comparison', {})
        if comparison.get('conclusion'):
            report_lines.extend([
                "",
                f"【对比结论】",
                f"  {comparison.get('message', '无结论')}"
            ])

        report_lines.append("="*60)

        return "\n".join(report_lines)

    def export_comparison_results(
        self,
        comparison_results: Dict[str, Any],
        output_path: str
    ):
        """
        导出对比结果

        Args:
            comparison_results: 对比结果
            output_path: 输出文件路径
        """
        import json

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(comparison_results, f, ensure_ascii=False, indent=2)

        logger.info(f"对比结果已导出: {output_path}")


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description="对比分析工具")
    parser.add_argument('--pool', type=str, help="买入池文件路径")
    parser.add_argument('--index', type=str, help="指数代码（多个用逗号分隔）")
    parser.add_argument('--start', type=str, help="开始日期")
    parser.add_argument('--end', type=str, help="结束日期")
    parser.add_argument('--output', type=str, help="输出文件路径")

    args = parser.parse_args()

    if not args.pool:
        print("请指定买入池文件: --pool <path>")
        exit(1)

    # 读取买入池
    pool_df = pd.read_csv(args.pool)

    # 解析指数代码
    index_codes = args.index.split(',') if args.index else None

    # 创建分析器并执行对比
    analyzer = ComparisonAnalyzer()

    results = analyzer.compare_with_index(
        pool_df,
        index_codes,
        args.start,
        args.end
    )

    # 打印报告
    report = analyzer.generate_comparison_report(results)
    print(report)

    # 导出结果
    if args.output:
        analyzer.export_comparison_results(results, args.output)
        print(f"\n结果已导出: {args.output}")
