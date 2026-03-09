#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票数据分析项目配置
"""

# Tushare API Token
# 请从 https://tushare.pro 注册并获取你的 token
TUSHARE_TOKEN = "01a54974b5a09fd4d67825ba696a174a107d20b1e640ae644d8d856d"

# 数据存储路径
DATA_DIR = "./data"
CACHE_DIR = "./cache"

# 默认股票代码（示例：贵州茅台）
DEFAULT_STOCK_CODE = "600519.SH"

# 分析时间范围
START_DATE = "20200101"
END_DATE = "20241231"

# 技术指标参数
MA_PERIODS = [5, 10, 20, 30, 60, 120]  # 移动平均线周期
RSI_PERIOD = 14
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9

# ---------------------------------------------------------
# Top10 排序系统配置
# ---------------------------------------------------------

# 报告输出目录
REPORT_DIR = "./reports"

# 评分权重配置 (总分 100)
RANKING_WEIGHTS = {
    'fundamental': 40,  # 基本面权重
    'trend': 30,       # 趋势权重
    'position': 30,    # 位置/估值权重
}

# 风险惩罚配置 (扣分项)
RISK_PENALTY = {
    'max_drawdown_threshold': -0.30,  # 最大回撤超过 30% 开始扣分
    'max_penalty': 20                 # 最大扣分上限
}

# 基本面硬过滤阈值
FUNDAMENTAL_GATE = {
    'min_roe_avg': 5.0,     # 近3年平均ROE最小 5%
    'min_grossprofit_margin': 10.0, # 毛利率最小值
    'max_debt_to_asset': 80.0,      # 资产负债率最大值
}

# 择时参数
TIMING_PARAMS = {
    'bias_60_lower': -10,  # MA60乖离率低估区间
    'bias_60_upper': 10,   # MA60乖离率高估区间
    'rsi_buy_max': 55,     # RSI买入上限
    'rsi_sell_min': 70,    # RSI卖出下限
}

# ---------------------------------------------------------
# 邮件发送配置
# ---------------------------------------------------------
EMAIL_CONFIG = {
    "enabled": True,                    # 是否开启邮件发送
    "smtp_server": "smtp.163.com",      # SMTP服务器 (如 smtp.163.com, smtp.qq.com)
    "smtp_port": 465,                   # SMTP端口 (SSL通常为465)
    "sender_email": "jby037@163.com", # 发件人邮箱 (请修改)
    "sender_password": "your_auth_code",  # 授权码 (非登录密码，请修改)
    "receiver_email": "jby037@163.com",   # 收件人邮箱
}
