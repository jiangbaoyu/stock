#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
长期基本面分析器
针对5-10年长期持有的基本面评分（满分60分）
"""

import pandas as pd
import numpy as np
import logging
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

import config_extended as cfg
from data_fetcher import StockDataFetcher

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class LongTermFundamentalResult:
    """长期基本面分析结果"""
    ts_code: str
    name: str = ""
    pass_gate: bool = False                 # 是否通过硬过滤
    quality_score: float = 0.0            # 质量得分 (0-60)
    sub_scores: Dict[str, float] = field(default_factory=dict)  # 分项得分
    reasons: List[str] = field(default_factory=list)            # 推荐/排除理由
    raw_metrics: Dict[str, Any] = field(default_factory=dict)  # 原始指标
    is_partial: bool = False              # 数据是否部分缺失


class LongTermFundamentalAnalyzer:
    """长期基本面分析器"""

    def __init__(self, fetcher: StockDataFetcher):
        """
        初始化分析器

        Args:
            fetcher: 数据获取器
        """
        self.fetcher = fetcher
        self.gate_config = cfg.FUNDAMENTAL_GATE
        self.score_rules = cfg.FUNDAMENTAL_SCORE_RULES
        self.market_cap_score_rules = cfg.MARKET_CAP_RANK_SCORE
        self.dividend_score_rules = cfg.DIVIDEND_SCORE
        self.max_score = cfg.MAX_SCORES['fundamental']

    def analyze(self, ts_code: str, name: str = "") -> LongTermFundamentalResult:
        """
        分析单只股票的长期基本面

        Args:
            ts_code: 股票代码
            name: 股票名称（可选）

        Returns:
            LongTermFundamentalResult
        """
        result = LongTermFundamentalResult(ts_code=ts_code, name=name)

        # 1. 获取财务数据
        df_fina = self.fetcher.get_fina_indicator(ts_code)

        if df_fina.empty:
            result.is_partial = True
            result.pass_gate = False
            result.reasons.append("财务数据获取失败")
            return result

        # 取最近8个季度（2年）的数据进行分析
        df_fina = df_fina.head(8)
        if len(df_fina) < 4:
            result.is_partial = True
            result.pass_gate = False
            result.reasons.append("财务数据不足4个季度")
            return result

        # 2. 提取关键指标
        metrics = self._extract_metrics(df_fina)
        result.raw_metrics = metrics

        # 3. 硬过滤 Gate
        if not self._check_gate(metrics):
            result.pass_gate = False
            self._generate_gate_rejection_reasons(metrics, result)
            return result

        result.pass_gate = True

        # 4. 质量评分（满分60分）
        result.quality_score = self._calculate_quality_score(metrics, result)

        return result

    def _extract_metrics(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        提取关键指标

        Args:
            df: 财务数据 DataFrame

        Returns:
            Dict: 关键指标字典
        """
        metrics = {}

        try:
            # ROE相关
            roe_series = df['roe'].dropna()
            metrics['roe'] = {
                'latest': roe_series.iloc[0] if not roe_series.empty else None,
                'avg_3y': roe_series.head(4).mean() if len(roe_series) >= 4 else None,
                'trend': roe_series.iloc[0] - roe_series.iloc[3] if len(roe_series) >= 4 else None,
            }

            # 毛利率
            gross_series = df['grossprofit_margin'].dropna()
            metrics['gross_margin'] = {
                'latest': gross_series.iloc[0] if not gross_series.empty else None,
                'avg': gross_series.mean() if not gross_series.empty else None,
            }

            # 负债率
            debt_series = df['debt_to_assets'].dropna()
            metrics['debt_ratio'] = {
                'latest': debt_series.iloc[0] if not debt_series.empty else None,
            }

            # 净利润增长率
            growth_series = df.get('netprofit_yoy', pd.Series()).dropna()
            metrics['profit_growth'] = {
                'latest': growth_series.iloc[0] if not growth_series.empty else None,
                'avg': growth_series.mean() if len(growth_series) >= 2 else None,
            }

            # 现金流比率（净利润现金比率）
            if 'operating_revenue' in df.columns and 'n_income_attr_p' in df.columns:
                # 简化计算，实际应使用经营活动现金流
                metrics['cash_ratio'] = 1.0  # 暂设为1.0
            else:
                metrics['cash_ratio'] = 0.8

        except Exception as e:
            logger.warning(f"提取指标失败: {e}")

        return metrics

    def _check_gate(self, metrics: Dict[str, Any]) -> bool:
        """
        检查是否通过硬过滤

        Args:
            metrics: 指标字典

        Returns:
            bool: 是否通过
        """
        checks = []

        # ROE检查
        if metrics.get('roe', {}).get('avg_3y'):
            roe_pass = metrics['roe']['avg_3y'] >= self.gate_config['min_roe_avg']
            checks.append(('ROE', roe_pass, metrics['roe']['avg_3y'], self.gate_config['min_roe_avg']))
        else:
            checks.append(('ROE', False, 0, self.gate_config['min_roe_avg']))

        # 毛利率检查
        if metrics.get('gross_margin', {}).get('avg'):
            gross_pass = metrics['gross_margin']['avg'] >= self.gate_config['min_grossprofit_margin']
            checks.append(('毛利率', gross_pass, metrics['gross_margin']['avg'], self.gate_config['min_grossprofit_margin']))
        else:
            checks.append(('毛利率', False, 0, self.gate_config['min_grossprofit_margin']))

        # 负债率检查
        if metrics.get('debt_ratio', {}).get('latest'):
            debt_pass = metrics['debt_ratio']['latest'] <= self.gate_config['max_debt_to_asset']
            checks.append(('负债率', debt_pass, metrics['debt_ratio']['latest'], self.gate_config['max_debt_to_asset']))
        else:
            checks.append(('负债率', False, 0, self.gate_config['max_debt_to_asset']))

        # 净利润增长率检查
        if metrics.get('profit_growth', {}).get('avg'):
            growth_pass = metrics['profit_growth']['avg'] >= self.gate_config['min_net_profit_growth']
            checks.append(('净利润增长', growth_pass, metrics['profit_growth']['avg'], self.gate_config['min_net_profit_growth']))
        else:
            checks.append(('净利润增长', False, 0, self.gate_config['min_net_profit_growth']))

        # 全部通过才返回True
        return all(check[1] for check in checks)

    def _generate_gate_rejection_reasons(self, metrics: Dict[str, Any], result: LongTermFundamentalResult):
        """
        生成硬过滤失败的原因

        Args:
            metrics: 指标字典
            result: 结果对象
        """
        # ROE
        roe_avg = metrics.get('roe', {}).get('avg_3y') or 0
        if roe_avg < self.gate_config['min_roe_avg']:
            result.reasons.append(f"3年平均ROE({roe_avg:.1f}%)低于阈值({self.gate_config['min_roe_avg']}%)")

        # 毛利率
        gross_margin_avg = metrics.get('gross_margin', {}).get('avg') or 0
        if gross_margin_avg < self.gate_config['min_grossprofit_margin']:
            result.reasons.append(f"平均毛利率({gross_margin_avg:.1f}%)低于阈值({self.gate_config['min_grossprofit_margin']}%)")

        # 负债率
        debt_ratio_latest = metrics.get('debt_ratio', {}).get('latest') or 0
        if debt_ratio_latest > self.gate_config['max_debt_to_asset']:
            result.reasons.append(f"资产负债率({debt_ratio_latest:.1f}%)过高")

        # 增长性
        profit_growth_avg = metrics.get('profit_growth', {}).get('avg') or 0
        if profit_growth_avg < self.gate_config['min_net_profit_growth']:
            result.reasons.append(f"净利润增长率({profit_growth_avg:.1f}%)低于阈值({self.gate_config['min_net_profit_growth']}%)")

    def _calculate_quality_score(self, metrics: Dict[str, Any], result: LongTermFundamentalResult) -> float:
        """
        计算质量得分（满分60分）

        Args:
            metrics: 指标字典
            result: 结果对象

        Returns:
            float: 质量得分
        """
        score = 0.0

        # 1. ROE评分 (0-20分)
        roe_avg = metrics.get('roe', {}).get('avg_3y', 0)
        roe_score = self._get_score_by_value(
            roe_avg,
            self.score_rules['roe']
        )
        result.sub_scores['roe'] = roe_score
        score += roe_score

        if roe_avg >= 20:
            result.reasons.append("ROE表现优异(≥20%)")
        elif roe_avg >= 15:
            result.reasons.append("ROE表现良好(≥15%)")

        # 2. 增长性评分 (0-15分)
        profit_growth_avg = metrics.get('profit_growth', {}).get('avg', 0)
        growth_score = self._get_score_by_value(
            profit_growth_avg,
            self.score_rules['growth']
        )
        result.sub_scores['growth'] = growth_score
        score += growth_score

        if profit_growth_avg >= 20:
            result.reasons.append("净利润高增长(≥20%)")
        elif profit_growth_avg >= 10:
            result.reasons.append("净利润稳定增长(≥10%)")

        # 3. 毛利率评分 (0-10分)
        gross_avg = metrics.get('gross_margin', {}).get('avg', 0)
        margin_score = self._get_score_by_value(
            gross_avg,
            self.score_rules['margin']
        )
        result.sub_scores['margin'] = margin_score
        score += margin_score

        if gross_avg >= 40:
            result.reasons.append("产品毛利高(≥40%)")

        # 4. 负债率评分 (0-10分)
        debt_latest = metrics.get('debt_ratio', {}).get('latest', 0)
        debt_score = self._get_score_by_value(
            debt_latest,
            self.score_rules['debt']
        )
        result.sub_scores['debt'] = debt_score
        score += debt_score

        if debt_latest <= 40:
            result.reasons.append("财务结构健康(负债率≤40%)")

        # 5. 现金流评分 (0-5分)
        cash_ratio = metrics.get('cash_ratio', 0.8)
        cash_score = self._get_score_by_value(
            cash_ratio,
            self.score_rules['cash']
        )
        result.sub_scores['cash'] = cash_score
        score += cash_score

        return min(score, self.max_score)

    def _get_score_by_value(self, value: float, score_map: Dict[float, float]) -> float:
        """
        根据数值获取分数（支持线性插值）

        Args:
            value: 指标值
            score_map: 分数映射表 {阈值: 分数}

        Returns:
            float: 分数
        """
        if pd.isna(value) or value is None:
            return 0.0

        # 判断是正向指标（值越大越好）还是反向指标（值越小越好）
        thresholds = sorted(score_map.keys())

        # 反向指标（如负债率）：阈值越小，分数越高
        if len(thresholds) >= 2 and thresholds[0] < thresholds[-1]:
            # 正向指标（如ROE）：值越大，分数越高
            thresholds_desc = sorted(score_map.keys(), reverse=True)

            # 超过最大阈值，返回最高分
            if value >= thresholds_desc[0]:
                return score_map[thresholds_desc[0]]

            # 找到所在的区间进行插值
            for i in range(len(thresholds_desc) - 1):
                upper = thresholds_desc[i]
                lower = thresholds_desc[i + 1]
                if upper >= value >= lower:
                    upper_score = score_map[upper]
                    lower_score = score_map[lower]
                    ratio = (value - lower) / (upper - lower) if upper != lower else 0
                    return lower_score + ratio * (upper_score - lower_score)

            # 低于最小阈值，线性插值到0
            min_threshold = thresholds_desc[-1]
            min_score = score_map[min_threshold]
            return min_score * (value / min_threshold) if value > 0 else 0.0

        else:
            # 反向指标：阈值越小，分数越高
            # 如负债率：30%→10分，50%→7分，70%→4分

            # 低于或等于最小阈值，返回最高分
            if value <= thresholds[0]:
                return score_map[thresholds[0]]

            # 找到所在的区间进行插值
            for i in range(len(thresholds) - 1):
                lower = thresholds[i]
                upper = thresholds[i + 1]
                if lower <= value <= upper:
                    lower_score = score_map[lower]
                    upper_score = score_map[upper]
                    ratio = (value - lower) / (upper - lower) if upper != lower else 0
                    return lower_score - ratio * (lower_score - upper_score)

            # 超过最大阈值，返回0
            return 0.0

        return 0.0

    def batch_analyze(self, ts_codes: List[str], names: Dict[str, str] = None) -> List[LongTermFundamentalResult]:
        """
        批量分析股票

        Args:
            ts_codes: 股票代码列表
            names: 股票名称映射 {ts_code: name}

        Returns:
            List[LongTermFundamentalResult]: 分析结果列表
        """
        if names is None:
            names = {}

        results = []
        total = len(ts_codes)

        for idx, ts_code in enumerate(ts_codes):
            name = names.get(ts_code, "")
            result = self.analyze(ts_code, name)
            results.append(result)

            if (idx + 1) % 50 == 0:
                logger.info(f"基本面分析进度: {idx+1}/{total}")

        return results


if __name__ == '__main__':
    # 测试代码
    import config
    fetcher = StockDataFetcher(config.TUSHARE_TOKEN)
    analyzer = LongTermFundamentalAnalyzer(fetcher)

    # 测试单只股票
    result = analyzer.analyze('600519.SH', '贵州茅台')

    print("\n=== 贵州茅台基本面分析结果 ===")
    print(f"是否通过硬过滤: {result.pass_gate}")
    print(f"质量得分: {result.quality_score:.1f} / 60")
    print(f"分项得分: {result.sub_scores}")
    print(f"推荐理由: {result.reasons}")
    print(f"原始指标: {result.raw_metrics}")
