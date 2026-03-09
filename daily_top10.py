#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
每日 Top10 股票池排序流水线
入口脚本
"""
import argparse
import os
import logging
import pandas as pd
import json
from datetime import datetime, timedelta
import config
from data_fetcher import StockDataFetcher
from analyzer import TechnicalAnalyzer
from pool_provider import PoolProvider
from fundamental_filter import FundamentalFilter
from ranking_engine import RankingEngine
from mailer import ReportMailer

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('daily_top10.log', mode='w')
    ]
)
logger = logging.getLogger(__name__)

def main():
    parser = argparse.ArgumentParser(description="每日股票池排序 Top10 系统")
    parser.add_argument('--pool', type=str, required=True, help="股票池文件路径 (.csv/.json)")
    parser.add_argument('--date', type=str, default=datetime.now().strftime('%Y%m%d'), help="分析日期 YYYYMMDD")
    parser.add_argument('--top', type=int, default=10, help="输出Top N数量")
    parser.add_argument('--lookback_years', type=int, default=2, help="回看数据年数")
    parser.add_argument('--output_dir', type=str, default=config.REPORT_DIR, help="输出目录")
    
    args = parser.parse_args()
    
    # 1. 准备环境
    report_date_dir = os.path.join(args.output_dir, args.date)
    os.makedirs(report_date_dir, exist_ok=True)
    logger.info(f"启动 Top10 排序任务, 日期: {args.date}")
    
    # 2. 读取股票池
    stocks = PoolProvider.load_pool(args.pool)
    if not stocks:
        logger.error("股票池为空或读取失败，退出")
        return
    logger.info(f"成功加载股票池: {len(stocks)} 只")
    
    # 3. 初始化组件
    fetcher = StockDataFetcher(config.TUSHARE_TOKEN)
    f_filter = FundamentalFilter(fetcher)
    engine = RankingEngine()
    
    # 预加载股票基础信息以获取名称
    stock_basics = fetcher.get_stock_basic()
    name_map = {}
    if not stock_basics.empty:
        name_map = stock_basics.set_index('ts_code')['name'].to_dict()
    
    results = []
    
    # 计算时间范围
    end_date = args.date
    start_date = (pd.to_datetime(end_date) - pd.Timedelta(days=365 * args.lookback_years)).strftime('%Y%m%d')
    
    # 4. 循环处理
    for idx, ts_code in enumerate(stocks):
        logger.info(f"[{idx+1}/{len(stocks)}] 处理 {ts_code} ...")
        
        try:
            # 4.1 获取基本面
            fundamental_res = f_filter.analyze(ts_code)
            
            # 4.2 获取行情数据
            df = fetcher.get_daily_data(ts_code, start_date, end_date)
            
            if df.empty or len(df) < 120: # 至少需要120天数据计算MA120
                logger.warning(f"{ts_code} 行情数据不足，跳过")
                continue
                
            # 4.3 计算技术指标
            df = TechnicalAnalyzer.calculate_all_indicators(df)
            
            # 辅助：计算前一天的 MACD Hist 用于判断动能变化
            df['MACD_Hist_Pre'] = df['MACD_Hist'].shift(1)
            
            # 4.4 综合评分
            rank_res = engine.score(ts_code, df, fundamental_res)
            
            # 补充名称
            rank_res.name = name_map.get(ts_code, "")
            
            # 转换 results 为字典以便输出
            res_dict = {
                'ts_code': rank_res.ts_code,
                'name': rank_res.name,
                'total_score': round(rank_res.total_score, 1),
                'action': rank_res.action,
                'target_weight': rank_res.target_weight,
                'fundamental_score': round(rank_res.sub_scores.get('fundamental', 0), 1),
                'trend_score': round(rank_res.sub_scores.get('trend', 0), 1),
                'position_score': round(rank_res.sub_scores.get('position', 0), 1),
                'risk_penalty': round(rank_res.sub_scores.get('risk_penalty', 0), 1),
                'reasons': " | ".join(rank_res.top_reasons),
                'close': df.iloc[-1]['close'],
                'is_partial': fundamental_res.is_partial,
                # 增强字段
                'tradable': rank_res.signals.get('tradable', True),
                'risk_flags': rank_res.signals.get('risk_flags', []),
                'fallback_action': rank_res.signals.get('fallback_action')
            }
            results.append(res_dict)
            
        except Exception as e:
            logger.error(f"处理 {ts_code} 发生异常: {e}", exc_info=True)
            
    # 5. 排序与输出
    if not results:
        logger.warning("没有生成任何有效结果")
        return
        
    # 按总分降序
    df_results = pd.DataFrame(results)
    df_results = df_results.sort_values('total_score', ascending=False).reset_index(drop=True)
    
    # Top N
    df_top = df_results.head(args.top)
    
    # 文件路径
    full_csv = os.path.join(report_date_dir, 'ranking_full.csv')
    top_csv = os.path.join(report_date_dir, f'top{args.top}.csv')
    full_json = os.path.join(report_date_dir, 'ranking_full.json')
    top_json = os.path.join(report_date_dir, f'top{args.top}.json')
    
    # 保存
    df_results.to_csv(full_csv, index=False, encoding='utf-8-sig')
    df_top.to_csv(top_csv, index=False, encoding='utf-8-sig')
    
    df_results.to_json(full_json, orient='records', force_ascii=False, indent=2)
    df_top.to_json(top_json, orient='records', force_ascii=False, indent=2)
    
    logger.info(f"报告已生成: {report_date_dir}")
    
    # 6. 控制台摘要
    print("\n" + "="*80)
    print(f"Top {args.top} 推荐名单 ({args.date})")
    print("="*80)
    print(f"{'代码':<10} {'名称':<8} {'总分':<6} {'操作':<8} {'仓位':<6} {'现价':<8} {'理由'}")
    print("-" * 80)
    for _, row in df_top.iterrows():
        reasons = row['reasons'][:30] + "..." if len(row['reasons']) > 30 else row['reasons']
        name = row.get('name', '')
        print(f"{row['ts_code']:<10} {name:<8} {row['total_score']:<6} {row['action']:<8} {row['target_weight']:<6} {row['close']:<8.2f} {reasons}")
    print("="*80)
    
    # 7. 发送邮件
    try:
        mailer = ReportMailer()
        # 将 ranking_full.csv 作为附件发送，正文包含 Top10 表格
        mailer.send_report(args.date, df_top, attachment_path=full_csv)
    except Exception as e:
        logger.error(f"邮件发送流程异常: {e}")

if __name__ == '__main__':
    main()
