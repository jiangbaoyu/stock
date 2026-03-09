#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
长期基本面分析器单元测试
"""

import pytest
import pandas as pd
from unittest.mock import Mock, patch

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from long_term_analyzer import LongTermFundamentalAnalyzer, LongTermFundamentalResult


@pytest.fixture
def mock_fetcher():
    """模拟数据获取器"""
    return Mock()


@pytest.fixture
def analyzer(mock_fetcher):
    """分析器实例"""
    return LongTermFundamentalAnalyzer(mock_fetcher)


@pytest.fixture
def sample_financial_data():
    """样本财务数据"""
    return pd.DataFrame({
        'ts_code': ['600519.SH'] * 4,
        'end_date': pd.to_datetime(['2024-03-31', '2023-12-31', '2023-09-30', '2023-06-30']),
        'roe': [25.5, 24.8, 23.5, 22.1],
        'grossprofit_margin': [45.2, 44.5, 43.8, 42.5],
        'debt_to_assets': [28.5, 29.0, 30.5, 31.2],
        'netprofit_yoy': [15.2, 18.5, 20.1, 22.3],
        'operating_revenue': [500, 480, 460, 440],
        'n_income_attr_p': [200, 195, 190, 185],
    })


class TestLongTermFundamentalAnalyzer:
    """长期基本面分析器测试"""

    def test_init(self, analyzer):
        """测试初始化"""
        assert analyzer.fetcher is not None
        assert analyzer.max_score == 60

    def test_analyze_success(self, analyzer, mock_fetcher, sample_financial_data):
        """测试成功的分析"""
        mock_fetcher.get_fina_indicator.return_value = sample_financial_data

        result = analyzer.analyze('600519.SH', '贵州茅台')

        assert isinstance(result, LongTermFundamentalResult)
        assert result.ts_code == '600519.SH'
        assert result.name == '贵州茅台'
        assert result.pass_gate is True
        assert result.is_partial is False

    def test_analyze_empty_data(self, analyzer, mock_fetcher):
        """测试空数据"""
        mock_fetcher.get_fina_indicator.return_value = pd.DataFrame()

        result = analyzer.analyze('600519.SH', '贵州茅台')

        assert result.pass_gate is False
        assert result.is_partial is True
        assert '财务数据获取失败' in result.reasons

    def test_analyze_insufficient_data(self, analyzer, mock_fetcher):
        """测试数据不足"""
        # 只有2个季度的数据
        insufficient_data = pd.DataFrame({
            'ts_code': ['600519.SH'] * 2,
            'end_date': pd.to_datetime(['2024-03-31', '2023-12-31']),
            'roe': [25.5, 24.8],
            'grossprofit_margin': [45.2, 44.5],
            'debt_to_assets': [28.5, 29.0],
        })
        mock_fetcher.get_fina_indicator.return_value = insufficient_data

        result = analyzer.analyze('600519.SH', '贵州茅台')

        assert result.is_partial is True
        assert result.pass_gate is False

    def test_gate_pass_roe(self, analyzer, mock_fetcher, sample_financial_data):
        """测试ROE Gate通过"""
        mock_fetcher.get_fina_indicator.return_value = sample_financial_data

        result = analyzer.analyze('600519.SH', '贵州茅台')

        assert result.pass_gate is True
        # 3年平均ROE应该大于15%
        assert result.raw_metrics['roe']['avg_3y'] >= 15

    def test_gate_fail_roe(self, analyzer, mock_fetcher):
        """测试ROE Gate失败"""
        low_roe_data = pd.DataFrame({
            'ts_code': ['000001.SZ'] * 4,
            'end_date': pd.to_datetime(['2024-03-31', '2023-12-31', '2023-09-30', '2023-06-30']),
            'roe': [8.5, 7.8, 7.5, 7.1],
            'grossprofit_margin': [45.2, 44.5, 43.8, 42.5],
            'debt_to_assets': [28.5, 29.0, 30.5, 31.2],
        })
        mock_fetcher.get_fina_indicator.return_value = low_roe_data

        result = analyzer.analyze('000001.SZ', '测试股票')

        assert result.pass_gate is False
        assert 'ROE' in ' '.join(result.reasons)

    def test_quality_score(self, analyzer, mock_fetcher, sample_financial_data):
        """测试质量评分"""
        mock_fetcher.get_fina_indicator.return_value = sample_financial_data

        result = analyzer.analyze('600519.SH', '贵州茅台')

        assert 0 <= result.quality_score <= 60
        assert result.quality_score > 30  # 优质股票应该得分较高

    def test_sub_scores(self, analyzer, mock_fetcher, sample_financial_data):
        """测试分项得分"""
        mock_fetcher.get_fina_indicator.return_value = sample_financial_data

        result = analyzer.analyze('600519.SH', '贵州茅台')

        assert 'roe' in result.sub_scores
        assert 'growth' in result.sub_scores
        assert 'margin' in result.sub_scores
        assert 'debt' in result.sub_scores

    def test_reasons_generation(self, analyzer, mock_fetcher, sample_financial_data):
        """测试理由生成"""
        mock_fetcher.get_fina_indicator.return_value = sample_financial_data

        result = analyzer.analyze('600519.SH', '贵州茅台')

        assert len(result.reasons) > 0

    def test_batch_analyze(self, analyzer, mock_fetcher, sample_financial_data):
        """测试批量分析"""
        mock_fetcher.get_fina_indicator.return_value = sample_financial_data

        codes = ['600519.SH', '000001.SZ', '300750.SZ']
        names = {'600519.SH': '贵州茅台', '000001.SZ': '平安银行', '300750.SZ': '宁德时代'}

        results = analyzer.batch_analyze(codes, names)

        assert len(results) == 3
        assert all(isinstance(r, LongTermFundamentalResult) for r in results)

    def test_extract_metrics(self, analyzer, sample_financial_data):
        """测试指标提取"""
        metrics = analyzer._extract_metrics(sample_financial_data)

        assert 'roe' in metrics
        assert 'gross_margin' in metrics
        assert 'debt_ratio' in metrics
        assert 'profit_growth' in metrics


class TestScoringRules:
    """评分规则测试"""

    def test_roe_scoring(self, analyzer):
        """测试ROE评分"""
        assert analyzer._get_score_by_value(25, analyzer.score_rules['roe']) == 20
        assert analyzer._get_score_by_value(20, analyzer.score_rules['roe']) == 16
        assert analyzer._get_score_by_value(15, analyzer.score_rules['roe']) == 12
        assert analyzer._get_score_by_value(10, analyzer.score_rules['roe']) == 8
        assert analyzer._get_score_by_value(5, analyzer.score_rules['roe']) == 4
        assert analyzer._get_score_by_value(0, analyzer.score_rules['roe']) == 0

    def test_growth_scoring(self, analyzer):
        """测试增长性评分"""
        assert analyzer._get_score_by_value(30, analyzer.score_rules['growth']) == 15
        assert analyzer._get_score_by_value(20, analyzer.score_rules['growth']) == 12
        assert analyzer._get_score_by_value(10, analyzer.score_rules['growth']) == 8
        assert analyzer._get_score_by_value(0, analyzer.score_rules['growth']) == 0

    def test_margin_scoring(self, analyzer):
        """测试毛利率评分"""
        assert analyzer._get_score_by_value(50, analyzer.score_rules['margin']) == 10
        assert analyzer._get_score_by_value(40, analyzer.score_rules['margin']) == 8
        assert analyzer._get_score_by_value(25, analyzer.score_rules['margin']) == 5
        # 低于最小阈值，线性插值到0
        assert abs(analyzer._get_score_by_value(12.5, analyzer.score_rules['margin']) - 2.5) < 0.1


class TestGateRules:
    """Gate规则测试"""

    def test_roe_gate_pass(self, analyzer):
        """测试ROE Gate通过"""
        metrics = {
            'roe': {'avg_3y': 20.0},
            'gross_margin': {'avg': 30.0},
            'debt_ratio': {'latest': 50.0},
            'profit_growth': {'avg': 15.0},
        }
        assert analyzer._check_gate(metrics) is True

    def test_roe_gate_fail(self, analyzer):
        """测试ROE Gate失败"""
        metrics = {'roe': {'avg_3y': 5.0}}
        assert analyzer._check_gate(metrics) is False

    def test_multiple_gate_failures(self, analyzer, mock_fetcher):
        """测试多重Gate失败"""
        bad_data = pd.DataFrame({
            'ts_code': ['000001.SZ'] * 4,
            'end_date': pd.to_datetime(['2024-03-31', '2023-12-31', '2023-09-30', '2023-06-30']),
            'roe': [5.0, 4.8, 4.5, 4.2],  # ROE过低
            'grossprofit_margin': [8.0, 7.5, 7.0, 6.5],  # 毛利率过低
            'debt_to_assets': [85.0, 86.0, 87.0, 88.0],  # 负债率过高
            'netprofit_yoy': [-5.0, -3.0, -2.0, -1.0],  # 净利润负增长
        })
        mock_fetcher.get_fina_indicator.return_value = bad_data

        result = analyzer.analyze('000001.SZ', '测试股票')

        assert result.pass_gate is False
        # 应该有多个失败原因
        assert len(result.reasons) >= 2


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
