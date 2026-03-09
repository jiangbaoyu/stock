#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全市场股票过滤模块
功能：从全A股中筛选符合长期持有条件的股票
"""

import pandas as pd
import numpy as np
import re
import logging
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import List, Set, Tuple, Optional

import config_extended as cfg
from data_fetcher import StockDataFetcher

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class FilterResult:
    """过滤结果"""
    total_stocks: int      # 全市场总数
    filtered_count: int     # 过滤后数量
    excluded_count: int     # 被排除数量
    passed_stocks: pd.DataFrame  # 通过筛选的股票
    exclusion_details: dict   # 排除原因统计


class MarketFilter:
    """全市场股票过滤器"""

    def __init__(self, fetcher: StockDataFetcher):
        """
        初始化过滤器

        Args:
            fetcher: 数据获取器
        """
        self.fetcher = fetcher
        self.st_keywords = cfg.ST_KEYWORDS
        self.kcb_prefixes = cfg.KCB_PREFIXES
        self.bse_prefixes = cfg.BSE_PREFIXES
        self.filter_rules = cfg.FILTER_RULES

    def get_all_stocks(self) -> pd.DataFrame:
        """
        获取全市场股票列表

        Returns:
            DataFrame: 包含所有A股的股票信息
        """
        logger.info("正在获取全市场股票列表...")

        # 使用 Tushare 或 AkShare 获取
        try:
            df = self.fetcher.get_stock_basic()
            if df.empty:
                logger.warning("Tushare 获取失败，尝试 AkShare...")
                df = self._get_from_akshare()
        except Exception as e:
            logger.error(f"获取股票列表失败: {e}")
            # 尝试降级方案
            df = self._get_from_akshare()

        if df.empty:
            logger.error("无法获取股票列表")
            return pd.DataFrame()

        logger.info(f"获取到 {len(df)} 只股票")
        return df

    def _get_from_akshare(self) -> pd.DataFrame:
        """从 AkShare 获取股票列表（降级方案）"""
        try:
            import akshare as ak
            df = ak.stock_zh_a_spot_em()
            df.columns = ['code', 'name', 'price', 'change', 'change_pct', 'volume', 'amount', 'amplitude',
                         'highest', 'lowest', 'open', 'prev_close', 'turnover', 'pe', 'pe_ttm', 'pb', 'ps',
                         'ps_ttm', 'dv_ratio', 'dv_ttm', 'total_share', 'float_share', 'free_share', 'total_asset',
                         'liability', 'mkt_cap', 'nmc', 'turnover_rate']

            # 提取股票代码并添加后缀
            df['ts_code'] = df['code'].apply(self._convert_to_ts_code)
            df['industry'] = df.get('industry', '')
            df['list_date'] = pd.to_datetime('now')  # AkShare没有上市日期，使用当前时间

            return df[['ts_code', 'code', 'name', 'industry', 'list_date', 'price', 'pe', 'pb', 'mkt_cap']]

        except Exception as e:
            logger.error(f"AkShare 获取股票列表失败: {e}")
            return pd.DataFrame()

    def _convert_to_ts_code(self, code: str) -> str:
        """将股票代码转换为 ts_code 格式"""
        code = str(code)
        if code.startswith('6'):
            return f"{code}.SH"
        elif code.startswith('0') or code.startswith('3'):
            return f"{code}.SZ"
        elif code.startswith('4') or code.startswith('8'):
            return f"{code}.BJ"
        return code

    def filter_market(self, df: pd.DataFrame = None) -> FilterResult:
        """
        执行全市场过滤

        Args:
            df: 股票列表，如果为None则自动获取

        Returns:
            FilterResult: 过滤结果
        """
        if df is None:
            df = self.get_all_stocks()

        if df.empty:
            return FilterResult(0, 0, 0, pd.DataFrame(), {})

        total_count = len(df)
        logger.info(f"开始过滤，初始股票数量: {total_count}")

        # 统计排除原因
        exclusion_details = {
            'ST股票': 0,
            '科创板': 0,
            '北交所': 0,
            '停牌股': 0,
            '新股': 0,
            '市值过小': 0,
        }

        # 初始过滤标志
        df['_passed'] = True
        df['_exclude_reason'] = ''

        # 1. 排除ST股票
        if self.filter_rules['exclude_st']:
            # 使用正则表达式，但转义特殊字符
            escaped_keywords = [re.escape(kw) for kw in self.st_keywords]
            pattern = '|'.join(escaped_keywords)
            df['_passed'] = df['_passed'] & ~df['name'].str.contains(pattern, na=False, regex=True)
            st_count = df[(df['_passed'] == False) & (df['_exclude_reason'] == '')].shape[0]
            df.loc[df['_passed'] == False, '_exclude_reason'] = 'ST股票'
            exclusion_details['ST股票'] = st_count
            logger.info(f"排除ST股票: {st_count}只")

        # 2. 排除科创板
        if self.filter_rules['exclude_kcb']:
            df['_passed'] = df['_passed'] & ~df['ts_code'].str[:3].isin(self.kcb_prefixes)
            kcb_count = df[(df['_passed'] == False) & (df['_exclude_reason'] == '')].shape[0]
            df.loc[df['_passed'] == False, '_exclude_reason'] = '科创板'
            exclusion_details['科创板'] = kcb_count
            logger.info(f"排除科创板: {kcb_count}只")

        # 3. 排除北交所
        if self.filter_rules['exclude_bse']:
            df['_passed'] = df['_passed'] & ~df['ts_code'].str[:1].isin(self.bse_prefixes)
            bse_count = df[(df['_passed'] == False) & (df['_exclude_reason'] == '')].shape[0]
            df.loc[df['_passed'] == False, '_exclude_reason'] = '北交所'
            exclusion_details['北交所'] = bse_count
            logger.info(f"排除北交所: {bse_count}只")

        # 4. 排除停牌股（需要获取实时数据）
        if self.filter_rules['exclude_suspended']:
            suspended_count = self._filter_suspended(df)
            if suspended_count > 0:
                suspended_mask = df['_passed'] == False
                df.loc[suspended_mask & (df['_exclude_reason'] == ''), '_exclude_reason'] = '停牌股'
                exclusion_details['停牌股'] += suspended_count
                logger.info(f"排除停牌股: {suspended_count}只")

        # 5. 排除新股（上市不满1年）
        if self.filter_rules['exclude_new']:
            df['list_date'] = pd.to_datetime(df.get('list_date', datetime.now()))
            one_year_ago = datetime.now() - timedelta(days=365)
            df['_passed'] = df['_passed'] & (df['list_date'] <= one_year_ago)
            new_count = df[(df['_passed'] == False) & (df['_exclude_reason'] == '')].shape[0]
            df.loc[df['_passed'] == False, '_exclude_reason'] = '新股'
            exclusion_details['新股'] = new_count
            logger.info(f"排除新股: {new_count}只")

        # 6. 市值过滤
        min_cap = self.filter_rules.get('min_market_cap')
        if min_cap and 'mkt_cap' in df.columns:
            df['_passed'] = df['_passed'] & (df['mkt_cap'] >= min_cap)
            cap_count = df[(df['_passed'] == False) & (df['_exclude_reason'] == '')].shape[0]
            df.loc[df['_passed'] == False, '_exclude_reason'] = '市值过小'
            exclusion_details['市值过小'] = cap_count
            logger.info(f"排除市值过小: {cap_count}只")

        # 统计结果
        passed_df = df[df['_passed']].copy()
        excluded_count = total_count - len(passed_df)

        # 确保必要的列存在
        required_cols = ['ts_code', 'name', 'list_date']
        optional_cols = ['code', 'industry', 'price', 'pe', 'pb', 'mkt_cap']

        # 添加缺失的可选列
        for col in optional_cols:
            if col not in passed_df.columns:
                passed_df[col] = ''

        # 选择输出列
        output_cols = required_cols + optional_cols
        result = FilterResult(
            total_stocks=total_count,
            filtered_count=len(passed_df),
            excluded_count=excluded_count,
            passed_stocks=passed_df[output_cols],
            exclusion_details=exclusion_details
        )

        # 打印过滤结果
        self._print_filter_result(result)

        return result

    def _filter_suspended(self, df: pd.DataFrame) -> int:
        """
        过滤停牌股

        Args:
            df: 股票列表

        Returns:
            int: 被排除的停牌股数量
        """
        # AkShare 的 spot 数据中，停牌股票价格可能为空或特定值
        if 'price' in df.columns:
            suspended_mask = df['price'].isna() | (df['price'] == 0)
            count = suspended_mask.sum()
            df.loc[suspended_mask, '_passed'] = False
            return count
        return 0

    def _print_filter_result(self, result: FilterResult):
        """打印过滤结果"""
        print("\n" + "="*60)
        print(f"全市场过滤结果")
        print("="*60)
        print(f"{'统计项':<15} {'数量':<10} {'占比':<10}")
        print("-"*60)
        print(f"{'全市场总数':<15} {result.total_stocks:<10} {'100%':<10}")

        for reason, count in result.exclusion_details.items():
            if count > 0:
                pct = count / result.total_stocks * 100
                print(f"{'- ' + reason:<13} {count:<10} {pct:.1f}%")

        print("-"*60)
        print(f"{'通过筛选':<15} {result.filtered_count:<10} {result.filtered_count/result.total_stocks*100:.1f}%")
        print("="*60 + "\n")

    def get_stock_batch(self, ts_codes: List[str], batch_size: int = 100) -> List[List[str]]:
        """
        将股票代码分批

        Args:
            ts_codes: 股票代码列表
            batch_size: 每批大小

        Returns:
            List[List[str]]: 分批后的股票代码列表
        """
        return [ts_codes[i:i + batch_size] for i in range(0, len(ts_codes), batch_size)]

    def get_filtered_codes(self) -> List[str]:
        """
        获取过滤后的股票代码列表

        Returns:
            List[str]: 股票代码列表
        """
        result = self.filter_market()
        return result.passed_stocks['ts_code'].tolist()


if __name__ == '__main__':
    # 测试代码
    import config
    fetcher = StockDataFetcher(config.TUSHARE_TOKEN)
    market_filter = MarketFilter(fetcher)

    # 执行过滤
    result = market_filter.filter_market()

    # 打印前10只通过的股票
    print("前10只通过筛选的股票:")
    print(result.passed_stocks.head(10))
