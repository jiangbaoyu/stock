#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
性能优化模块
实现多线程数据获取、缓存优化、并行计算
"""

import concurrent.futures
import threading
import time
from functools import wraps
from typing import List, Dict, Any, Callable, Optional
import hashlib

import config_extended as cfg
from data_fetcher import StockDataFetcher


# 线程本地存储
_local = threading.local()


def timer(func):
    """计时装饰器"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.time()
        result = func(*args, **kwargs)
        elapsed = time.time() - start
        return result, elapsed
    return wrapper


def cache_key(*args, **kwargs) -> str:
    """生成缓存键"""
    key_str = str(args) + str(sorted(kwargs.items()))
    return hashlib.md5(key_str.encode()).hexdigest()


class ThreadSafeFetcher:
    """线程安全的数据获取器"""

    def __init__(self, token: str):
        """
        初始化

        Args:
            token: Tushare Token
        """
        self.token = token
        self.lock = threading.Lock()
        self._init_connection()

    def _init_connection(self):
        """初始化连接（每个线程独立）"""
        if not hasattr(_local, 'connection'):
            import tushare as ts
            _local.connection = ts.pro_api(self.token)
            _local.last_init = time.time()

    @property
    def pro(self):
        """获取pro连接"""
        # 每5分钟重新初始化连接
        if time.time() - _local.last_init > 300:
            self._init_connection()
        return _local.connection

    def get_daily_data_threadsafe(
        self,
        ts_code: str,
        start_date: str,
        end_date: str
    ):
        """
        线程安全的日线数据获取

        Args:
            ts_code: 股票代码
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            DataFrame: 日线数据
        """
        with self.lock:
            fetcher = StockDataFetcher(self.token)
            return fetcher.get_daily_data(ts_code, start_date, end_date)


class ParallelDataFetcher:
    """并行数据获取器"""

    def __init__(self, max_workers: int = None):
        """
        初始化并行获取器

        Args:
            max_workers: 最大线程数
        """
        self.max_workers = max_workers or cfg.PERFORMANCE_CONFIG.get('max_workers', 10)
        self.fetcher = ThreadSafeFetcher(config.TUSHARE_TOKEN)

    def fetch_batch(
        self,
        ts_codes: List[str],
        start_date: str,
        end_date: str,
        batch_size: int = None
    ) -> Dict[str, Any]:
        """
        批量并行获取数据

        Args:
            ts_codes: 股票代码列表
            start_date: 开始日期
            end_date: 结束日期
            batch_size: 每批大小

        Returns:
            Dict: 获取结果
        """
        if batch_size is None:
            batch_size = cfg.PERFORMANCE_CONFIG.get('batch_size', 100)

        results = {
            'total': len(ts_codes),
            'success': 0,
            'failed': 0,
            'data': {},
            'errors': [],
        }

        logger.info(f"开始并行获取数据：{len(ts_codes)} 只股票，{self.max_workers} 线程")

        start_time = time.time()

        # 使用线程池并行获取
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交所有任务
            future_to_code = {
                executor.submit(
                    self.fetcher.get_daily_data_threadsafe,
                    ts_code,
                    start_date,
                    end_date
                ): ts_code
                for ts_code in ts_codes
            }

            # 处理完成的任务
            for future in concurrent.futures.as_completed(future_to_code):
                ts_code = future_to_code[future]
                try:
                    df = future.result()
                    if not df.empty:
                        results['data'][ts_code] = df
                        results['success'] += 1
                    else:
                        results['failed'] += 1
                        results['errors'].append(f"{ts_code}: 数据为空")

                except Exception as e:
                    results['failed'] += 1
                    results['errors'].append(f"{ts_code}: {str(e)}")

        elapsed = time.time() - start_time

        logger.info(f"并行获取完成：成功 {results['success']}, 失败 {results['failed']}, "
                   f"耗时 {elapsed:.1f} 秒")

        results['elapsed_time'] = elapsed

        return results

    def fetch_fundamental_batch(
        self,
        ts_codes: List[str]
    ) -> Dict[str, Any]:
        """
        批量并行获取基本面数据

        Args:
            ts_codes: 股票代码列表

        Returns:
            Dict: 获取结果
        """
        results = {
            'total': len(ts_codes),
            'success': 0,
            'failed': 0,
            'data': {},
        }

        start_time = time.time()

        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_code = {
                executor.submit(self._fetch_fundamental_single, ts_code): ts_code
                for ts_code in ts_codes
            }

            for future in concurrent.futures.as_completed(future_to_code):
                ts_code = future_to_code[future]
                try:
                    fetcher = StockDataFetcher(config.TUSHARE_TOKEN)
                    df = fetcher.get_fina_indicator(ts_code)

                    if not df.empty:
                        results['data'][ts_code] = df
                        results['success'] += 1
                    else:
                        results['failed'] += 1

                except Exception as e:
                    results['failed'] += 1

        elapsed = time.time() - start_time

        logger.info(f"基本面批量获取完成：{results['success']}/{results['total']}，"
                   f"耗时 {elapsed:.1f} 秒")

        results['elapsed_time'] = elapsed

        return results

    def _fetch_fundamental_single(self, ts_code: str):
        """获取单只股票的基本面（用于并行）"""
        fetcher = StockDataFetcher(config.TUSHARE_TOKEN)
        return fetcher.get_fina_indicator(ts_code)


class CacheOptimizer:
    """缓存优化器"""

    @staticmethod
    def clean_old_cache(cache_dir: str = None, max_age_hours: int = 24) -> Dict[str, int]:
        """
        清理旧缓存

        Args:
            cache_dir: 缓存目录
            max_age_hours: 最大缓存时间（小时）

        Returns:
            Dict: 清理结果
        """
        import os
        from datetime import datetime, timedelta

        if cache_dir is None:
            cache_dir = cfg.CACHE_DIR

        if not os.path.exists(cache_dir):
            return {'deleted': 0, 'total_size': 0}

        results = {'deleted': 0, 'total_size': 0}

        for filename in os.listdir(cache_dir):
            if filename.endswith('.pkl'):
                filepath = os.path.join(cache_dir, filename)
                file_time = datetime.fromtimestamp(os.path.getmtime(filepath))
                age_hours = (datetime.now() - file_time).total_seconds() / 3600

                if age_hours > max_age_hours:
                    try:
                        file_size = os.path.getsize(filepath)
                        os.remove(filepath)
                        results['deleted'] += 1
                        results['total_size'] += file_size
                    except Exception as e:
                        logger.warning(f"删除缓存失败 {filename}: {e}")

        logger.info(f"缓存清理完成：删除 {results['deleted']} 个文件，"
                   f"释放 {results['total_size'] / 1024:.1f} KB")

        return results


def benchmark_performance(
    num_stocks: int = 100,
    num_threads_list: List[int] = [1, 5, 10, 20]
):
    """
        性能基准测试

    Args:
        num_stocks: 测试股票数量
        num_threads_list: 线程数列表
    """
    print("\n性能基准测试")
    print("="*60)

    # 生成测试代码列表
    import config
    df = StockDataFetcher(config.TUSHARE_TOKEN).get_stock_basic()
    test_codes = df.head(num_stocks)['ts_code'].tolist() if not df.empty else []

    start_date = '20240101'
    end_date = '20241231'

    results = []

    for num_threads in num_threads_list:
        fetcher = ParallelDataFetcher(max_workers=num_threads)
        _, elapsed = fetcher.fetch_batch(test_codes, start_date, end_date)

        results.append({
            'num_threads': num_threads,
            'elapsed': elapsed,
            'throughput': num_stocks / elapsed if elapsed > 0 else 0,
        })

    # 打印结果
    print(f"\n测试配置: {num_stocks} 只股票, {start_date} ~ {end_date}")
    print(f"{'线程数':<10} {'耗时(秒)':<15} {'吞吐量(只/秒)':<15}")
    print("-"*60)

    for result in results:
        print(f"{result['num_threads']:<10} {result['elapsed']:<15.2f} {result['throughput']:<15.2f}")

    print("="*60)


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="性能优化工具")
    parser.add_argument('--benchmark', type=int, help="运行基准测试（指定股票数）")
    parser.add_argument('--clean-cache', action='store_true', help="清理旧缓存")
    parser.add_argument('--max-age', type=int, help="最大缓存时间（小时）")

    args = parser.parse_args()

    if args.benchmark:
        benchmark_performance(args.benchmark)

    elif args.clean_cache:
        max_age = args.max_age or cfg.PERFORMANCE_CONFIG.get('cache_expire_hours', 24)
        CacheOptimizer.clean_old_cache(max_age_hours=max_age)

    else:
        parser.print_help()


if __name__ == '__main__':
    main()
