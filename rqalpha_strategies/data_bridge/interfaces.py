# rqalpha_strategies/data_bridge/interfaces.py
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional, Protocol


@dataclass(frozen=True)
class TargetPosition:
    order_book_id: str          # 例如 "600519.XSHG"
    weight: float               # 0~1 目标权重
    score: Optional[float] = None
    reasons: Optional[List[str]] = None
    action: Optional[str] = None  # BUY/HOLD/REDUCE/SELL（来自你研究系统）
    
    # --- 增强字段 (V2) ---
    tradable: bool = True       # 当日是否可交易 (停牌/涨跌停/退市整理期)
    risk_flags: Optional[List[str]] = None  # 风险标签: ["ST", "SUSPENDED", "DELISTING", "HIGH_VOLATILITY"]
    fallback_action: Optional[str] = None   # 不可交易时的备选方案: "SKIP", "DELAY", "REPLACE"


@dataclass(frozen=True)
class UniverseSnapshot:
    asof: date
    universe: List[str]                    # 本期“关注池”（例如Top10或Top50）
    targets: List[TargetPosition]          # 本期目标持仓（Top10 + 权重）
    meta: Dict[str, object]                # 数据源、参数、版本等（可选）


class UniverseProvider(Protocol):
    """给策略提供：在某个日期应当使用的 universe + 目标仓位"""

    def get_snapshot(self, asof: date) -> UniverseSnapshot:
        ...

    def list_available_dates(self) -> List[date]:
        ...
