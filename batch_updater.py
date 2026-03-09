#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
批量数据更新工具
支持批量更新股票数据、刷新缓存、运行历史回测
"""

import argparse
import logging
import os
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

import config
import config_extended as cfg
from data_fetcher import StockDataFetcher
from long_term_filter import MarketFilter

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('./logs/batch_updater.log', mode='a')
    ]
)
logger = logging.getLogger(__name__)


class BatchDataUpdater:
    """批量数据更新器"""

    def __init__(self):
        """初始化批量更新器"""
        self.fetcher = StockDataFetcher(config.TUSHARE_TOKEN)
        self.market_filter = MarketFilter(self.fetcher)

    def batch_update_stock_data(
        self,
        ts_codes: List[str],
        start_date: str,
        end_date: str,
        batch_size: int = None
    ) -> Dict[str, Any]:
        """
        批量更新股票数据

        Args:
            ts_codes: 股票代码列表
            start_date: 开始日期
            end_date: 结束日期
            batch_size: 每批大小

        Returns:
            Dict: 更新结果
        """
        if batch_size is None:
            batch_size = cfg.PERFORMANCE_CONFIG.get('batch_size', 100)

        results = {
            'total': len(ts_codes),
            'success': 0,
            'failed': 0,
            'failed_codes': [],
            'elapsed_time': 0,
        }

        logger.info(f"开始批量更新，共 {len(ts_codes)} 只股票，每批 {batch_size} 只")

        start_time = time.time()

        # 分批处理
        for i in range(0, len(ts_codes), batch_size):
            batch = ts_codes[i:i + batch_size]
            batch_num = (i // batch_size) + 1
            total_batches = (len(ts_codes) + batch_size - 1) // batch_size

            logger.info(f"处理批次 {batch_num}/{total_batches}...")

            for idx, ts_code in enumerate(batch):
                try:
                    # 获取数据（会自动缓存）
                    df = self.fetcher.get_daily_data(ts_code, start_date, end_date)

                    if not df.empty:
                        results['success'] += 1
                    else:
                        results['failed'] += 1
                        results['failed_codes'].append(ts_code)

                except Exception as e:
                    results['failed'] += 1
                    results['failed_codes'].append(ts_code)
                    logger.warning(f"{ts_code} 更新失败: {e}")

        results['elapsed_time'] = time.time() - start_time

        logger.info(f"批量更新完成：成功 {results['success']}, 失败 {results['failed']}, 耗时 {results['elapsed_time']:.1f} 秒")

        return results

    def refresh_cache(self, cache_dir: str = None) -> Dict[str, Any]:
        """
        刷新缓存（删除旧缓存文件）

        Args:
            cache_dir: 缓存目录

        Returns:
            Dict: 刷新结果
        """
        if cache_dir is None:
            cache_dir = cfg.CACHE_DIR

        results = {
            'deleted_count': 0,
            'total_size_mb': 0,
        }

        if not os.path.exists(cache_dir):
            logger.warning(f"缓存目录不存在: {cache_dir}")
            return results

        logger.info(f"开始清理缓存目录: {cache_dir}")

        # 遍历缓存文件
        for filename in os.listdir(cache_dir):
            if filename.endswith('.pkl'):
                filepath = os.path.join(cache_dir, filename)

                # 检查文件年龄
                file_time = datetime.fromtimestamp(os.path.getmtime(filepath))
                age_days = (datetime.now() - file_time).days

                # 删除超过指定天数的缓存
                max_age = cfg.PERFORMANCE_CONFIG.get('cache_expire_hours', 24) / 24
                if age_days > max_age:
                    try:
                        file_size = os.path.getsize(filepath)
                        os.remove(filepath)
                        results['deleted_count'] += 1
                        results['total_size_mb'] += file_size / 1024 / 1024
                    except Exception as e:
                        logger.warning(f"删除缓存失败 {filename}: {e}")

        logger.info(f"缓存清理完成：删除 {results['deleted_count']} 个文件，释放 {results['total_size_mb']:.2f} MB")

        return results

    def refresh_all_market(self) -> Dict[str, Any]:
        """
        刷新全市场股票列表

        Returns:
            Dict: 刷新结果
        """
        logger.info("开始刷新全市场股票列表...")

        start_time = time.time()

        try:
            # 获取全市场股票
            all_stocks = self.market_filter.get_all_stocks()

            elapsed = time.time() - start_time

            result = {
                'success': True,
                'total_stocks': len(all_stocks),
                'elapsed_time': elapsed,
            }

            logger.info(f"全市场刷新完成：{len(all_stocks)} 只股票，耗时 {elapsed:.1f} 秒")

            return result

        except Exception as e:
            logger.error(f"全市场刷新失败: {e}")
            return {
                'success': False,
                'error': str(e),
            }

    def batch_run_backtest(
        self,
        start_dates: List[str],
        end_date: str = None,
        output_dir: str = None
    ) -> List[Dict[str, Any]]:
        """
        批量运行历史回测

        Args:
            start_dates: 多个起始日期
            end_date: 结束日期
            output_dir: 输出目录

        Returns:
            List: 回测结果列表
        """
        if end_date is None:
            end_date = datetime.now().strftime('%Y%m%d')

        if output_dir is None:
            output_dir = './backtest_reports/batch'

        os.makedirs(output_dir, exist_ok=True)

        results = []
        logger.info(f"开始批量回测，共 {len(start_dates)} 个起始日期")

        for idx, start_date in enumerate(start_dates, 1):
            logger.info(f"\n[{idx}/{len(start_dates)}] 回测 {start_date} ~ {end_date}")

            try:
                from backtest_long_term import LongTermBacktester
                backtester = LongTermBacktester()

                result = backtester.backtest(start_date, end_date)
                results.append({
                    'start_date': start_date,
                    'end_date': end_date,
                    'success': True,
                    'result': result,
                })

            except Exception as e:
                logger.error(f"回测失败 {start_date}: {e}")
                results.append({
                    'start_date': start_date,
                    'end_date': end_date,
                    'success': False,
                    'error': str(e),
                })

        return results

    def generate_update_summary(self, results: List[Dict[str, Any]]) -> str:
        """
        生成更新摘要

        Args:
            results: 更新结果列表

        Returns:
            str: 摘要文本
        """
        total_success = sum(r.get('success', 0) for r in results)
        total_failed = sum(r.get('failed', 0) for r in results)
        total_elapsed = sum(r.get('elapsed_time', 0) for r in results)

        summary = f"""
批量更新摘要
{'='*40}
成功更新: {total_success} 个
失败更新: {total_failed} 个
总耗时: {total_elapsed:.1f} 秒
{'='*40}
"""
        return summary


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="批量数据更新工具")

    subparsers = parser.add_subparsers(dest='command', help='可用命令')

    # 更新股票数据
    update_parser = subparsers.add_parser('update', help='批量更新股票数据')
    update_parser.add_argument('--codes', type=str, help='股票代码文件路径')
    update_parser.add_argument('--start', type=str, help='开始日期 YYYYMMDD')
    update_parser.add_argument('--end', type=str, help='结束日期 YYYYMMDD')
    update_parser.add_argument('--batch', type=int, help='每批大小')

    # 刷新缓存
    cache_parser = subparsers.add_parser('cache', help='刷新缓存')
    cache_parser.add_argument('--dir', type=str, help='缓存目录')

    # 刷新全市场
    market_parser = subparsers.add_parser('market', help='刷新全市场股票列表')

    # 批量回测
    backtest_parser = subparsers.add_parser('backtest', help='批量运行回测')
    backtest_parser.add_argument('--starts', type=str, help='起始日期列表（逗号分隔）')
    backtest_parser.add_argument('--end', type=str, help='结束日期 YYYYMMDD')
    backtest_parser.add_argument('--output', type=str, help='输出目录')

    args = parser.parse_args()

    updater = BatchDataUpdater()

    if args.command == 'update':
        if args.codes:
            df_codes = pd.read_csv(args.codes)
            codes = df_codes['ts_code'].tolist()
        else:
            # 从全市场获取
            filter_result = updater.market_filter.filter_market()
            codes = filter_result.passed_stocks['ts_code'].tolist()

        results = updater.batch_update_stock_data(
            codes,
            args.start or '20200101',
            args.end or datetime.now().strftime('%Y%m%d'),
            args.batch
        )
        print(updater.generate_update_summary([results]))

    elif args.command == 'cache':
        results = updater.refresh_cache(args.dir)

    elif args.command == 'market':
        results = updater.refresh_all_market()

    elif args.command == 'backtest':
        starts = args.starts.split(',') if args.starts else []
        results = updater.batch_run_backtest(starts, args.end, args.output)

    else:
        parser.print_help()


if __name__ == '__main__':
    main()
