#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
风险评估模块
评估持仓风险并生成预警
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
import sqlite3

import config_extended as cfg
from position_tracker import PositionTracker


@dataclass
class RiskAlert:
    """风险预警"""
    id: int = 0
    alert_type: str = ""
    ts_code: str = ""
    alert_level: str = ""  # INFO, WARNING, CRITICAL
    alert_message: str = ""
    alert_value: float = 0.0
    threshold_value: float = 0.0
    is_resolved: bool = False
    resolved_time: str = ""
    create_time: str = ""


class RiskAssessor:
    """风险评估器"""

    def __init__(self, position_tracker: PositionTracker = None):
        """
        初始化风险评估器

        Args:
            position_tracker: 持仓跟踪器
        """
        self.position_tracker = position_tracker or PositionTracker()
        self.risk_config = cfg.RISK_THRESHOLDS

    def assess_portfolio_risk(self) -> Dict[str, Any]:
        """
        评估组合整体风险

        Returns:
            Dict: 风险评估结果
        """
        positions = self.position_tracker.get_all_positions(status='HOLDING')

        if not positions:
            return {
                'overall_risk': 'LOW',
                'alerts': [],
                'summary': '无持仓'
            }

        # 1. 持仓集中度风险
        concentration_risk = self._assess_concentration_risk(positions)

        # 2. 行业集中度风险
        industry_risk = self._assess_industry_risk(positions)

        # 3. 波动率风险
        volatility_risk = self._assess_volatility_risk(positions)

        # 4. 单只股票风险
        individual_risks = self._assess_individual_risks(positions)

        # 5. 综合评估
        all_alerts = (
            concentration_risk['alerts'] +
            industry_risk['alerts'] +
            volatility_risk['alerts'] +
            individual_risks
        )

        overall_risk = self._calculate_overall_risk(all_alerts)

        # 生成风险摘要
        summary = self._generate_risk_summary(
            concentration_risk,
            industry_risk,
            volatility_risk,
            individual_risks,
            overall_risk
        )

        return {
            'overall_risk': overall_risk['level'],
            'overall_score': overall_risk['score'],
            'concentration_risk': concentration_risk,
            'industry_risk': industry_risk,
            'volatility_risk': volatility_risk,
            'individual_risks': individual_risks,
            'alerts': all_alerts,
            'summary': summary,
        }

    def _assess_concentration_risk(self, positions) -> Dict[str, Any]:
        """
        评估持仓集中度风险

        Args:
            positions: 持仓列表

        Returns:
            Dict: 集中度风险
        """
        if not positions:
            return {'level': 'LOW', 'alerts': []}

        # 计算每只股票权重
        total_market_value = sum(p.shares * p.current_price for p in positions if p.shares > 0)

        if total_market_value == 0:
            return {'level': 'LOW', 'alerts': []}

        alerts = []

        for pos in positions:
            if pos.shares <= 0:
                continue

            weight = pos.shares * pos.current_price / total_market_value

            if weight > self.risk_config['max_single_weight']:
                alerts.append(RiskAlert(
                    alert_type='CONCENTRATION',
                    ts_code=pos.ts_code,
                    alert_level='WARNING',
                    alert_message=f"单只股票权重过高: {weight*100:.1f}%",
                    alert_value=weight,
                    threshold_value=self.risk_config['max_single_weight'],
                ))

        level = self._get_risk_level(alerts)

        return {
            'level': level,
            'max_single_weight': max([p.shares * p.current_price / total_market_value for p in positions if p.shares > 0] or [0]),
            'alerts': alerts,
        }

    def _assess_industry_risk(self, positions) -> Dict[str, Any]:
        """
        评估行业集中度风险

        Args:
            positions: 持仓列表

        Returns:
            Dict: 行业风险
        """
        if not positions:
            return {'level': 'LOW', 'alerts': []}

        # 简化：假设没有行业信息，返回低风险
        # 实际应从数据源获取行业分类
        return {
            'level': 'LOW',
            'industry_count': 1,  # 假设值
            'alerts': [],
        }

    def _assess_volatility_risk(self, positions) -> Dict[str, Any]:
        """
        评估波动率风险

        Args:
            positions: 持仓列表

        Returns:
            Dict: 波动率风险
        """
        # 这里需要历史数据来计算波动率
        # 简化实现，返回低风险
        return {
            'level': 'LOW',
            'avg_volatility': 0.0,
            'alerts': [],
        }

    def _assess_individual_risks(self, positions) -> List[RiskAlert]:
        """
        评估单只股票风险

        Args:
            positions: 持仓列表

        Returns:
            List[RiskAlert]: 风险预警列表
        """
        alerts = []

        for pos in positions:
            if pos.status != 'HOLDING':
                continue

            # 计算收益率
            if pos.buy_price and pos.buy_price > 0:
                return_pct = (pos.current_price - pos.buy_price) / pos.buy_price * 100
            else:
                return_pct = 0

            # 回撤预警
            if return_pct < self.risk_config['max_drawdown_warning']:
                alerts.append(RiskAlert(
                    alert_type='DRAWDOWN',
                    ts_code=pos.ts_code,
                    alert_level='WARNING',
                    alert_message=f"股票回撤较大: {return_pct:.1f}%",
                    alert_value=return_pct,
                    threshold_value=self.risk_config['max_drawdown_warning'] * 100,
                ))

            # 严重回撤
            if return_pct < self.risk_config['max_drawdown_critical']:
                alerts.append(RiskAlert(
                    alert_type='DRAWDOWN',
                    ts_code=pos.ts_code,
                    alert_level='CRITICAL',
                    alert_message=f"股票严重回撤: {return_pct:.1f}%，建议减仓",
                    alert_value=return_pct,
                    threshold_value=self.risk_config['max_drawdown_critical'] * 100,
                ))

            # 基本面恶化预警
            # 这里应该调用基本面分析模块，简化处理

        return alerts

    def _calculate_overall_risk(self, alerts: List[RiskAlert]) -> Dict[str, Any]:
        """
        计算整体风险水平

        Args:
            alerts: 所有预警列表

        Returns:
            Dict: 整体风险
        """
        critical_count = sum(1 for a in alerts if a.alert_level == 'CRITICAL')
        warning_count = sum(1 for a in alerts if a.alert_level == 'WARNING')

        # 计算风险得分
        score = 0
        score += critical_count * 10
        score += warning_count * 5

        # 风险等级
        if critical_count > 0:
            level = 'CRITICAL'
        elif warning_count > 2:
            level = 'HIGH'
        elif warning_count > 0:
            level = 'MEDIUM'
        else:
            level = 'LOW'

        return {
            'level': level,
            'score': score,
            'critical_count': critical_count,
            'warning_count': warning_count,
        }

    def _get_risk_level(self, alerts: List[RiskAlert]) -> str:
        """获取风险等级"""
        critical_count = sum(1 for a in alerts if a.alert_level == 'CRITICAL')
        warning_count = sum(1 for a in alerts if a.alert_level == 'WARNING')

        if critical_count > 0:
            return 'CRITICAL'
        elif warning_count > 0:
            return 'HIGH'
        else:
            return 'LOW'

    def _generate_risk_summary(
        self,
        concentration_risk: Dict,
        industry_risk: Dict,
        volatility_risk: Dict,
        individual_risks: List,
        overall_risk: Dict
    ) -> str:
        """生成风险摘要"""
        summary_parts = []

        # 持仓集中度
        if concentration_risk['max_single_weight'] > self.risk_config['max_single_weight']:
            summary_parts.append(
                f"持仓过度集中，单只股票占比{concentration_risk['max_single_weight']*100:.1f}%"
            )

        # 行业集中度
        if industry_risk['industry_count'] < 3:
            summary_parts.append(f"行业覆盖较少，仅{industry_risk['industry_count']}个行业")

        # 波动率
        if volatility_risk['level'] == 'HIGH':
            summary_parts.append("组合波动率较高")

        # 整体风险
        if overall_risk['level'] == 'CRITICAL':
            summary_parts.append("组合存在严重风险，建议及时调整")
        elif overall_risk['level'] == 'HIGH':
            summary_parts.append("组合风险较高，建议关注")
        elif overall_risk['level'] == 'MEDIUM':
            summary_parts.append("组合存在一定风险")
        else:
            summary_parts.append("组合风险可控")

        return "；".join(summary_parts)

    def save_risk_alerts(self, alerts: List[RiskAlert]):
        """
        保存风险预警到数据库

        Args:
            alerts: 预警列表
        """
        if not alerts:
            return

        conn = sqlite3.connect(cfg.POSITIONS_DB)
        cursor = conn.cursor()

        for alert in alerts:
            cursor.execute('''
                INSERT INTO risk_alerts
                (alert_type, ts_code, alert_level, alert_message, alert_value, threshold_value, is_resolved)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                alert.alert_type,
                alert.ts_code,
                alert.alert_level,
                alert.alert_message,
                alert.alert_value,
                alert.threshold_value,
                0  # is_resolved
            ))

        conn.commit()
        conn.close()

    def get_unresolved_alerts(self) -> List[RiskAlert]:
        """
        获取未解决的风险预警

        Returns:
            List[RiskAlert]: 预警列表
        """
        conn = sqlite3.connect(cfg.POSITIONS_DB)
        cursor = conn.cursor()

        cursor.execute('''
            SELECT id, alert_type, ts_code, alert_level, alert_message,
                   alert_value, threshold_value, is_resolved, resolved_time, create_time
            FROM risk_alerts
            WHERE is_resolved = 0
            ORDER BY create_time DESC
        ''')

        rows = cursor.fetchall()
        conn.close()

        return [RiskAlert(*row) for row in rows]

    def resolve_alert(self, alert_id: int):
        """
        标记预警为已解决

        Args:
            alert_id: 预警ID
        """
        conn = sqlite3.connect(cfg.POSITIONS_DB)
        cursor = conn.cursor()

        cursor.execute('''
            UPDATE risk_alerts
            SET is_resolved = 1, resolved_time = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (alert_id,))

        conn.commit()
        conn.close()

    def print_risk_report(self, risk_assessment: Dict[str, Any]):
        """
        打印风险评估报告

        Args:
            risk_assessment: 风险评估结果
        """
        print("\n" + "="*60)
        print("风险评估报告")
        print("="*60)

        # 整体风险
        overall = risk_assessment['overall_risk']
        print(f"\n【整体风险】")
        print(f"  风险等级: {overall}")
        print(f"  风险得分: {risk_assessment.get('overall_score', 0)}")

        # 预警统计
        alerts = risk_assessment['alerts']
        critical_count = sum(1 for a in alerts if a.alert_level == 'CRITICAL')
        warning_count = sum(1 for a in alerts if a.alert_level == 'WARNING')

        print(f"  严重预警: {critical_count}")
        print(f"  一般预警: {warning_count}")

        # 详细预警
        if alerts:
            print(f"\n【预警详情】")
            for alert in alerts:
                level_icon = "🔴" if alert.alert_level == 'CRITICAL' else "🟡"
                print(f"  {level_icon} {alert.ts_code}: {alert.alert_message}")

        # 风险摘要
        print(f"\n【摘要】")
        print(f"  {risk_assessment['summary']}")

        print("="*60 + "\n")


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description="风险评估工具")
    parser.add_argument('--list', action='store_true', help="列出未解决的预警")
    parser.add_argument('--resolve', type=int, help="解决指定预警ID")
    parser.add_argument('--assess', action='store_true', help="执行风险评估")

    args = parser.parse_args()

    assessor = RiskAssessor()

    if args.list:
        alerts = assessor.get_unresolved_alerts()
        print("\n未解决的风险预警:")
        for alert in alerts:
            print(f"  [{alert.id}] {alert.ts_code} - {alert.alert_message}")

    elif args.resolve:
        assessor.resolve_alert(args.resolve)
        print(f"预警 {args.resolve} 已标记为已解决")

    elif args.assess:
        risk_assessment = assessor.assess_portfolio_risk()
        assessor.print_risk_report(risk_assessment)

    else:
        parser.print_help()
