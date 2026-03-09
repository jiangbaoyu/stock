#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
行业分析模块
分析买入池的行业分布和行业轮动
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime
from typing import List, Dict, Any, Tuple
import json

import config_extended as cfg
from data_fetcher import StockDataFetcher

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class IndustryAnalyzer:
    """行业分析器"""

    def __init__(self, fetcher: StockDataFetcher = None):
        """
        初始化行业分析器

        Args:
            fetcher: 数据获取器
        """
        self.fetcher = fetcher or StockDataFetcher(config.TUSHARE_TOKEN)

    def analyze_pool_industry(
        self,
        pool_df: pd.DataFrame,
        industry_map: Dict[str, str] = None
    ) -> Dict[str, Any]:
        """
        分析买入池的行业分布

        Args:
            pool_df: 买入池DataFrame
            industry_map: 行业映射 {ts_code: industry}

        Returns:
            Dict: 行业分析结果
        """
        if pool_df.empty:
            return {}

        # 添加行业信息
        if industry_map:
            pool_df['industry'] = pool_df['ts_code'].map(industry_map)
        elif 'industry' not in pool_df.columns:
            pool_df['industry'] = '未知'

        # 行业统计
        industry_stats = pool_df.groupby('industry').agg({
            'ts_code': 'count',
            'total_score': 'mean',
            'fundamental_score': 'mean'
        }).rename(columns={
            'ts_code': 'stock_count',
            'total_score': 'avg_score'
        }).reset_index()

        industry_stats = industry_stats.sort_values('avg_score', ascending=False)

        # 计算权重
        total_stocks = len(pool_df)
        industry_stats['weight'] = industry_stats['stock_count'] / total_stocks * 100

        # 风险评估：行业集中度
        max_weight = industry_stats['weight'].max()
        concentration = self._assess_concentration(max_weight)

        # 建议调整
        suggestions = self._generate_allocation_suggestions(industry_stats)

        result = {
            'pool_size': total_stocks,
            'industry_count': len(industry_stats),
            'industry_distribution': industry_stats.to_dict('records'),
            'concentration': concentration,
            'suggestions': suggestions,
        }

        return result

    def _assess_concentration(self, max_weight: float) -> Dict[str, Any]:
        """
        评估行业集中度

        Args:
            max_weight: 最大行业权重

        Returns:
            Dict: 集中度评估
        """
        if max_weight > 40:
            return {
                'level': 'HIGH',
                'color': 'red',
                'message': f'行业过度集中，单一行业占比{max_weight:.0f}%'
            }
        elif max_weight > 30:
            return {
                'level': 'MEDIUM',
                'color': 'orange',
                'message': f'行业集中度较高，单一行业占比{max_weight:.0f}%'
            }
        elif max_weight > 20:
            return {
                'level': 'NORMAL',
                'color': 'yellow',
                'message': f'行业分布较为均衡'
            }
        else:
            return {
                'level': 'LOW',
                'color': 'green',
                'message': f'行业分散度良好'
            }

    def _generate_allocation_suggestions(
        self,
        industry_stats: pd.DataFrame
    ) -> List[str]:
        """
        生成配置建议

        Args:
            industry_stats: 行业统计数据

        Returns:
            List[str]: 建议列表
        """
        suggestions = []

        # 检查单一行业集中
        max_weight = industry_stats['weight'].max()
        if max_weight > 30:
            top_industry = industry_stats.loc[industry_stats['weight'].idxmax(), 'industry']
            suggestions.append(f'建议降低{top_industry}行业配置至30%以下')

        # 检查缺失重点行业
        target_industries = cfg.PRIORITY_INDUSTRIES
        existing_industries = set(industry_stats['industry'].tolist())

        for industry in target_industries[:3]:  # 检查前3个重点行业
            if industry not in existing_industries:
                suggestions.append(f'可考虑增加{industry}行业配置')

        # 检查权重平衡
        if len(industry_stats) > 3:
            suggestions.append('建议保持5个以上行业分散配置')

        return suggestions if suggestions else ['当前行业配置较为均衡']

    def detect_industry_rotation(
        self,
        pool_history: List[pd.DataFrame],
        lookback_periods: int = 3
    ) -> Dict[str, Any]:
        """
        检测行业轮动

        Args:
            pool_history: 历史买入池列表
            lookback_periods: 回看期数

        Returns:
            Dict: 轮动分析结果
        """
        if len(pool_history) < lookback_periods:
            return {'status': 'insufficient_data'}

        # 提取最近几期的行业分布
        recent_pools = pool_history[-lookback_periods:]

        # 统计各行业出现频率
        industry_trend = {}
        for pool in recent_pools:
            for industry in pool['industry'].unique():
                if industry not in industry_trend:
                    industry_trend[industry] = []
                industry_trend[industry].append(pool[pool['industry'] == industry]['total_score'].mean())

        # 计算趋势
        rotation_signals = []
        for industry, scores in industry_trend.items():
            if len(scores) >= 2:
                # 计算得分变化
                score_change = scores[-1] - scores[0]
                rotation_signals.append({
                    'industry': industry,
                    'score_change': score_change,
                    'trend': 'up' if score_change > 0 else 'down'
                })

        return {
            'rotation_signals': rotation_signals,
            'summary': self._generate_rotation_summary(rotation_signals)
        }

    def _generate_rotation_summary(self, signals: List[Dict]) -> str:
        """
        生成轮动摘要

        Args:
            signals: 轮动信号

        Returns:
            str: 摘要文本
        """
        if not signals:
            return "无明显行业轮动"

        # 找出表现最好和最差的行业
        sorted_by_change = sorted(signals, key=lambda x: x['score_change'], reverse=True)

        best_industry = sorted_by_change[0] if sorted_by_change else None
        worst_industry = sorted_by_change[-1] if sorted_by_change else None

        summary_parts = []

        if best_industry and best_industry['score_change'] > 5:
            summary_parts.append(f"{best_industry['industry']}行业表现强劲")

        if worst_industry and worst_industry['score_change'] < -5:
            summary_parts.append(f"{worst_industry['industry']}行业表现疲弱")

        if summary_parts:
            return "，".join(summary_parts)
        else:
            return "行业表现相对平稳"

    def compare_with_index(
        self,
        pool_df: pd.DataFrame,
        index_code: str = '000300.SH'
    ) -> Dict[str, Any]:
        """
        与指数对比

        Args:
            pool_df: 买入池数据
            index_code: 指数代码

        Returns:
            Dict: 对比结果
        """
        try:
            # 获取指数数据
            start_date = '20200101'
            end_date = datetime.now().strftime('%Y%m%d')

            index_df = self.fetcher.get_index_daily(index_code, start_date, end_date)

            if index_df.empty:
                return {'error': '无法获取指数数据'}

            # 计算指数表现
            index_df['return'] = index_df['close'].pct_change()
            index_cum_return = (1 + index_df['return']).cumprod().iloc[-1] - 1

            # 买入池平均得分
            avg_pool_score = pool_df['total_score'].mean()

            result = {
                'index_code': index_code,
                'index_cumulative_return': index_cum_return,
                'pool_avg_score': avg_pool_score,
                'comparison': 'pool_higher' if avg_pool_score > 60 else 'pool_lower'
            }

            return result

        except Exception as e:
            return {'error': str(e)}

    def get_industry_allocation_report(
        self,
        pool_df: pd.DataFrame,
        report_date: str = None
    ) -> str:
        """
        生成行业配置报告

        Args:
            pool_df: 买入池数据
            report_date: 报告日期

        Returns:
            str: 报告文本
        """
        if report_date is None:
            report_date = datetime.now().strftime('%Y-%m-%d')

        analysis = self.analyze_pool_industry(pool_df)

        # 生成报告
        report_lines = [
            "="*60,
            f"行业配置分析报告 - {report_date}",
            "="*60,
            "",
            f"【买入池概览】",
            f"  股票数量: {analysis['pool_size']}",
            f"  涵盖行业: {analysis['industry_count']}个",
            "",
            f"【行业分布】",
        ]

        for industry in analysis['industry_distribution'][:5]:
            report_lines.append(
                f"  {industry['industry']:<15} "
                f"股票数:{industry['stock_count']} "
                f"权重:{industry['weight']:.1f}% "
                f"均分:{industry['avg_score']:.1f}"
            )

        report_lines.extend([
            "",
            f"【集中度评估】",
            f"  等级: {analysis['concentration']['level']}",
            f"  说明: {analysis['concentration']['message']}",
            "",
            f"【配置建议】",
        ])

        for suggestion in analysis['suggestions']:
            report_lines.append(f"  • {suggestion}")

        report_lines.append("="*60)

        return "\n".join(report_lines)

    def export_industry_analysis(
        self,
        pool_df: pd.DataFrame,
        output_path: str
    ):
        """
        导出行业分析结果

        Args:
            pool_df: 买入池数据
            output_path: 输出文件路径
        """
        analysis = self.analyze_pool_industry(pool_df)

        # 保存JSON
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(analysis, f, ensure_ascii=False, indent=2)

        logger.info(f"行业分析已导出: {output_path}")


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description="行业分析工具")
    parser.add_argument('--pool', type=str, help="买入池文件路径")
    parser.add_argument('--output', type=str, help="输出文件路径")
    parser.add_argument('--date', type=str, help="分析日期")

    args = parser.parse_args()

    if not args.pool:
        print("请指定买入池文件: --pool <path>")
        exit(1)

    # 读取买入池
    pool_df = pd.read_csv(args.pool)

    # 创建分析器
    analyzer = IndustryAnalyzer()

    # 分析并打印报告
    report = analyzer.get_industry_allocation_report(pool_df, args.date)
    print(report)

    # 导出结果
    if args.output:
        analyzer.export_industry_analysis(pool_df, args.output)
