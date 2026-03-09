
import config
from data_fetcher import StockDataFetcher
from analyzer import TechnicalAnalyzer
import pandas as pd
import time

# 候选股票池（名称作为注释）
TARGET_STOCKS = {
    '600519.SH': '贵州茅台', # 白酒龙头
    '300750.SZ': '宁德时代', # 锂电龙头
    '601318.SH': '中国平安', # 保险龙头
    '600036.SH': '招商银行', # 银行龙头
    '600900.SH': '长江电力', # 电力龙头
    '300760.SZ': '迈瑞医疗', # 医疗器械
    '000333.SZ': '美的集团', # 家电龙头
    '601899.SH': '紫金矿业', # 有色龙头
    '002594.SZ': '比亚迪',   # 新能源车
    '600887.SH': '伊利股份'  # 乳业龙头
}

def analyze_stock_status(ts_code, name, fetcher):
    print(f"正在分析 {name} ({ts_code})...")
    
    # 获取最近1年的数据（足够计算MA60等）
    # 注意：为了确保有足够数据计算MA60，获取过去400天
    end_date = pd.Timestamp.now().strftime('%Y%m%d')
    start_date = (pd.Timestamp.now() - pd.Timedelta(days=400)).strftime('%Y%m%d')
    
    try:
        df = fetcher.get_daily_data(ts_code, start_date, end_date)
        if df.empty or len(df) < 60:
            print(f"数据不足: {len(df)} 行")
            return None
        
        # 计算技术指标
        df = TechnicalAnalyzer.calculate_all_indicators(df)
        
        # 获取最新一条数据
        latest = df.iloc[-1]
        
        # 计算乖离率 (Bias)
        bias_60 = (latest['close'] - latest['MA60']) / latest['MA60'] * 100
        
        # 简单的状态判断
        status = {
            'name': name,
            'ts_code': ts_code,
            'date': latest['trade_date'].strftime('%Y-%m-%d'),
            'price': latest['close'],
            'ma60': latest['MA60'],
            'bias_60': bias_60, # 正值代表在均线上方，负值在下方
            'rsi': latest['RSI'],
            'macd': latest['MACD'],
            'macd_hist': latest['MACD_Hist']
        }
        
        return status
        
    except Exception as e:
        print(f"分析失败: {e}")
        return None

def generate_advice(status):
    advice = {}
    
    # 建仓建议
    buy_signals = []
    if status['bias_60'] < -5:
        buy_signals.append("股价低于60日均线超过5%，处于低估区域")
    elif abs(status['bias_60']) < 2:
        buy_signals.append("股价回踩60日均线附近，获支撑可关注")
        
    if status['rsi'] < 30:
        buy_signals.append("RSI超卖(<30)，短期反弹概率大")
    elif status['rsi'] < 45:
        buy_signals.append("RSI处于相对低位")
        
    if status['macd_hist'] > 0 and status['macd'] < 0:
        buy_signals.append("MACD水下金叉或绿柱缩短，动能转强")
        
    advice['buy_timing'] = "、".join(buy_signals) if buy_signals else "当前趋势未出现明显低吸信号，建议等待回调或右侧突破"
    
    # 卖出建议
    sell_signals = []
    if status['bias_60'] > 15:
        sell_signals.append("乖离率过大(>15%)，注意回调风险")
        
    if status['rsi'] > 70:
        sell_signals.append("RSI超买(>70)")
        
    advice['sell_timing'] = "、".join(sell_signals) if sell_signals else "趋势健康，可持有"
    
    return advice

def main():
    fetcher = StockDataFetcher(config.TUSHARE_TOKEN)
    
    results = []
    
    for ts_code, name in TARGET_STOCKS.items():
        status = analyze_stock_status(ts_code, name, fetcher)
        if status:
            advice = generate_advice(status)
            status.update(advice)
            results.append(status)
        time.sleep(1) # 避免频繁请求
        
    print("\n" + "="*80)
    print(f"{'股票名称':<8} {'代码':<10} {'现价':<8} {'RSI':<6} {'MA60乖离':<10} {'建仓建议'}")
    print("="*80)
    
    for res in results:
        print(f"{res['name']:<8} {res['ts_code']:<10} {res['price']:<8.2f} {res['rsi']:<6.1f} {res['bias_60']:<10.1f}% {res['buy_timing']}")
        
    print("\n详细分析报告已生成。")

if __name__ == '__main__':
    main()
