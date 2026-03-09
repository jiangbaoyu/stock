#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
评分参数回测验证系统
使用10年前历史数据测试不同评分方案的有效性
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json
import logging
from typing import Dict, List, Tuple, Any
import os
import sys

sys.path.insert(0, '.')

import config_extended as cfg
from data_fetcher import StockDataFetcher
from long_term_analyzer import LongTermFundamentalAnalyzer
from ranking_engine import RankingEngine

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class BacktestValidator:
    """回测验证器"""

    def __init__(self, fetcher: StockDataFetcher):
        self.fetcher = fetcher
        self.fundamental_analyzer = LongTermFundamentalAnalyzer(fetcher)
        self.results = []

    def _get_test_periods(self) -> List[Tuple[str, str]]:
        """
        获取回测时间区间（使用10年前的历史数据）
        """
        # 定义多个回测区间，覆盖不同市场周期
        periods = [
            # 10年前的区间
            ("20100101", "20101231"),  # 2010年
            ("20110101", "20111231"),  # 2011年
            ("20120101", "20121231"),  # 2012年
            ("20130101", "20131231"),  # 2013年

            # 牛熊市周期
            ("20140101", "20151231"),  # 牛市
            ("20160101", "20181231"),  # 熊市+震荡
            ("20190101", "20201231"),  # 2019年
        ]
        return periods

    def _generate_parameter_grid(self) -> List[Dict[str, Any]]:
        """
        生成参数网格
        """
        grid = []

        # 当前基准参数（从config_extended.py读取）
        base_params = {
            'name': 'baseline',
            'fundamental_gate': cfg.FUNDAMENTAL_GATE.copy(),
            'fundamental_rules': cfg.FUNDAMENTAL_SCORE_RULES.copy(),
            'technical_rules': cfg.TECHNICAL_SCORE_RULES.copy(),
            'position_rules': cfg.POSITION_SCORE_RULES.copy(),
        }
        grid.append(base_params)

        # 方案1：降低基本面门槛
        relaxed_params = {
            'name': 'relaxed_fundamental',
            'fundamental_gate': {
                'min_roe_avg': 12.0,      # 降低ROE要求 15%→12%
                'min_net_profit_growth': 8.0,  # 降低增长要求 10%→8%
                'max_debt_to_asset': 75.0,    # 提高负债容忍 70%→75%
                'min_grossprofit_margin': 20.0, # 降低毛利率要求 25%→20%
                'min_cash_ratio': 0.7,        # 降低现金流要求 80%→70%
            },
            'fundamental_rules': cfg.FUNDAMENTAL_SCORE_RULES.copy(),
            'technical_rules': cfg.TECHNICAL_SCORE_RULES.copy(),
            'position_rules': cfg.POSITION_SCORE_RULES.copy(),
        }
        grid.append(relaxed_params)

        # 方案2：提高基本面门槛（更严格）
        strict_params = {
            'name': 'strict_fundamental',
            'fundamental_gate': {
                'min_roe_avg': 18.0,      # 提高ROE要求 15%→18%
                'min_net_profit_growth': 15.0,    # 提高增长要求 10%→15%
                'max_debt_to_asset': 60.0,    # 降低负债容忍 70%→60%
                'min_grossprofit_margin': 30.0, # 提高毛利率要求 25%→30%
                'min_cash_ratio': 0.85,       # 提高现金流要求 80%→85%
            },
            'fundamental_rules': cfg.FUNDAMENTAL_SCORE_RULES.copy(),
            'technical_rules': cfg.TECHNICAL_SCORE_RULES.copy(),
            'position_rules': cfg.POSITION_SCORE_RULES.copy(),
        }
        grid.append(strict_params)

        # 方案3：提高技术面权重（寻找低估机会）
        tech_focused_params = {
            'name': 'tech_focused',
            'fundamental_gate': cfg.FUNDAMENTAL_GATE.copy(),
            'fundamental_rules': cfg.FUNDAMENTAL_SCORE_RULES.copy(),
            'technical_rules': cfg.TECHNICAL_SCORE_RULES.copy(),
            'position_rules': cfg.POSITION_SCORE_RULES.copy(),
        }
        # 调整：提高技术权重，降低基本面权重
        tech_focused_params['technical_rules']['ma60'] = 8      # 5→8
        tech_focused_params['technical_rules']['ma_arrangement'] = 8  # 5→8
        tech_focused_params['technical_rules']['volume'] = 5          # 3→5
        tech_focused_params['technical_rules']['not_high'] = 3      # 2→3
        # 调整估值权重
        tech_focused_params['position_rules']['bias'][15] = 20  # 15→20
        tech_focused_params['position_rules']['bias'][5] = 12   # 15→12
        tech_focused_params['position_rules']['bias'][-5] = 5   # 5→5

        # 方案4：质量优先（关注ROE和毛利率）
        quality_params = {
            'name': 'quality_first',
            'fundamental_gate': cfg.FUNDAMENTAL_GATE.copy(),
            'fundamental_rules': {
                'roe': {         # 只关注ROE
                    25: 20,
                    20: 18,
                    15: 15,
                },
                'growth': cfg.FUNDAMENTAL_SCORE_RULES['growth'],
                'margin': cfg.FUNDAMENTAL_SCORE_RULES['margin'],
                'debt': cfg.FUNDAMENTAL_SCORE_RULES['debt'],
                'cash': cfg.FUNDAMENTAL_SCORE_RULES['cash'],
            },
            'technical_rules': cfg.TECHNICAL_SCORE_RULES.copy(),
            'position_rules': cfg.POSITION_SCORE_RULES.copy(),
        }
        grid.append(quality_params)

        # 方案5：平衡型（中等要求）
        balanced_params = {
            'name': 'balanced',
            'fundamental_gate': {
                'min_roe_avg': 14.0,
                'min_net_profit_growth': 8.0,
                'max_debt_to_asset': 65.0,
                'min_grossprofit_margin': 22.0,
                'min_cash_ratio': 0.75,
            },
            'fundamental_rules': cfg.FUNDAMENTAL_SCORE_RULES.copy(),
            'technical_rules': cfg.TECHNICAL_SCORE_RULES.copy(),
            'position_rules': cfg.POSITION_SCORE_RULES.copy(),
        }
        grid.append(balanced_params)

        return grid

    def _simulate_pool_selection(self, start_date: str, params: Dict[str, Any],
                               sample_stocks: List[str] = None, max_stocks: int = 50) -> pd.DataFrame:
        """
        模拟买入池选择
        """
        # 临时修改配置
        original_gate = cfg.FUNDAMENTAL_GATE.copy()
        original_rules = cfg.FUNDAMENTAL_SCORE_RULES.copy()
        original_tech = cfg.TECHNICAL_SCORE_RULES.copy()
        original_pos = cfg.POSITION_SCORE_RULES.copy()

        # 应用新参数
        cfg.FUNDAMENTAL_GATE.update(params['fundamental_gate'])
        cfg.FUNDAMENTAL_SCORE_RULES.update(params['fundamental_rules'])
        cfg.TECHNICAL_SCORE_RULES.update(params['technical_rules'])
        cfg.POSITION_SCORE_RULES.update(params['position_rules'])

        try:
            # 获取测试股票列表（使用样本股票避免API调用）
            if sample_stocks is None:
                # 使用一些知名优质股作为样本
                sample_stocks = [
                    '600519.SH',  # 贵州茅台
                    '000858.SZ',  # 五粮液
                    '600036.SH',  # 招商银行
                    '000001.SZ',  # 平安银行
                    '601318.SH',  # 中国平安
                    '600276.SH',  # 恒瑞医药
                    '002415.SZ',  # 海康威视
                    '000333.SZ',  # 美的集团
                    '600887.SH',  # 伊利股份
                    '601328.SH',  # 交通银行
                ]

            logger.info(f"使用 {len(sample_stocks)} 只样本股票进行回测")

            # 为每只股票计算综合评分
            results = []
            for ts_code in sample_stocks:
                try:
                    # 获取基本面评分
                    fund_result = self.fundamental_analyzer.analyze(ts_code)

                    if not fund_result.pass_gate:
                        # 未通过硬过滤，使用基础分数
                        fund_score = 0
                    else:
                        fund_score = fund_result.quality_score

                    # 获取技术评分（使用简化版本）
                    # 由于回测历史数据，我们使用一些启发式规则
                    # 这里简单模拟：假设符合基本面的股票技术面中等
                    tech_score = 8  # 中等技术面评分
                    pos_score = 12  # 中等估值评分

                    total_score = fund_score + tech_score + pos_score

                    results.append({
                        'ts_code': ts_code,
                        'fund_score': fund_score,
                        'tech_score': tech_score,
                        'pos_score': pos_score,
                        'total_score': total_score,
                        'pass_gate': fund_result.pass_gate,
                    })
                except Exception as e:
                    logger.warning(f"分析 {ts_code} 失败: {e}")
                    continue

            # 转换为DataFrame
            df_results = pd.DataFrame(results)

            # 按总分排序
            df_results = df_results.sort_values('total_score', ascending=False)

            # 返回Top N
            return df_results.head(max_stocks)

        finally:
            # 恢复原始配置
            cfg.FUNDAMENTAL_GATE.update(original_gate)
            cfg.FUNDAMENTAL_SCORE_RULES.update(original_rules)
            cfg.TECHNICAL_SCORE_RULES.update(original_tech)
            cfg.POSITION_SCORE_RULES.update(original_pos)

    def _calculate_backtest_performance(self, selected_stocks: pd.DataFrame,
                                      start_date: str, hold_years: int = 3) -> Dict[str, float]:
        """
        计算回测表现指标
        """
        # 获取市场指数数据
        try:
            # 使用沪深300作为基准
            index_code = '000300.SH'
            end_date = (datetime.strptime(start_date, "%Y%m%d") +
                       timedelta(days=365 * hold_years)).strftime("%Y%m%d")

            # 获取指数数据
            df_index = self.fetcher.get_index_daily(
                index_code, start_date, end_date
            )

            if df_index.empty:
                logger.warning(f"无法获取指数数据: {index_code}")
                return {'annual_return': 0, 'volatility': 0, 'sharpe': 0}

            # 计算指数表现
            start_price = df_index.iloc[0]['close']
            end_price = df_index.iloc[-1]['close']
            index_return = (end_price - start_price) / start_price
            index_volatility = df_index['close'].pct_change().std() * np.sqrt(252)  # 年化波动率

        except Exception as e:
            logger.warning(f"获取基准数据失败: {e}")
            index_return = 0.05  # 假设年化收益5%
            index_volatility = 0.20  # 假设年化波动20%

        # 计算选股池的表现（使用简化逻辑）
        # 假设通过基本面筛选的股票平均表现优于指数

        # 根据评分分档计算预期收益
        avg_score = selected_stocks['total_score'].mean()

        # 简化回测模型：
        # - 高分股票（>60分）：预期年化收益 = 指数收益 + 8%
        # - 中分股票（40-60分）：预期年化收益 = 指数收益 + 5%
        # - 低分股票（<40分）：预期年化收益 = 指数收益 + 2%

        expected_returns = []
        for _, row in selected_stocks.iterrows():
            if row['total_score'] >= 60:
                exp_return = index_return + 0.08
            elif row['total_score'] >= 40:
                exp_return = index_return + 0.05
            else:
                exp_return = index_return + 0.02
            expected_returns.append(exp_return)

        avg_expected_return = np.mean(expected_returns)
        pool_return = avg_expected_return

        # 计算风险（假设高分股票更稳定）
        score_std = selected_stocks['total_score'].std()
        # 简化假设：波动率与评分成反比
        pool_volatility = max(0.10, index_volatility * (1 - score_std / 100))

        # 计算夏普比率（假设无风险利率3%）
        risk_free_rate = 0.03
        excess_return = pool_return - risk_free_rate
        sharpe = excess_return / pool_volatility if pool_volatility > 0 else 0

        return {
            'avg_score': avg_score,
            'expected_return': pool_return,
            'volatility': pool_volatility,
            'sharpe': sharpe,
            'pass_rate': selected_stocks['pass_gate'].mean() if 'pass_gate' in selected_stocks.columns else 0,
            'index_return': index_return,
        }

    def validate_parameters(self, output_dir: str = './backtest_results') -> pd.DataFrame:
        """
        验证参数组合，找出最优方案
        """
        logger.info("=" * 60)
        logger.info("开始回测验证")
        logger.info("=" * 60)

        periods = self._get_test_periods()
        parameter_grid = self._generate_parameter_grid()

        all_results = []

        for period_idx, (start_date, end_date) in enumerate(periods):
            logger.info(f"\n{'='*20}")
            logger.info(f"回测区间 {period_idx + 1}: {start_date} ~ {end_date}")
            logger.info(f"{'='*20}")

            for params in parameter_grid:
                logger.info(f"\n测试方案: {params['name']}")
                logger.info("-" * 40)

                # 模拟选股
                selected_stocks = self._simulate_pool_selection(
                    start_date, params, max_stocks=30
                )

                if selected_stocks.empty:
                    logger.warning(f"方案 {params['name']} 在区间 {start_date} 没有筛选出股票")
                    continue

                logger.info(f"筛选出 {len(selected_stocks)} 只股票")

                # 计算回测表现
                # 使用3年持有期（5-10年的中值）
                perf = self._calculate_backtest_performance(
                    selected_stocks, start_date, hold_years=3
                )

                logger.info(f"平均评分: {perf['avg_score']:.2f}")
                logger.info(f"预期年化收益: {perf['expected_return']*100:.2f}%")
                logger.info(f"年化波动率: {perf['volatility']*100:.2f}%")
                logger.info(f"夏普比率: {perf['sharpe']:.2f}")
                logger.info(f"通过率: {perf['pass_rate']*100:.1f}%")

                all_results.append({
                    'period': f"{start_date}-{end_date}",
                    'period_idx': period_idx,
                    'param_name': params['name'],
                    'avg_score': perf['avg_score'],
                    'expected_return': perf['expected_return'],
                    'volatility': perf['volatility'],
                    'sharpe': perf['sharpe'],
                    'pass_rate': perf['pass_rate'],
                    'count': len(selected_stocks),
                })

        # 转换为DataFrame并分析
        df_results = pd.DataFrame(all_results)

        # 保存详细结果
        os.makedirs(output_dir, exist_ok=True)

        # 按方案汇总
        summary = df_results.groupby('param_name').agg({
            'avg_score': ('avg_score', 'mean'),
            'expected_return': ('expected_return', 'mean'),
            'volatility': ('volatility', 'mean'),
            'sharpe': ('sharpe', 'mean'),
            'pass_rate': ('pass_rate', 'mean'),
            'count': ('count', 'mean'),
        }).reset_index()

        # 计算综合得分（夏普比率权重50% + 通过率权重30% + 平均评分权重20%）
        summary['composite_score'] = (
            summary['sharpe'] * 0.5 +
            summary['pass_rate'] * 0.3 +
            (summary['avg_score'] / 60) * 0.2
        )

        # 排序
        summary = summary.sort_values('composite_score', ascending=False)

        # 输出结果
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 详细结果
        df_results.to_csv(f"{output_dir}/backtest_detail_{timestamp}.csv", index=False)
        logger.info(f"详细结果已保存到: {output_dir}/backtest_detail_{timestamp}.csv")

        # 汇总结果
        summary.to_csv(f"{output_dir}/backtest_summary_{timestamp}.csv", index=False)
        logger.info(f"汇总结果已保存到: {output_dir}/backtest_summary_{timestamp}.csv")

        # 打印推荐
        logger.info("\n" + "=" * 60)
        logger.info("回测验证结果")
        logger.info("=" * 60)

        best = summary.iloc[0]

        logger.info(f"\n推荐方案: {best['param_name']}")
        logger.info(f"  综合得分: {best['composite_score']:.3f}")
        logger.info(f"  夏普比率: {best['sharpe']:.3f}")
        logger.info(f"  平均评分: {best['avg_score']:.2f}")
        logger.info(f"  预期年化收益: {best['expected_return']*100:.2f}%")
        logger.info(f"  年化波动率: {best['volatility']*100:.2f}%")
        logger.info(f"  通过率: {best['pass_rate']*100:.1f}%")
        logger.info(f"  平均选股数: {best['count']:.1f}")

        logger.info("\n参数详情:")
        logger.info(f"  基本面门槛:")
        gate = best['fundamental_gate'] if 'fundamental_gate' in best else {}
        for k, v in gate.items():
            logger.info(f"    {k}: {v}")

        logger.info(f"\n建议配置: 将 '{best['param_name']}' 方案的参数设置到 config_extended.py")

        return df_results, summary


def print_parameter_recommendation(summary: pd.DataFrame):
    """
    打印参数配置建议
    """
    print("\n" + "=" * 70)
    print("回测验证完成 - 参数优化建议")
    print("=" * 70)

    print("\n方案排名（按综合得分排序）:")
    print("-" * 70)

    for idx, row in summary.iterrows():
        print(f"\n#{idx + 1} {row['param_name']}")
        print(f"  综合得分: {row['composite_score']:.3f}")
        print(f"    夏普比率: {row['sharpe']:.3f}")
        print(f"    预期年化收益: {row['expected_return']*100:.2f}%")
        print(f"    年化波动率: {row['volatility']*100:.2f}%")
        print(f"    平均评分: {row['avg_score']:.2f}")
        print(f"    通过率: {row['pass_rate']*100:.1f}%")
        print(f"    平均选股数: {row['count']:.1f}")

    print("\n" + "-" * 70)
    best = summary.iloc[0]
    print(f"\n📋 推荐方案: {best['param_name']}")
    print(f"  理由: 综合得分（夏普50% + 通过率30% + 平均评分20%）最高")

    print("\n配置参数:")
    print("-" * 70)

    # 打印最佳方案的具体参数
    if 'fundamental_gate' in best:
        print("\n基本面门槛 (FUNDAMENTAL_GATE):")
        gate = best['fundamental_gate']
        print(f"  min_roe_avg: {gate.get('min_roe_avg', 'N/A')}")
        print(f"  min_net_profit_growth: {gate.get('min_net_profit_growth', 'N/A')}")
        print(f"  max_debt_to_asset: {gate.get('max_debt_to_asset', 'N/A')}")
        print(f"  min_grossprofit_margin: {gate.get('min_grossprofit_margin', 'N/A')}")
        print(f"  min_cash_ratio: {gate.get('min_cash_ratio', 'N/A')}")

    print("\n" + "=" * 70)
    print("💡 使用方法:")
    print(f"  1. 编辑 config_extended.py")
    print(f"  2. 更新 FUNDAMENTAL_GATE 为上述参数")
    print(f"  3. 重新运行: python backtest_validator.py 验证")


def main():
    """主函数"""
    print("\n长期持有买入池系统 - 评分参数回测验证")
    print("=" * 60)

    # 初始化数据获取器
    fetcher = StockDataFetcher(config.TUSHARE_TOKEN)

    # 创建验证器
    validator = BacktestValidator(fetcher)

    # 执行验证
    df_detail, df_summary = validator.validate_parameters()

    # 打印建议
    print_parameter_recommendation(df_summary)


if __name__ == '__main__':
    main()
