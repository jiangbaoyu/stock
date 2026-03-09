#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
长期持有买入池主程序
每天从全A股筛选出10只适合5-10年长期持有的股票
"""

import argparse
import os
import logging
import pandas as pd
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

import config_extended as cfg
import config
from data_fetcher import StockDataFetcher
from long_term_filter import MarketFilter
from long_term_analyzer import LongTermFundamentalAnalyzer
from ranking_engine import RankingEngine
from analyzer import TechnicalAnalyzer
from mailer import ReportMailer

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('./logs/long_term_pool.log', mode='a')
    ]
)
logger = logging.getLogger(__name__)


class LongTermPoolGenerator:
    """长期持有买入池生成器"""

    def __init__(self):
        """初始化生成器"""
        # 初始化组件
        self.fetcher = StockDataFetcher(config.TUSHARE_TOKEN)
        self.market_filter = MarketFilter(self.fetcher)
        self.fundamental_analyzer = LongTermFundamentalAnalyzer(self.fetcher)
        self.ranking_engine = RankingEngine(mode='long_term')
        self.mailer = ReportMailer()

        # 创建输出目录
        os.makedirs(cfg.LONG_TERM_DIR, exist_ok=True)
        os.makedirs('./logs', exist_ok=True)

    def generate_pool(self, date_str: str = None, top_n: int = None) -> pd.DataFrame:
        """
        生成长期持有买入池

        Args:
            date_str: 分析日期，YYYYMMDD格式
            top_n: 输出数量

        Returns:
            DataFrame: 买入池结果
        """
        if date_str is None:
            date_str = datetime.now().strftime('%Y%m%d')

        if top_n is None:
            top_n = cfg.POOL_SIZE

        logger.info(f"{'='*60}")
        logger.info(f"长期持有买入池生成 - {date_str}")
        logger.info(f"{'='*60}")

        start_time = time.time()

        # 1. 全市场过滤
        logger.info("\n[1/5] 执行全市场过滤...")
        filter_result = self.market_filter.filter_market()

        if filter_result.filtered_count == 0:
            logger.error("没有股票通过初步过滤")
            return pd.DataFrame()

        # 获取通过筛选的股票代码
        ts_codes = filter_result.passed_stocks['ts_code'].tolist()
        names_map = filter_result.passed_stocks.set_index('ts_code')['name'].to_dict()

        logger.info(f"通过筛选: {len(ts_codes)} 只股票")

        # 2. 批量获取历史数据（并发优化）
        logger.info("\n[2/5] 获取历史行情数据（并发模式）...")
        end_date = date_str
        start_date = (pd.to_datetime(end_date) - pd.Timedelta(days=365 * cfg.HOLDING_PERIOD_YEARS[0])).strftime('%Y%m%d')

        # 计算数据时间范围（用于技术分析）
        lookback_years = 3
        hist_start = (pd.to_datetime(end_date) - pd.Timedelta(days=365 * lookback_years)).strftime('%Y%m%d')

        # 去重股票代码
        ts_codes = list(dict.fromkeys(ts_codes).keys())

        stock_data = {}
        failed_codes = []

        # 使用线程池并发获取（10线程）
        max_workers = min(10, len(ts_codes))

        def fetch_and_process(ts_code):
            """获取并处理单只股票数据"""
            try:
                df = self.fetcher.get_daily_data(ts_code, hist_start, end_date)

                if not df.empty and len(df) >= 60:
                    return ts_code, df, None
                else:
                    return ts_code, None, "数据不足"
            except Exception as e:
                return ts_code, None, str(e)

        logger.info(f"  开始并发获取 {len(ts_codes)} 只股票（10线程）...")

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # 使用 map 并发获取
            results = list(executor.map(fetch_and_process, ts_codes))

        # 调试：检查结果长度
        logger.info(f"  收集到 {len(results)} 个结果（输入 {len(ts_codes)} 只股票）")

        # 处理结果（严格去重）
        processed_codes = set()  # 跟踪已处理的代码
        for ts_code, df, error in results:
            if ts_code not in processed_codes:  # 只处理每个代码一次
                processed_codes.add(ts_code)
                if df is not None and not df.empty:
                    stock_data[ts_code] = df
                else:
                    failed_codes.append((ts_code, error))
        for ts_code, df, error in results:
            if df is not None and not df.empty:
                stock_data[ts_code] = df
            else:
                failed_codes.append((ts_code, error))

        # 确保结果唯一（去重）
        logger.info(f"成功获取: {len(stock_data)} 只股票（去重后）")
        if failed_codes:
            logger.info(f"失败: {len(failed_codes)} 只股票")

        # 3. 综合评分
        logger.info("\n[3/5] 执行综合评分...")

        results = []

        for ts_code, df in stock_data.items():
            try:
                name = names_map.get(ts_code, "")

                # 3.1 基本面分析
                fundamental_res = self.fundamental_analyzer.analyze(ts_code, name)

                # 如果基本面Gate没过，跳过
                if not fundamental_res.pass_gate:
                    continue

                # 3.2 计算技术指标
                df = TechnicalAnalyzer.calculate_all_indicators(df)
                df = TechnicalAnalyzer.calculate_ma(df, [5, 10, 20, 30, 60, 120])

                # 3.3 综合评分
                ranking_res = self.ranking_engine.score(ts_code, df, fundamental_res)

                # 3.4 转换结果
                result_dict = {
                    'ts_code': ts_code,
                    'name': name,
                    'total_score': round(ranking_res.total_score, 1),
                    'fundamental_score': round(ranking_res.sub_scores.get('fundamental', 0), 1),
                    'trend_score': round(ranking_res.sub_scores.get('trend', 0), 1),
                    'position_score': round(ranking_res.sub_scores.get('position', 0), 1),
                    'risk_penalty': round(ranking_res.sub_scores.get('risk_penalty', 0), 1),
                    'action': ranking_res.action,
                    'target_weight': ranking_res.target_weight,
                    'reasons': " | ".join(ranking_res.top_reasons),
                    'close': df.iloc[-1]['close'],
                    'signals': ranking_res.signals,
                    'sub_scores': ranking_res.sub_scores,
                }

                # 添加基本面指标
                if not fundamental_res.is_partial:
                    result_dict.update({
                        'roe': fundamental_res.raw_metrics.get('roe', {}).get('avg_3y'),
                        'gross_margin': fundamental_res.raw_metrics.get('gross_margin', {}).get('avg'),
                        'debt_ratio': fundamental_res.raw_metrics.get('debt_ratio', {}).get('latest'),
                        'profit_growth': fundamental_res.raw_metrics.get('profit_growth', {}).get('avg'),
                    })

                results.append(result_dict)

            except Exception as e:
                logger.warning(f"{ts_code} 评分失败: {e}")

        logger.info(f"完成评分: {len(results)} 只股票")

        # 4. 排序
        logger.info("\n[4/5] 排序...")
        df_results = pd.DataFrame(results)

        if df_results.empty:
            logger.warning("没有有效的评分结果")
            return pd.DataFrame()

        df_results = df_results.sort_values('total_score', ascending=False).reset_index(drop=True)

        # 5. 输出Top N
        logger.info(f"\n[5/5] 输出 Top {top_n}")
        df_top = df_results.head(top_n).copy()
        df_top['rank'] = range(1, len(df_top) + 1)
        df_top['buy_date'] = date_str
        df_top['pool_date'] = date_str

        # 计算耗时
        elapsed = time.time() - start_time
        logger.info(f"\n总耗时: {elapsed:.1f} 秒")

        # 打印Top 10
        self._print_top(df_top)

        return df_results, df_top

    def _print_top(self, df: pd.DataFrame):
        """打印Top N股票"""
        print("\n" + "="*80)
        print(f"Top {len(df)} 长期持有买入池")
        print("="*80)
        print(f"{'排名':<6} {'代码':<12} {'名称':<12} {'总分':<8} {'基本面':<8} {'趋势':<8} {'位置':<8} {'操作':<8} {'理由'}")
        print("-"*80)

        for _, row in df.iterrows():
            reasons = row['reasons'][:40] + "..." if len(str(row['reasons'])) > 40 else row['reasons']
            print(f"{row['rank']:<6} {row['ts_code']:<12} {row['name']:<12} "
                  f"{row['total_score']:<8} {row['fundamental_score']:<8} "
                  f"{row['trend_score']:<8} {row['position_score']:<8} "
                  f"{row['action']:<8} {reasons}")

        print("="*80 + "\n")

    def save_results(self, df_results: pd.DataFrame, df_top: pd.DataFrame, date_str: str):
        """
        保存结果到文件

        Args:
            df_results: 全量结果
            df_top: Top N结果
            date_str: 日期
        """
        date_dir = os.path.join(cfg.LONG_TERM_DIR, date_str)
        os.makedirs(date_dir, exist_ok=True)

        # 保存Top N
        top_csv = os.path.join(date_dir, 'top10.csv')
        top_json = os.path.join(date_dir, 'top10.json')

        df_top.to_csv(top_csv, index=False, encoding='utf-8-sig')
        with open(top_json, 'w', encoding='utf-8') as f:
            json.dump(df_top.to_dict('records'), f, ensure_ascii=False, indent=2)

        logger.info(f"Top N 结果已保存: {date_dir}")

        # 保存全量
        full_csv = os.path.join(date_dir, 'ranking_full.csv')
        full_json = os.path.join(date_dir, 'ranking_full.json')

        df_results.to_csv(full_csv, index=False, encoding='utf-8-sig')
        with open(full_json, 'w', encoding='utf-8') as f:
            json.dump(df_results.to_dict('records'), f, ensure_ascii=False, indent=2)

        return date_dir

    def send_report(self, df_top: pd.DataFrame, date_str: str, attachment_path: str = None):
        """
        发送报告邮件

        Args:
            df_top: Top N结果
            date_str: 日期
            attachment_path: 附件路径
        """
        try:
            self.mailer.send_report(date_str, df_top, attachment_path)
            logger.info("邮件发送成功")
        except Exception as e:
            logger.error(f"邮件发送失败: {e}")

    def run(self, date_str: str = None, top_n: int = None, send_email: bool = False):
        """
        运行完整流程

        Args:
            date_str: 日期
            top_n: Top N数量
            send_email: 是否发送邮件
        """
        try:
            # 生成买入池
            df_results, df_top = self.generate_pool(date_str, top_n)

            if df_results.empty or df_top.empty:
                logger.warning("没有生成有效的买入池")
                return

            # 保存结果
            date_str = df_top['pool_date'].iloc[0]
            output_dir = self.save_results(df_results, df_top, date_str)

            # 发送邮件
            if send_email:
                attachment_path = os.path.join(output_dir, 'top10.csv')
                self.send_report(df_top, date_str, attachment_path)

            logger.info(f"\n完成！买入池已生成，共 {len(df_top)} 只股票")

        except Exception as e:
            logger.error(f"运行失败: {e}", exc_info=True)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="长期持有买入池生成系统")
    parser.add_argument('--date', type=str, help="分析日期 (YYYYMMDD)")
    parser.add_argument('--top', type=int, help="Top N数量")
    parser.add_argument('--output', type=str, help="输出目录")
    parser.add_argument('--email', action='store_true', help="发送邮件通知")
    parser.add_argument('--test', action='store_true', help="测试模式（使用小样本）")

    args = parser.parse_args()

    # 测试模式
    if args.test:
        logger.info("测试模式：使用小样本")
        cfg.POOL_SIZE = 3
        cfg.PERFORMANCE_CONFIG['batch_size'] = 10

    # 创建生成器
    generator = LongTermPoolGenerator()

    # 运行
    generator.run(
        date_str=args.date,
        top_n=args.top,
        send_email=args.email
    )


if __name__ == '__main__':
    main()
