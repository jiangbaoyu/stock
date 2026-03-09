#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日志分析模块
分析历史决策记录，评估决策准确率
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
import json
import os
import sqlite3

import config_extended as cfg
from position_tracker import PositionTracker

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class LogAnalyzer:
    """日志分析器"""

    def __init__(self, position_tracker: PositionTracker = None):
        """
        初始化日志分析器

        Args:
            position_tracker: 持仓跟踪器
        """
        self.position_tracker = position_tracker or PositionTracker()

    def analyze_entry_exit_records(self) -> Dict[str, Any]:
        """
        分析进出记录

        Returns:
            Dict: 进出记录分析结果
        """
        # 获取所有持仓记录（包括已卖出的）
        all_positions = self.position_tracker.get_all_positions()

        if all_positions.empty:
            return {
                'total_records': 0,
                'buy_count': 0,
                'sell_count': 0,
                'current_holding': 0,
            }

        # 统计
        buy_count = 0
        sell_count = 0
        current_holding = 0

        for _, pos in all_positions.iterrows():
            if pos['status'] == 'HOLDING':
                current_holding += 1
                buy_count += 1
            elif pos['status'] == 'SOLD':
                buy_count += 1
                sell_count += 1

        return {
            'total_records': len(all_positions),
            'buy_count': buy_count,
            'sell_count': sell_count,
            'current_holding': current_holding,
        }

    def analyze_decision_accuracy(
        self,
        min_hold_days: int = 30
    ) -> Dict[str, Any]:
        """
        分析决策准确率

        Args:
            min_hold_days: 最短持仓天数

        Returns:
            Dict: 决策准确率分析
        """
        # 获取所有持仓
        all_positions = self.position_tracker.get_all_positions()

        if all_positions.empty:
            return {'status': 'no_data'}

        # 统计盈利持仓
        profitable_count = 0
        loss_count = 0
        win_rate = 0.0

        for _, pos in all_positions.iterrows():
            if pos['status'] in ['HOLDING', 'SOLD']:
                if pos['buy_price'] and pos['buy_price'] > 0:
                    return_pct = (pos['current_price'] - pos['buy_price']) / pos['buy_price'] * 100

                    if return_pct > 0:
                        profitable_count += 1
                    else:
                        loss_count += 1

        # 计算胜率
        total = profitable_count + loss_count
        if total > 0:
            win_rate = profitable_count / total

        return {
            'total_decisions': total,
            'profitable': profitable_count,
            'loss_making': loss_count,
            'win_rate': win_rate,
            'win_rate_pct': win_rate * 100,
        }

    def analyze_stock_frequency(self, top_n: int = 10) -> List[Dict[str, Any]]:
        """
        分析股票进出频率

        Args:
            top_n: 返回前N只

        Returns:
            List: 股票频率统计
        """
        # 读取历史买入池文件
        pool_files = []

        if os.path.exists(cfg.LONG_TERM_DIR):
            for date_dir in os.listdir(cfg.LONG_TERM_DIR):
                if date_dir.isdigit() and len(date_dir) == 8:
                    top10_path = os.path.join(cfg.LONG_TERM_DIR, date_dir, 'top10.json')
                    if os.path.exists(top10_path):
                        with open(top10_path, 'r') as f:
                            pool_data = json.load(f)
                            if isinstance(pool_data, list):
                                pool_files.extend(pool_data)

        # 统计各股票出现频率
        stock_frequency = {}

        for pool in pool_files:
            if isinstance(pool, list):
                for item in pool:
                    ts_code = item.get('ts_code')
                    if ts_code:
                        if ts_code not in stock_frequency:
                            stock_frequency[ts_code] = {
                                'ts_code': ts_code,
                                'name': item.get('name', ''),
                                'count': 0,
                                'avg_score': [],
                            }
                        stock_frequency[ts_code]['count'] += 1
                        stock_frequency[ts_code]['avg_score'].append(item.get('total_score', 0))

        # 计算平均得分
        for ts_code, data in stock_frequency.items():
            if data['avg_score']:
                data['avg_score'] = np.mean(data['avg_score'])
            else:
                data['avg_score'] = 0

        # 排序
        sorted_stocks = sorted(
            stock_frequency.values(),
            key=lambda x: x['count'],
            reverse=True
        )

        return sorted_stocks[:top_n]

    def generate_analysis_report(
        self,
        output_path: str = None
    ) -> str:
        """
        生成分析报告

        Args:
            output_path: 输出文件路径

        Returns:
            str: 报告文本
        """
        # 执行各项分析
        entry_exit = self.analyze_entry_exit_records()
        accuracy = self.analyze_decision_accuracy()
        frequency = self.analyze_stock_frequency()

        # 生成报告
        report_lines = [
            "="*60,
            f"日志分析报告 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "="*60,
            "",
            "【进出记录统计】",
            f"  总记录数: {entry_exit['total_records']}",
            f"  买入次数: {entry_exit['buy_count']}",
            f"  卖出次数: {entry_exit['sell_count']}",
            f"  当前持仓: {entry_exit['current_holding']}",
            "",
            "【决策准确率】",
            f"  决策次数: {accuracy.get('total_decisions', 0)}",
            f"  盈利次数: {accuracy.get('profitable', 0)}",
            f"  亏损次数: {accuracy.get('loss_making', 0)}",
            f"  胜率: {accuracy.get('win_rate_pct', 0):.1f}%",
            "",
            "【高频股票】",
        ]

        for idx, stock in enumerate(frequency, 1):
            report_lines.append(
                f"  {idx}. {stock['ts_code']} {stock['name']:<12} "
                f"出现{stock['count']}次  均分{stock['avg_score']:.1f}"
            )

        report_lines.append("")
        report_lines.append("【建议】")

        if accuracy.get('win_rate_pct', 0) < 50:
            report_lines.append("  ⚠️  胜率低于50%，建议回顾买入策略")
        elif accuracy.get('win_rate_pct', 0) > 70:
            report_lines.append("  ✅  胜率较高，策略效果良好")
        else:
            report_lines.append("  胜率处于合理区间")

        report_lines.append("="*60)

        report = "\n".join(report_lines)

        # 保存报告
        if output_path:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(report)
            logger.info(f"分析报告已保存: {output_path}")

        return report

    def export_analysis_data(self, output_dir: str):
        """
        导出分析数据

        Args:
            output_dir: 输出目录
        """
        os.makedirs(output_dir, exist_ok=True)

        # 导出频率统计
        frequency = self.analyze_stock_frequency(top_n=100)

        if frequency:
            df_freq = pd.DataFrame(frequency)
            freq_path = os.path.join(output_dir, 'stock_frequency.csv')
            df_freq.to_csv(freq_path, index=False, encoding='utf-8-sig')
            logger.info(f"股票频率统计已导出: {freq_path}")


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="日志分析工具")
    parser.add_argument('--report', action='store_true', help="生成分析报告")
    parser.add_argument('--output', type=str, help="报告输出路径")
    parser.add_argument('--export', type=str, help="导出数据目录")
    parser.add_argument('--frequency', type=int, help="显示前N只高频股票")

    args = parser.parse_args()

    analyzer = LogAnalyzer()

    if args.frequency:
        frequency = analyzer.analyze_stock_frequency(top_n=args.frequency)
        print("\n高频股票:")
        for idx, stock in enumerate(frequency, 1):
            print(f"  {idx}. {stock['ts_code']} {stock['name']:<12} "
                  f"出现{stock['count']}次  均分{stock['avg_score']:.1f}")

    elif args.report:
        output = args.output or f"./logs/analysis_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        report = analyzer.generate_analysis_report(output)
        print(report)

    elif args.export:
        analyzer.export_analysis_data(args.export)
        print(f"数据已导出至: {args.export}")

    else:
        parser.print_help()


if __name__ == '__main__':
    main()
