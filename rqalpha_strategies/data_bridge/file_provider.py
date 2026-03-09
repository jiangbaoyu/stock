# rqalpha_strategies/data_bridge/file_provider.py
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from typing import List

from .interfaces import TargetPosition, UniverseProvider, UniverseSnapshot


def _parse_yyyymmdd(s: str) -> date:
    return datetime.strptime(s, "%Y%m%d").date()


class FileUniverseProvider(UniverseProvider):
    """
    读取你研究系统 daily pipeline 产物：
      core_research/artifacts/YYYYMMDD/top10.json
    """

    def __init__(self, artifacts_root: str):
        self.root = Path(artifacts_root)

    def list_available_dates(self) -> List[date]:
        dates: List[date] = []
        if not self.root.exists():
            return dates
        for p in self.root.iterdir():
            if p.is_dir() and len(p.name) == 8 and p.name.isdigit():
                dates.append(_parse_yyyymmdd(p.name))
        dates.sort()
        return dates

    def get_snapshot(self, asof: date) -> UniverseSnapshot:
        folder = self.root / asof.strftime("%Y%m%d")
        top10_path = folder / "top10.json"
        meta_path = folder / "meta.json"

        if not top10_path.exists():
            raise FileNotFoundError(f"top10.json not found: {top10_path}")

        with top10_path.open("r", encoding="utf-8") as f:
            payload = json.load(f)

        # 约定 top10.json 格式（你可以按这个 schema 输出）
        # {
        #   "date":"20260204",
        #   "targets":[{"code":"600519.XSHG","weight":0.10,"score":92.1,"reasons":[...],"action":"HOLD"}, ...]
        # }
        targets = []
        # 处理可能的数据格式差异，优先兼容列表或字典中的targets字段
        items = payload if isinstance(payload, list) else payload.get("targets", [])
        
        for item in items:
            # 兼容 daily_top10.py 的输出字段 ts_code
            code = item.get("code") or item.get("ts_code")
            # 简单的代码转换（兼容 Tushare .SH/.SZ 到 RQAlpha .XSHG/.XSHE）
            # 注意：这只是一个简单的转换，实际情况可能更复杂，特别是对于北交所等
            if code and code.endswith(".SH"):
                code = code.replace(".SH", ".XSHG")
            elif code and code.endswith(".SZ"):
                code = code.replace(".SZ", ".XSHE")
                
            targets.append(
                TargetPosition(
                    order_book_id=code,
                    weight=float(item.get("target_weight", item.get("weight", 0.0))),
                    score=float(item.get("total_score", item.get("score", 0.0))),
                    reasons=item.get("reasons", "").split(" | ") if isinstance(item.get("reasons"), str) else item.get("reasons"),
                    action=item.get("action"),
                )
            )

        universe = [t.order_book_id for t in targets]

        meta = {}
        if meta_path.exists():
            with meta_path.open("r", encoding="utf-8") as f:
                meta = json.load(f)

        return UniverseSnapshot(asof=asof, universe=universe, targets=targets, meta=meta)
