#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
基本面筛选与评分模块
"""
import pandas as pd
import numpy as np
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
import config
from data_fetcher import StockDataFetcher

@dataclass
class FundamentalResult:
    """基本面分析结果"""
    pass_gate: bool = False
    quality_score: float = 0.0
    is_partial: bool = False
    reasons: List[str] = field(default_factory=list)
    raw_metrics: Dict[str, Any] = field(default_factory=dict)

class FundamentalFilter:
    """基本面过滤器"""
    
    def __init__(self, fetcher: StockDataFetcher):
        self.fetcher = fetcher
        self.gate_config = config.FUNDAMENTAL_GATE

    def analyze(self, ts_code: str) -> FundamentalResult:
        """
        分析单只股票的基本面
        
        Args:
            ts_code: 股票代码
            
        Returns:
            FundamentalResult
        """
        result = FundamentalResult()
        
        # 1. 获取财务数据
        # 注意：这里使用 get_fina_indicator 获取 Tushare 的衍生财务指标
        # 如果失败，data_fetcher 已经处理了异常并返回空 DataFrame
        df = self.fetcher.get_fina_indicator(ts_code)
        
        if df.empty:
            result.is_partial = True
            result.pass_gate = True # 数据缺失不直接卡死，但在评分阶段会受限
            result.quality_score = 0.0 # 默认0分
            result.reasons.append("财务数据获取失败(Partial Mode)")
            return result
        
        # 取最近 12 个季度（3年）的数据进行分析
        df = df.head(12)
        if len(df) < 4: # 数据太少，无法有效分析
            result.is_partial = True
            result.reasons.append("财务数据不足4个季度")
            result.pass_gate = False # 严重缺失直接不过
            return result
            
        # 提取关键指标序列 (假设列名符合 Tushare 规范)
        # roe: 净资产收益率
        # gross_margin: 毛利率
        # debt_to_assets: 资产负债率
        # netprofit_yoy: 净利润同比增长率
        
        try:
            roe_list = df['roe'].dropna()
            grossprofit_margin_list = df['grossprofit_margin'].dropna()
            debt_to_assets_list = df['debt_to_assets'].dropna()
            
            # 计算平均值
            avg_roe = roe_list.mean() if not roe_list.empty else 0
            avg_gross = grossprofit_margin_list.mean() if not grossprofit_margin_list.empty else 0
            last_debt = debt_to_assets_list.iloc[0] if not debt_to_assets_list.empty else 0
            
            result.raw_metrics = {
                'avg_roe': avg_roe,
                'avg_gross': avg_gross,
                'last_debt': last_debt
            }
            
            # 2. 硬过滤 Gate
            reasons = []
            pass_gate = True
            
            if avg_roe < self.gate_config['min_roe_avg']:
                pass_gate = False
                reasons.append(f"三年平均ROE({avg_roe:.1f}%)低于阈值({self.gate_config['min_roe_avg']}%)")
                
            if avg_gross < self.gate_config['min_grossprofit_margin']:
                pass_gate = False
                reasons.append(f"平均毛利率({avg_gross:.1f}%)低于阈值({self.gate_config['min_grossprofit_margin']}%)")
                
            if last_debt > self.gate_config['max_debt_to_asset']:
                pass_gate = False
                reasons.append(f"资产负债率({last_debt:.1f}%)过高")
            
            result.pass_gate = pass_gate
            result.reasons.extend(reasons)
            
            # 3. 质量评分 (总分 40 分)
            # 评分逻辑：
            # ROE (0-15分): >20%得15分, >15%得12分, >10%得8分, >5%得4分
            # 毛利率 (0-10分): >40%得10分, >30%得8分, >20%得5分
            # 负债率 (0-5分): <40%得5分, <60%得3分
            # 增长性 (0-10分): 结合净利润增长率 (简单处理，若最近一期 > 10% 加分)
            
            score = 0.0
            
            # ROE 得分
            if avg_roe >= 20: score += 15
            elif avg_roe >= 15: score += 12
            elif avg_roe >= 10: score += 8
            elif avg_roe >= 5: score += 4
            
            # 毛利率得分
            if avg_gross >= 40: score += 10
            elif avg_gross >= 30: score += 8
            elif avg_gross >= 20: score += 5
            elif avg_gross >= 10: score += 2
            
            # 负债率得分
            if last_debt <= 40: score += 5
            elif last_debt <= 60: score += 3
            
            # 简单增长性 (查看最近一期同比)
            if 'netprofit_yoy' in df.columns:
                last_growth = df['netprofit_yoy'].iloc[0]
                if last_growth > 20: score += 10
                elif last_growth > 10: score += 6
                elif last_growth > 0: score += 3
                
            result.quality_score = min(score, 40.0) # 上限40
            
            # 添加优点描述
            if avg_roe > 15: result.reasons.append("ROE表现优异")
            if avg_gross > 30: result.reasons.append("产品毛利高")
            if last_debt < 40: result.reasons.append("财务结构健康")
            
        except Exception as e:
            print(f"基本面分析出错 {ts_code}: {e}")
            result.is_partial = True
            result.pass_gate = True # 降级通过
            result.quality_score = 10.0 # 给个保底分
            result.reasons.append(f"分析过程异常: {str(e)}")
            
        return result
