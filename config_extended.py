#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
长期持有买入池系统配置文件
针对 5-10 年长期持有的投资策略
"""

# ==================== 基础配置 ====================
# Tushare API Token (继承自主配置)
try:
    from config import TUSHARE_TOKEN
except:
    TUSHARE_TOKEN = ""

# 数据存储路径
LONG_TERM_DIR = "./reports/long_term"
POSITIONS_DIR = "./positions"
CACHE_DIR = "./cache"
BACKUP_DIR = "./backups"

# 数据库路径
POSITIONS_DB = "./positions.db"

# 默认分析日期（如为空则使用今天）
DEFAULT_DATE = ""

# 分析时间范围（用于历史数据获取）
HISTORY_START_DATE = "20200101"
HISTORY_END_DATE = "20241231"

# ==================== 核心参数 ====================
# 买入池规模
POOL_SIZE = 10  # 每天生成10只股票

# 持有周期
HOLDING_PERIOD_YEARS = (5, 10)  # 5-10年

# ==================== 评分权重配置 ====================
# 长期持有模式权重
LONG_TERM_WEIGHTS = {
    'fundamental': 70,  # 基本面权重 (成长性优化：提升至70%)
    'trend': 20,        # 趋势权重 (成长性优化：提升至20%)
    'position': 10,     # 位置/估值权重 (成长性优化：降低至10%)
}

# 原始模式权重（保留用于对比）
ORIGINAL_WEIGHTS = {
    'fundamental': 40,
    'trend': 30,
    'position': 30,
}

# 当前使用的模式: 'long_term' 或 'original'
CURRENT_MODE = 'long_term'

# ==================== 基本面筛选配置 ====================
# 硬过滤阈值（不满足则直接淘汰）
# 成长性优化：适当放宽标准，筛选更多优质成长股
FUNDAMENTAL_GATE = {
    'min_roe_avg': 18.0,           # 近3年平均ROE ≥ 18% (成长型企业通常ROE略低)
    'min_net_profit_growth': 12.0,   # 净利润增长率 ≥ 12% (关注可持续增长)
    'max_debt_to_asset': 65.0,      # 资产负债率 ≤ 65% (成长期企业合理负债水平)
    'min_grossprofit_margin': 28.0,  # 毛利率 ≥ 28% (成长股产品竞争力)
    'min_cash_ratio': 0.75,          # 净利润现金比率 ≥ 75% (适度降低)
}

# 基本面评分规则（满分60分）
FUNDAMENTAL_SCORE_RULES = {
    'roe': {           # ROE评分 (0-20分) - 成长性优化
        30: 20,       # ≥30% (卓越)
        25: 18,       # ≥25% (优秀)
        20: 16,       # ≥20% (良好)
        18: 14,       # ≥18% (基准 - 新增)
        15: 12,       # ≥15% (合格)
    },
    'growth': {        # 增长性评分 (0-15分) - 成长性优化
        40: 15,       # 净利润增长率 ≥40% (卓越)
        30: 12,       # 净利润增长率 ≥30% (优秀)
        20: 10,       # 净利润增长率 ≥20% (良好)
        12: 8,        # ≥12% (基准 - 新增，关注可持续增长)
        10: 5,        # ≥10%
    },
    'margin': {        # 毛利率评分 (0-10分) - 成长性优化
        60: 10,       # ≥60% (卓越)
        50: 8,        # ≥50% (优秀)
        40: 7,        # ≥40% (良好)
        30: 6,        # ≥30% (基准 - 新增，产品竞争力强)
        25: 5,        # ≥25% (合格)
    },
    'debt': {          # 负债率评分 (0-10分)
        30: 10,       # ≤30%
        50: 7,        # ≤50%
        70: 4,        # ≤70%
    },
    'cash': {          # 现金流评分 (0-5分)
        1.0: 5,       # ≥100%
        0.8: 3,        # ≥80%
    },
}

# 行业地位评分（满分0分-5分，基于市值排名）
MARKET_CAP_RANK_SCORE = {
    (0, 10): 5,      # 前10%
    (10, 20): 4,      # 前10-20%
    (20, 30): 3,      # 前20-30%
}

# 分红能力评分（满分0分-5分）
DIVIDEND_SCORE = {
    'consistent_3y': 5,   # 连续3年分红
    'consistent_2y': 3,   # 连续2年分红
    'recent': 1,           # 最近有分红
}

# ==================== 技术趋势配置 ====================
# 技术评分权重（满分20分）- 成长性优化
TECHNICAL_SCORE_RULES = {
    'ma60': 7,           # 价格 > MA60: 7分 (提高2分)
    'ma_arrangement': 7,  # MA20 > MA60 > MA120: 7分 (提高2分)
    'volume': 5,          # 近20日平均成交量 > 0: 5分 (提高2分)
    'not_high': 3,        # 非历史最高点: 3分 (提高1分)
    'momentum': 1,        # 新增动量因子 (1分)
}

# ==================== 估值/位置配置 ====================
# 估值评分权重（满分25分）
POSITION_SCORE_RULES = {
    'bias': 15,           # 乖离率评分（满分15分）
    'rsi': 10,            # RSI评分（满分10分）
}

# 乖离率评分（成长性优化：拓宽合理区间）
BIAS_SCORE_RULES = {
    (-30, -20): 3,      # 超大超跌区间（降低2分）
    (-20, -12): 6,      # 超跌区间（降低1分）
    (-12, -8): 8,         # 合理区间（新增）
    (-8, 0): 10,       # 黄金区间（减少2分）
    (0, 8): 10,       # 强势区间（保持8分，降低2分）
    (8, 20): 5,        # 追涨区间（新增）
    (20, 30): 2,        # 超高风险区间（降低1分）
}

# RSI评分（成长性优化：提高中性区间权重）
RSI_SCORE_RULES = {
    (0, 35): 8,         # 超卖（减少2分）
    (35, 50): 8,         # 蓄势（保持）
    (50, 65): 5,         # 中性（减少2分）
    (65, 100): 0,       # 超买（保持）
}

# ==================== 全市场过滤配置 ====================
# 排除规则
FILTER_RULES = {
    'exclude_st': True,          # 排除ST股
    'exclude_kcb': True,         # 排除科创板（代码688开头）
    'exclude_bse': True,         # 排除北交所（代码8/4开头）
    'exclude_suspended': True,    # 排除停牌股
    'exclude_new': False,        # 排除上市不满1年的新股（长期持有策略建议关闭，由基本面分析决定）
    'min_market_cap': 50,       # 最小市值（亿元）
    'max_pe': None,             # PE上限（None表示不设限）
}

# ST股识别关键词
ST_KEYWORDS = ['ST', '*ST', 'SST', 'S*ST']

# 科创板代码前缀
KCB_PREFIXES = ['688', '689']

# 北交所代码前缀
BSE_PREFIXES = ['8', '4']

# ==================== 持仓跟踪配置 ====================
# 持仓状态
POSITION_STATUS = {
    'HOLDING': '持有中',
    'SOLD': '已卖出',
    'WATCH': '观察中',
    'WARN': '预警',
}

# 年度检视配置
ANNUAL_REVIEW_CONFIG = {
    'review_month': 1,           # 每年1月进行检视
    'roe_decline_threshold': 5.0,  # ROE下降阈值（%）
    'growth_negative': True,      # 净利润负增长触发警告
    'rank_decline_threshold': 20, # 行业排名下降阈值（%）
}

# 检视动作建议
REVIEW_ACTIONS = {
    'HOLD': '继续持有',
    'SELL': '建议卖出',
    'REDUCE': '建议减仓',
}

# ==================== 风险控制配置 ====================
# 风险预警阈值
RISK_THRESHOLDS = {
    'max_single_weight': 0.15,       # 单只股票最大权重 15%
    'max_industry_weight': 0.30,     # 单行业最大权重 30%
    'max_volatility': 0.50,          # 最大波动率 50%
    'max_drawdown_warning': -0.15,   # 回撤预警 -15%
    'max_drawdown_critical': -0.30,  # 回撤警戒 -30%
}

# ==================== 邮件通知配置 ====================
EMAIL_CONFIG = {
    "enabled": True,
    "smtp_server": "smtp.163.com",
    "smtp_port": 465,
    "sender_email": "your_email@163.com",
    "sender_password": "your_auth_code",
    "receiver_email": "your_email@163.com",
}

# 邮件主题模板
EMAIL_SUBJECT_TEMPLATE = "📊 长期买入池日报 - {date}"

# ==================== 备份配置 ====================
BACKUP_CONFIG = {
    'enabled': True,
    'retention_days': 90,      # 保留天数
    'backup_time': '23:00',    # 备份时间
}

# ==================== 性能配置 ====================
PERFORMANCE_CONFIG = {
    'max_workers': 10,          # 最大并发线程数
    'batch_size': 100,          # 批量获取股票数量
    'cache_expire_hours': 24,   # 缓存过期时间（小时）
    'timeout_seconds': 30,      # 请求超时时间
}

# ==================== 输出配置 ====================
OUTPUT_FORMATS = ['csv', 'json']

# 输出字段列表
OUTPUT_FIELDS = [
    'ts_code',          # 股票代码
    'name',            # 股票名称
    'total_score',      # 总分
    'fundamental_score', # 基本面得分
    'trend_score',      # 趋势得分
    'position_score',   # 位置得分
    'risk_score',       # 风险得分
    'close',           # 当前价格
    'pe',              # PE
    'pb',              # PB
    'roe',             # ROE
    'industry',        # 行业
    'action',          # 操作建议
    'reasons',         # 推荐理由
    'buy_date',       # 建议买入日期
]

# ==================== 日志配置 ====================
LOG_CONFIG = {
    'level': 'INFO',
    'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    'log_file': './logs/long_term_pool.log',
}

# ==================== 调试配置 ====================
DEBUG_MODE = False

# 调试模式下使用小规模股票池测试
DEBUG_POOL_SIZE = 5

# ==================== 行业配置 ====================
# 重点关注的行业（可选）
PRIORITY_INDUSTRIES = [
    '银行', '食品饮料', '医药生物', '电子', '计算机',
    '电气设备', '机械设备', '汽车', '家用电器', '化工'
]

# 行业分类映射（简化版）
INDUSTRY_MAPPING = {
    # 可根据需要扩展
}

# ==================== 常量定义 ====================
# 评分满分
MAX_SCORES = {
    'fundamental': 60,
    'trend': 15,
    'position': 25,
    'total': 100,
}

# 版本号
VERSION = "1.0.0"

# ==================== 初始化检查 ====================
def validate_config():
    """验证配置有效性"""
    errors = []

    # 检查必填配置
    if not TUSHARE_TOKEN:
        errors.append("TUSHARE_TOKEN 未配置")

    # 检查权重总和
    weights = LONG_TERM_WEIGHTS
    total = sum(weights.values())
    if abs(total - 100) > 0.1:
        errors.append(f"权重总和不为100: {total}")

    if errors:
        print("⚠️  配置验证错误:")
        for err in errors:
            print(f"  - {err}")
        return False

    print("✅ 配置验证通过")
    return True

if __name__ == '__main__':
    # 验证配置
    validate_config()

    # 打印关键配置
    print("\n=== 长期买入池系统配置 ===")
    print(f"买入池规模: {POOL_SIZE}")
    print(f"持有周期: {HOLDING_PERIOD_YEARS[0]}-{HOLDING_PERIOD_YEARS[1]}年")
    print(f"评分权重: 基本面{LONG_TERM_WEIGHTS['fundamental']}% "
          f"+ 趋势{LONG_TERM_WEIGHTS['trend']}% "
          f"+ 位置{LONG_TERM_WEIGHTS['position']}%")
    print(f"全市场过滤: {'开启' if FILTER_RULES['exclude_st'] else '关闭'}")
    print(f"邮件通知: {'开启' if EMAIL_CONFIG['enabled'] else '关闭'}")
