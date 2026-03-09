#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
排序引擎
综合基本面、趋势、位置、风险进行打分
支持原始模式和长期持有模式
"""
import pandas as pd
import numpy as np
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional
import config
import config_extended as cfg_ext
from fundamental_filter import FundamentalResult
from analyzer import TechnicalAnalyzer, StatisticAnalyzer

@dataclass
class RankingResult:
    """排序结果"""
    ts_code: str
    name: str = ""  # 新增：股票名称
    total_score: float = 0.0
    sub_scores: Dict[str, float] = field(default_factory=dict)
    top_reasons: List[str] = field(default_factory=list)
    action: str = "HOLD" # BUY/HOLD/REDUCE/SELL
    target_weight: float = 0.0
    signals: Dict[str, Any] = field(default_factory=dict)

class RankingEngine:
    """排序引擎"""

    def __init__(self, mode: str = 'original'):
        """
        初始化排序引擎

        Args:
            mode: 模式选择，'original' 或 'long_term'
        """
        self.mode = mode
        if mode == 'long_term':
            self.weights = cfg_ext.LONG_TERM_WEIGHTS
            self.max_scores = cfg_ext.MAX_SCORES
            self.risk_config = config.RISK_PENALTY
            self.timing_config = config.TIMING_PARAMS
        else:
            self.weights = config.RANKING_WEIGHTS
            self.max_scores = {'fundamental': 40, 'trend': 30, 'position': 30, 'total': 100}
            self.risk_config = config.RISK_PENALTY
            self.timing_config = config.TIMING_PARAMS
        
    def score(self, ts_code: str, df: pd.DataFrame, fundamental: FundamentalResult) -> RankingResult:
        """
        对单只股票进行打分

        Args:
            ts_code: 股票代码
            df: 日线行情数据 (已计算指标)
            fundamental: 基本面分析结果

        Returns:
            RankingResult
        """
        res = RankingResult(ts_code=ts_code)
        latest = df.iloc[-1]

        # 1. 基本面得分
        # 根据模式调整上限
        f_max_score = self.max_scores['fundamental']
        f_score = fundamental.quality_score

        if fundamental.is_partial:
            f_score = min(f_score, f_max_score * 0.5)
            res.top_reasons.append("基本面数据缺失(降权)")

        # 归一化到满分
        if self.mode == 'long_term':
            # 长期模式：基本面已按60分设计，直接使用
            f_score_normalized = f_score
        else:
            # 原始模式：将40分归一化后缩放到30分
            f_score_normalized = (f_score / 40.0) * self.max_scores['fundamental']

        res.sub_scores['fundamental'] = f_score_normalized

        # 如果基本面Gate没过，直接 SELL 并结束
        if not fundamental.pass_gate:
            res.action = "SELL"
            res.top_reasons.extend(fundamental.reasons)
            res.top_reasons.append("基本面未达标")
            res.total_score = 0
            return res

        # 2. 趋势得分 (根据模式调整权重)
        if self.mode == 'long_term':
            # 长期模式：技术指标权重较低，简化逻辑
            t_max_score = self.max_scores['trend']
            t_score = self._calculate_trend_score_long_term(df, latest, t_max_score)
        else:
            # 原始模式
            t_max_score = self.max_scores['trend']
            t_score = self._calculate_trend_score_original(df, latest, t_max_score)

        res.sub_scores['trend'] = t_score

        # 3. 位置/估值得分 (根据模式调整)
        if self.mode == 'long_term':
            # 长期模式：更注重估值安全边际
            p_max_score = self.max_scores['position']
            p_score, bias_60, rsi = self._calculate_position_score_long_term(df, latest, p_max_score)
        else:
            # 原始模式
            p_max_score = self.max_scores['position']
            p_score, bias_60, rsi = self._calculate_position_score_original(df, latest, p_max_score)

        # 保存位置指标到 signals
        res.signals['bias_60'] = bias_60
        res.signals['rsi'] = rsi

        res.sub_scores['position'] = p_score

        # 4. 风险惩罚 (扣分)
        max_drawdown = StatisticAnalyzer.calculate_max_drawdown(df)
        res.signals['max_drawdown'] = max_drawdown

        risk_penalty = 0.0
        if max_drawdown < self.risk_config['max_drawdown_threshold']:
            risk_penalty += 10

        res.sub_scores['risk_penalty'] = -min(risk_penalty, self.risk_config['max_penalty'])

        # 5. 总分计算
        total = f_score_normalized + t_score + p_score + res.sub_scores['risk_penalty']
        res.total_score = max(0.0, min(100.0, total))

        # 6. 生成 Action 和 Reasons
        self._generate_action(res, latest, bias_60, rsi)
        
        # 7. 增强信号字段 (V2)
        # 模拟判断是否可交易（简单逻辑，实际应检查停牌状态）
        res.signals['tradable'] = True 
        res.signals['risk_flags'] = []
        if latest['vol'] == 0:
            res.signals['tradable'] = False
            res.signals['risk_flags'].append("SUSPENDED")
            res.action = "HOLD" # 停牌只能持有
            res.top_reasons.append("停牌无法交易")
            
        # 补充基本面理由
        if fundamental.reasons:
            # 挑选重要的理由 (过滤掉部分)
            res.top_reasons.extend([r for r in fundamental.reasons if "低于" not in r][:2])

        return res

    def _calculate_trend_score_long_term(self, df: pd.DataFrame, latest: pd.Series, max_score: float) -> float:
        """
        计算长期模式的技术趋势得分（满分15分）

        长期持有对短期技术指标要求较低，主要确认趋势方向
        """
        score = 0.0

        # 价格 > MA60 (5分)
        if 'MA60' in latest and latest['close'] > latest['MA60']:
            score += 5

        # MA20 > MA60 (5分)
        if 'MA20' in latest and 'MA60' in latest and latest['MA20'] > latest['MA60']:
            score += 5

        # MACD 零轴上方 (5分)
        if 'MACD' in latest and latest['MACD'] > 0:
            score += 5

        return min(score, max_score)

    def _calculate_trend_score_original(self, df: pd.DataFrame, latest: pd.Series, max_score: float) -> float:
        """
        计算原始模式的技术趋势得分（满分30分）
        """
        score = 0.0

        # 均线趋势 (0-15分)
        if latest['close'] > latest['MA60']:
            score += 10
            if latest['MA20'] > latest['MA60']:
                score += 5

        # MACD 动能 (0-15分)
        if latest['MACD'] > 0:
            score += 5
        if latest['MACD_Hist'] > 0:
            score += 5
        if latest['MACD'] > latest.get('MACD_Signal', 0):
            score += 5

        return min(score, max_score)

    def _calculate_position_score_long_term(self, df: pd.DataFrame, latest: pd.Series, max_score: float) -> tuple:
        """
        计算长期模式的位置估值得分（满分25分）

        长期持有注重估值安全边际

        Returns:
            tuple: (score, bias_60, rsi)
        """
        score = 0.0
        bias_60 = 0.0
        rsi = 50.0

        # 乖离率 (0-15分) - 使用长期配置
        if 'MA60' in latest:
            bias_60 = (latest['close'] - latest['MA60']) / latest['MA60'] * 100

            for (low, high), points in cfg_ext.BIAS_SCORE_RULES.items():
                if low <= bias_60 < high:
                    score += points
                    break

        # RSI (0-10分)
        if 'RSI' in latest:
            rsi = latest['RSI']
            for (low, high), points in cfg_ext.RSI_SCORE_RULES.items():
                if low <= rsi < high:
                    score += points
                    break

        return min(score, max_score), bias_60, rsi

    def _calculate_position_score_original(self, df: pd.DataFrame, latest: pd.Series, max_score: float) -> tuple:
        """
        计算原始模式的位置估值得分（满分30分）

        Returns:
            tuple: (score, bias_60, rsi)
        """
        score = 0.0

        # 乖离率
        bias_60 = (latest['close'] - latest['MA60']) / latest['MA60'] * 100

        if -15 <= bias_60 <= 5:
            score += 20
        elif 5 < bias_60 <= 15:
            score += 10
        elif bias_60 > 20:
            score += 0
        elif bias_60 < -20:
            score += 15

        # RSI
        rsi = latest.get('RSI', 50)

        if rsi < 30:
            score += 10
        elif 30 <= rsi <= 55:
            score += 8
        elif rsi > 70:
            score += 0
        else:
            score += 5

        return min(score, max_score), bias_60, rsi

    def _generate_action(self, res: RankingResult, latest: pd.Series, bias_60: float, rsi: float):
        """生成操作建议"""
        # 默认 HOLD
        action = "HOLD"
        reasons = []

        # BUY 规则
        # 1. 趋势向上 且 回踩到位
        if latest['close'] > latest['MA60'] and -5 <= bias_60 <= 5:
            action = "BUY"
            reasons.append("上升趋势回踩均线")

        # 2. 超跌反弹
        if rsi < 30 and bias_60 < -10:
            action = "BUY"
            reasons.append("严重超跌(RSI<30)")

        # 3. 动能转强
        if latest['MACD_Hist'] > 0 and latest['MACD_Hist'] > latest.get('MACD_Hist_Pre', 0):
            if action == "HOLD": # 如果还没决定买，且位置不错
                if bias_60 < 10:
                    action = "BUY"
                    reasons.append("MACD动能增强")

        # SELL/REDUCE 规则 (优先级高于 BUY)
        if bias_60 > 20 or rsi > 75:
            action = "REDUCE"
            reasons.append("短线严重超买")

        if latest['close'] < latest['MA60'] and latest['MA20'] < latest['MA60']:
            if bias_60 > -5: # 刚跌破不久
                action = "SELL"
                reasons.append("趋势转弱跌破均线")

        res.action = action
        if reasons:
            res.top_reasons.extend(reasons)

        # 建议仓位 (简单映射)
        if action == "BUY": res.target_weight = 0.10
        elif action == "HOLD": res.target_weight = 0.05
        elif action == "REDUCE": res.target_weight = 0.02
        else: res.target_weight = 0.0
