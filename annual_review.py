#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
年度检视模块
用于检视长期持有股票的基本面变化，给出调整建议
"""

import pandas as pd
import logging
from datetime import datetime, date
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple
import sqlite3

import config_extended as cfg
from data_fetcher import StockDataFetcher
from long_term_analyzer import LongTermFundamentalAnalyzer, LongTermFundamentalResult
from position_tracker import PositionTracker, AnnualReview

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class ReviewCriteria:
    """检视标准"""
    roe_decline_threshold: float = 5.0      # ROE下降阈值（%）
    growth_negative_threshold: float = 0.0  # 净利润负增长阈值（%）
    rank_decline_threshold: float = 20.0   # 行业排名下降阈值（%）
    debt_increase_threshold: float = 10.0   # 负债率增加阈值（%）
    margin_decline_threshold: float = 5.0    # 毛利率下降阈值（%）


class AnnualReviewer:
    """年度检视器"""

    def __init__(self, fetcher: StockDataFetcher = None, position_tracker: PositionTracker = None):
        """
        初始化年度检视器

        Args:
            fetcher: 数据获取器
            position_tracker: 持仓跟踪器
        """
        self.fetcher = fetcher or StockDataFetcher(config.TUSHARE_TOKEN)
        self.fundamental_analyzer = LongTermFundamentalAnalyzer(self.fetcher)
        self.position_tracker = position_tracker or PositionTracker()

        self.criteria = ReviewCriteria(
            roe_decline_threshold=cfg.ANNUAL_REVIEW_CONFIG['roe_decline_threshold'],
            growth_negative_threshold=-0.1 if cfg.ANNUAL_REVIEW_CONFIG.get('growth_negative') else 0,
            rank_decline_threshold=cfg.ANNUAL_REVIEW_CONFIG['rank_decline_threshold'],
        )

    def review_position(self, ts_code: str, review_date: str = None) -> AnnualReview:
        """
        检视单只股票

        Args:
            ts_code: 股票代码
            review_date: 检视日期

        Returns:
            AnnualReview: 检视结果
        """
        if review_date is None:
            review_date = datetime.now().strftime('%Y-%m-%d')

        # 获取当前持仓
        position = self.position_tracker.get_position(ts_code)
        if not position:
            logger.warning(f"未找到持仓: {ts_code}")
            return None

        # 获取当前基本面
        current_fundamental = self.fundamental_analyzer.analyze(ts_code, position.name)

        # 获取历史检视记录（用于对比上一年数据）
        last_reviews = self.position_tracker.get_annual_reviews(ts_code)
        prev_year_metrics = self._get_prev_year_metrics(last_reviews)

        # 执行检视
        review = self._do_review(
            ts_code,
            position,
            current_fundamental,
            prev_year_metrics,
            review_date
        )

        # 保存检视结果
        review_id = self.position_tracker.add_annual_review(review)

        logger.info(f"完成检视: {ts_code} - 状态: {review.status}, 动作: {review.action}")

        return review

    def _get_prev_year_metrics(self, reviews: List[AnnualReview]) -> Dict[str, float]:
        """
        获取去年的检视指标

        Args:
            reviews: 历史检视记录

        Returns:
            Dict: {指标: 值}
        """
        if not reviews:
            return {}

        # 获取最近一次检视（假设每年一次）
        last_review = reviews[0]

        return {
            'roe': last_review.roe_current,
            'growth': last_review.net_profit_growth,
        }

    def _do_review(
        self,
        ts_code: str,
        position,
        current_fundamental: LongTermFundamentalResult,
        prev_metrics: Dict[str, float],
        review_date: str
    ) -> AnnualReview:
        """
        执行检视逻辑

        Args:
            ts_code: 股票代码
            position: 持仓信息
            current_fundamental: 当前基本面
            prev_metrics: 去年指标
            review_date: 检视日期

        Returns:
            AnnualReview: 检视结果
        """
        # 提取当前指标
        current_metrics = current_fundamental.raw_metrics

        roe_current = current_metrics.get('roe', {}).get('avg_3y', 0)
        roe_prev = prev_metrics.get('roe', roe_current)

        profit_growth = current_metrics.get('profit_growth', {}).get('avg', 0)

        gross_margin = current_metrics.get('gross_margin', {}).get('avg', 0)
        debt_ratio = current_metrics.get('debt_ratio', {}).get('latest', 0)

        # 计算变化
        roe_change = roe_current - roe_prev

        # 执行检视规则
        status = "OK"
        action = "HOLD"
        reasons = []

        # 规则1: ROE 下降
        if roe_change < -self.criteria.roe_decline_threshold:
            status = "WARNING"
            action = "WATCH"
            reasons.append(f"ROE下降{abs(roe_change):.1f}%")

        # 规则2: 净利润负增长
        if profit_growth < self.criteria.growth_negative_threshold:
            status = "WARNING"
            action = "WATCH"
            reasons.append(f"净利润增长率{profit_growth:.1f}%")

        # 规则3: 毛利率大幅下降
        if hasattr(position, '_prev_margin'):
            margin_change = gross_margin - position._prev_margin
            if margin_change < -self.criteria.margin_decline_threshold:
                status = "WARNING"
                if action != "SELL":
                    action = "REDUCE"
                reasons.append(f"毛利率下降{abs(margin_change):.1f}%")

        # 规则4: 负债率大幅上升
        if hasattr(position, '_prev_debt'):
            debt_change = debt_ratio - position._prev_debt
            if debt_change > self.criteria.debt_increase_threshold:
                status = "BAD"
                action = "SELL"
                reasons.append(f"负债率上升{debt_change:.1f}%")

        # 规则5: 基本面Gate未通过
        if not current_fundamental.pass_gate:
            status = "BAD"
            action = "SELL"
            reasons.append("基本面未达标")

        # 创建检视结果
        review = AnnualReview(
            ts_code=ts_code,
            review_date=review_date,
            roe_current=roe_current,
            roe_prev=roe_prev,
            net_profit_growth=profit_growth,
            status=status,
            action=action,
            notes=" | ".join(reasons) if reasons else "各项指标正常"
        )

        return review

    def review_all_positions(self, review_date: str = None) -> List[AnnualReview]:
        """
        检视所有持仓

        Args:
            review_date: 检视日期

        Returns:
            List[AnnualReview]: 检视结果列表
        """
        if review_date is None:
            review_date = datetime.now().strftime('%Y-%m-%d')

        # 获取所有持有中的股票
        positions = self.position_tracker.get_all_positions(status='HOLDING')

        logger.info(f"开始年度检视，共 {len(positions)} 只持仓")

        results = []

        for position in positions:
            try:
                review = self.review_position(position.ts_code, review_date)
                if review:
                    results.append(review)
            except Exception as e:
                logger.error(f"检视 {position.ts_code} 失败: {e}")

        # 生成汇总报告
        self._generate_summary_report(results, review_date)

        return results

    def _generate_summary_report(self, reviews: List[AnnualReview], review_date: str):
        """
        生成检视汇总报告

        Args:
            reviews: 检视结果列表
            review_date: 检视日期
        """
        print("\n" + "="*80)
        print(f"年度检视汇总报告 - {review_date}")
        print("="*80)

        if not reviews:
            print("无检视记录")
            return

        # 统计
        total = len(reviews)
        ok_count = sum(1 for r in reviews if r.status == 'OK')
        warning_count = sum(1 for r in reviews if r.status == 'WARNING')
        bad_count = sum(1 for r in reviews if r.status == 'BAD')

        action_stats = {}
        for review in reviews:
            action = review.action
            action_stats[action] = action_stats.get(action, 0) + 1

        print(f"\n总体统计:")
        print(f"  检视总数: {total}")
        print(f"  正常(OK): {ok_count}")
        print(f"  警告(WARNING): {warning_count}")
        print(f"  严重(BAD): {bad_count}")

        print(f"\n操作建议统计:")
        action_names = {
            'HOLD': '继续持有',
            'WATCH': '观察',
            'REDUCE': '减仓',
            'SELL': '卖出'
        }
        for action, count in action_stats.items():
            if count > 0:
                print(f"  {action_names.get(action, action)}: {count}")

        # 详细列表
        print(f"\n详细结果:")
        print(f"{'股票代码':<12} {'当前ROE':<10} {'ROE变化':<10} {'净利润增长':<12} {'状态':<10} {'操作':<10} {'备注'}")
        print("-"*80)

        for review in reviews:
            roe_change = review.roe_current - review.roe_prev
            print(f"{review.ts_code:<12} {review.roe_current:<10.2f} {roe_change:<10.2f} "
                  f"{review.net_profit_growth:<12.2f} {review.status:<10} {review.action:<10} {review.notes}")

        print("="*80 + "\n")

    def get_required_actions(self, review_date: str = None) -> Dict[str, List[str]]:
        """
        获取需要执行的操作

        Args:
            review_date: 检视日期

        Returns:
            Dict: {操作: [股票代码列表]}
        """
        if review_date is None:
            review_date = datetime.now().strftime('%Y-%m-%d')

        reviews = self.position_tracker.get_annual_reviews(year=datetime.strptime(review_date, '%Y-%m-%d').year)

        actions = {
            'SELL': [],
            'REDUCE': [],
            'WATCH': [],
            'HOLD': [],
        }

        for review in reviews:
            actions[review.action].append(review.ts_code)

        return actions

    def export_review_report(self, output_path: str, review_date: str = None):
        """
        导出检视报告

        Args:
            output_path: 输出文件路径
            review_date: 检视日期
        """
        if review_date is None:
            review_date = datetime.now().strftime('%Y-%m-%d')

        reviews = self.position_tracker.get_annual_reviews()

        if not reviews:
            logger.warning("无检视记录")
            return

        # 转换为DataFrame
        data = [{
            '股票代码': r.ts_code,
            '检视日期': r.review_date,
            '当前ROE': r.roe_current,
            '去年同期ROE': r.roe_prev,
            'ROE变化': r.roe_change,
            '净利润增长率': r.net_profit_growth,
            '状态': r.status,
            '操作建议': r.action,
            '备注': r.notes
        } for r in reviews]

        df = pd.DataFrame(data)
        df.to_csv(output_path, index=False, encoding='utf-8-sig')

        logger.info(f"检视报告已导出: {output_path}")


class ReviewScheduler:
    """检视调度器"""

    @staticmethod
    def should_run_today() -> bool:
        """
        判断今天是否应该执行检视

        Returns:
            bool: 是否应该执行
        """
        today = datetime.now()

        # 检查月份
        review_month = cfg.ANNUAL_REVIEW_CONFIG['review_month']
        if today.month != review_month:
            return False

        # 检查是否已执行过
        conn = sqlite3.connect(cfg.POSITIONS_DB)
        cursor = conn.cursor()

        year_str = str(today.year)
        month_str = f"{today.year:04d}-{today.month:02d}"

        cursor.execute('''
            SELECT COUNT(*) FROM annual_review
            WHERE review_date LIKE ?
        ''', (f"{month_str}%",))

        count = cursor.fetchone()[0]
        conn.close()

        return count == 0

    @staticmethod
    def run_scheduled():
        """运行调度检视"""
        if ReviewScheduler.should_run_today():
            logger.info("今天需要执行年度检视")
            reviewer = AnnualReviewer()
            reviewer.review_all_positions()
        else:
            logger.info("今天不需要执行年度检视")


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description="年度检视工具")
    parser.add_argument('--date', type=str, help="检视日期 (YYYY-MM-DD)")
    parser.add_argument('--code', type=str, help="检视单只股票代码")
    parser.add_argument('--export', type=str, help="导出报告到文件")
    parser.add_argument('--scheduled', action='store_true', help="检查并运行调度检视")

    args = parser.parse_args()

    if args.scheduled:
        ReviewScheduler.run_scheduled()
    elif args.code:
        reviewer = AnnualReviewer()
        review = reviewer.review_position(args.code, args.date)
        print(review)
    else:
        reviewer = AnnualReviewer()
        results = reviewer.review_all_positions(args.date)

        if args.export:
            reviewer.export_review_report(args.export, args.date)
