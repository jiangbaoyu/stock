#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全市场过滤模块单元测试
"""

import pytest
import pandas as pd
from unittest.mock import Mock, patch, MagicMock

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from long_term_filter import MarketFilter, FilterResult


@pytest.fixture
def mock_fetcher():
    """模拟数据获取器"""
    fetcher = Mock()
    return fetcher


@pytest.fixture
def sample_stocks_df():
    """样本股票数据"""
    return pd.DataFrame({
        'ts_code': [
            '600519.SH', '000001.SZ', '300750.SZ',
            '688001.SH', '000002.SZ', '000001.ST',
        ],
        'code': ['600519', '000001', '300750', '688001', '000002', '000001'],
        'name': [
            '贵州茅台', '平安银行', '宁德时代',
            '科创板测试', '万科A', 'ST平安',
        ],
        'industry': ['食品饮料', '银行', '电气设备', '科创板', '房地产', '银行'],
        'list_date': pd.to_datetime(['2018-01-01', '2010-01-01', '2018-06-01',
                                       '2020-01-01', '2010-01-01', '2010-01-01']),
        'price': [1800, 15, 200, 50, 20, 10],
        'pe': [30, 5, 50, 100, 10, 0],
        'pb': [10, 0.5, 8, 15, 1, 0.5],
        'mkt_cap': [20000, 10000, 15000, 500, 5000, 100],
    })


@pytest.fixture
def market_filter(mock_fetcher, sample_stocks_df):
    """市场过滤器实例"""
    mock_fetcher.get_stock_basic.return_value = sample_stocks_df
    return MarketFilter(mock_fetcher)


class TestMarketFilter:
    """市场过滤器测试"""

    def test_init(self, mock_fetcher):
        """测试初始化"""
        filter = MarketFilter(mock_fetcher)
        assert filter.fetcher == mock_fetcher
        assert filter.st_keywords == ['ST', '*ST', 'SST', 'S*ST']
        assert filter.kcb_prefixes == ['688', '689']

    def test_get_all_stocks(self, market_filter, sample_stocks_df):
        """测试获取全市场股票"""
        result = market_filter.get_all_stocks()
        assert isinstance(result, pd.DataFrame)
        assert len(result) == len(sample_stocks_df)

    def test_filter_market(self, market_filter):
        """测试市场过滤"""
        result = market_filter.filter_market()

        assert isinstance(result, FilterResult)
        assert result.total_stocks == 6

        # ST股票应该被过滤
        assert '600519.SH' in result.passed_stocks['ts_code'].values  # 非ST
        assert '000001.ST' not in result.passed_stocks['ts_code'].values  # ST

        # 科创板应该被过滤
        assert '688001.SH' not in result.passed_stocks['ts_code'].values

    def test_exclude_st(self, market_filter):
        """测试ST股票过滤"""
        result = market_filter.filter_market()

        # 检查是否有ST股票通过
        st_passed = result.passed_stocks[result.passed_stocks['name'].str.contains('ST')]
        assert len(st_passed) == 0

    def test_exclude_kcb(self, market_filter):
        """测试科创板过滤"""
        result = market_filter.filter_market()

        # 检查是否有科创板股票通过
        kcb_passed = result.passed_stocks[result.passed_stocks['ts_code'].str.startswith('688')]
        assert len(kcb_passed) == 0

    def test_filter_result_structure(self, market_filter):
        """测试过滤结果结构"""
        result = market_filter.filter_market()

        assert hasattr(result, 'total_stocks')
        assert hasattr(result, 'filtered_count')
        assert hasattr(result, 'excluded_count')
        assert hasattr(result, 'passed_stocks')
        assert hasattr(result, 'exclusion_details')

    def test_exclusion_details(self, market_filter):
        """测试排除详情"""
        result = market_filter.filter_market()

        assert 'ST股票' in result.exclusion_details
        assert '科创板' in result.exclusion_details

        # ST应该至少1只
        assert result.exclusion_details['ST股票'] >= 1

        # 科创板应该至少1只
        assert result.exclusion_details['科创板'] >= 1

    def test_get_filtered_codes(self, market_filter):
        """测试获取过滤后的代码列表"""
        codes = market_filter.get_filtered_codes()

        assert isinstance(codes, list)
        assert '600519.SH' in codes
        assert '000001.SZ' in codes
        assert '000001.ST' not in codes

    def test_convert_to_ts_code(self, market_filter):
        """测试代码转换"""
        assert market_filter._convert_to_ts_code('600519') == '600519.SH'
        assert market_filter._convert_to_ts_code('000001') == '000001.SZ'
        assert market_filter._convert_to_ts_code('300750') == '300750.SZ'
        assert market_filter._convert_to_ts_code('830001') == '830001.BJ'


class TestFilterEdgeCases:
    """边界情况测试"""

    def test_empty_input(self, mock_fetcher):
        """测试空输入"""
        mock_fetcher.get_stock_basic.return_value = pd.DataFrame()
        filter = MarketFilter(mock_fetcher)

        result = filter.filter_market()
        assert result.total_stocks == 0
        assert result.filtered_count == 0

    def test_all_stocks(self, mock_fetcher):
        """测试全是ST股票"""
        mock_df = pd.DataFrame({
            'ts_code': ['000001.ST', '600000.ST'],
            'name': ['ST平安', 'ST浦发'],
            'industry': ['银行', '银行'],
            'list_date': pd.to_datetime(['2010-01-01', '2010-01-01']),
            'price': [10, 10],
            'pe': [5, 5],
            'pb': [0.5, 0.5],
            'mkt_cap': [1000, 1000],
        })
        mock_fetcher.get_stock_basic.return_value = mock_df

        filter = MarketFilter(mock_fetcher)
        result = filter.filter_market()

        assert result.filtered_count == 0

    def test_get_stock_batch(self, market_filter):
        """测试分批获取"""
        codes = list(range(250))
        batches = market_filter.get_stock_batch(codes, batch_size=100)

        assert len(batches) == 3
        assert len(batches[0]) == 100
        assert len(batches[1]) == 100
        assert len(batches[2]) == 50


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
