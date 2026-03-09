# rqalpha_strategies/strategies/long_top10_monthly.py
from __future__ import annotations

from datetime import date
from typing import Dict, List
import sys
import os

# 将项目根目录添加到 sys.path 以便导入 data_bridge
sys.path.append(os.getcwd())

from rqalpha.api import (
    logger,
    update_universe,
    order_target_percent,
)

from rqalpha_strategies.data_bridge.file_provider import FileUniverseProvider


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _normalize_weights(raw: Dict[str, float], max_w: float, min_w: float) -> Dict[str, float]:
    """把输入权重做裁剪 + 重新归一化，保证总和=1，且单票在[min_w,max_w]"""
    if not raw:
        return {}

    # 1) clamp
    clamped = {k: _clamp(float(v), min_w, max_w) for k, v in raw.items()}

    # 2) renormalize
    s = sum(clamped.values())
    if s <= 0:
        return {}
    return {k: v / s for k, v in clamped.items()}


def init(context):
    # 来自 config.yml 的 extra.context_vars
    # 在 RQAlpha 5.x 中，context.run_info 可能不再直接包含 config 对象，或者路径变了
    # 尝试直接从 context.config 获取（如果是新版本），或者回退
    
    try:
        # 尝试直接从 context 获取配置（某些版本支持）
        if hasattr(context, 'config'):
            config = context.config
        else:
            # 兼容旧方式，或者通过其他方式获取
            # RQAlpha 的 context 对象通常会包含 config
            # 如果不行，我们直接硬编码或者从环境变量读取作为 fallback，但这里先尝试修复访问路径
            # 实际上，config.yml 中的 extra 字段会被合并到 config 对象中
            from rqalpha.environment import Environment
            config = Environment.get_instance().config
            
        artifacts_root = config.extra.context_vars.get("artifacts_root")
        context.top_n = int(config.extra.context_vars.get("top_n", 10))
        context.rebalance_tradingday = int(config.extra.context_vars.get("rebalance_tradingday", 1))
        context.max_weight = float(config.extra.context_vars.get("max_weight", 0.15))
        context.min_weight = float(config.extra.context_vars.get("min_weight", 0.03))
        context.default_weight = float(config.extra.context_vars.get("default_weight", 0.10))
        context.require_artifacts = bool(config.extra.context_vars.get("require_artifacts", True))
    except Exception as e:
        logger.error(f"Error accessing config: {e}")
        # Fallback defaults if config access fails
        artifacts_root = "reports"
        context.top_n = 10
        context.rebalance_tradingday = 1
        context.max_weight = 0.15
        context.min_weight = 0.03
        context.default_weight = 0.10
        context.require_artifacts = False

    if not artifacts_root:
        raise ValueError("Missing extra.context_vars.artifacts_root in config.yml")

    context.provider = FileUniverseProvider(artifacts_root)

    # 月度调仓：每月第1个交易日执行 rebalance
    scheduler.run_monthly(rebalance, tradingday=context.rebalance_tradingday)

    logger.info(
        f"[init] artifacts_root={artifacts_root}, top_n={context.top_n}, "
        f"tradingday={context.rebalance_tradingday}"
    )


def rebalance(context, bar_dict):
    asof: date = context.now.date()
    logger.info(f"[rebalance] asof={asof}")

    try:
        snap = context.provider.get_snapshot(asof)
    except FileNotFoundError as e:
        msg = f"[rebalance] snapshot missing: {e}"
        if context.require_artifacts:
            logger.error(msg)
            return
        logger.warning(msg)
        return

    # 1) 更新 universe（覆盖式）
    update_universe(snap.universe)

    # 2) 组装目标权重
    raw_weights: Dict[str, float] = {}
    for t in snap.targets[: context.top_n]:
        w = float(t.weight) if t.weight is not None else context.default_weight
        raw_weights[t.order_book_id] = w

    weights = _normalize_weights(raw_weights, context.max_weight, context.min_weight)

    # 3) 先清掉不在目标里的持仓（可选：保留观察仓就改这里）
    current_positions = list(context.stock_account.positions.keys())
    for obid in current_positions:
        if obid not in weights:
            order_target_percent(obid, 0.0)

    # 4) 下单到目标权重（股票目标比例下单）
    for obid, w in weights.items():
        order_target_percent(obid, w)

    # 5) 打印解释（可观测性）
    top_lines = []
    for t in snap.targets[: min(len(snap.targets), context.top_n)]:
        top_lines.append(f"{t.order_book_id} w={raw_weights.get(t.order_book_id):.3f} action={t.action} score={t.score}")
    logger.info("[rebalance] targets:\n" + "\n".join(top_lines))


def handle_bar(context, bar_dict):
    # 日线回测里一般不需要逐bar交易；留空即可
    return
