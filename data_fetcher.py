#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tushare 数据获取模块
"""
import os
import pandas as pd
import tushare as ts
import akshare as ak
from datetime import datetime, timedelta
import pickle

class StockDataFetcher:
    """股票数据获取器"""
    
    def __init__(self, token, cache_dir='./cache'):
        """
        初始化
        
        Args:
            token: Tushare API token
            cache_dir: 缓存目录
        """
        self.token = token
        try:
            self.pro = ts.pro_api(token)
        except:
            self.pro = None
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
        self.use_fallback = True  # 默认使用 AkShare 作为主要数据源
    
    def get_daily_data(self, ts_code, start_date, end_date, use_cache=True):
        """
        获取日线行情数据
        """
        cache_file = f"{self.cache_dir}/{ts_code}_{start_date}_{end_date}.pkl"
        
        # 尝试读取缓存
        if use_cache and os.path.exists(cache_file):
            with open(cache_file, 'rb') as f:
                return pickle.load(f)
        
        df = pd.DataFrame()
        
        # 如果之前已经确认需要降级，或者 Tushare 初始化失败，直接使用 AkShare
        if self.use_fallback or self.pro is None:
            df = self._get_from_akshare(ts_code, start_date, end_date)
        else:
            try:
                # 优先尝试从 Tushare 获取数据
                df = self.pro.daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
            except Exception as e:
                print(f"Tushare 接口调用失败，自动切换至 AkShare 模式...")
                self.use_fallback = True  # 标记后续请求直接走 AkShare
                df = self._get_from_akshare(ts_code, start_date, end_date)
        
        if df.empty:
            print(f"警告: 未能获取到 {ts_code} 的数据")
            return df

        # 按日期排序
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        df = df.sort_values('trade_date')
        df.reset_index(drop=True, inplace=True)
        
        # 保存缓存
        if use_cache:
            with open(cache_file, 'wb') as f:
                pickle.dump(df, f)
        
        return df

    def _get_from_akshare(self, ts_code, start_date, end_date):
        """内部方法：从 AkShare 获取数据"""
        try:
            # 提取股票代码（去除后缀）
            symbol = ts_code.split('.')[0]
            # AkShare 格式转换
            ak_df = ak.stock_zh_a_hist(symbol=symbol, start_date=start_date, end_date=end_date, adjust="qfq")
            if not ak_df.empty:
                # 映射列名
                rename_dict = {
                    '日期': 'trade_date',
                    '开盘': 'open',
                    '收盘': 'close',
                    '最高': 'high',
                    '最低': 'low',
                    '成交量': 'vol',
                    '成交额': 'amount'
                }
                df = ak_df.rename(columns=rename_dict)
                # 确保包含 ts_code
                df['ts_code'] = ts_code
                return df
        except Exception as ak_e:
            print(f"AkShare 接口调用失败: {ak_e}")
        return pd.DataFrame()
    
    def get_stock_basic(self, exchange='', use_cache=True):
        """
        获取股票基础信息

        Args:
            exchange: 交易所（'SSE'=上交所, 'SZSE'=深交所, ''=全部）
            use_cache: 是否使用缓存（默认True）

        Returns:
            DataFrame: 股票基础信息
        """
        # 缓存文件路径（24小时有效期）
        cache_file = f"{self.cache_dir}/stock_basic_cache.pkl"
        cache_expire_seconds = 24 * 3600  # 24小时

        # 优先使用缓存
        if use_cache and os.path.exists(cache_file):
            import time
            cache_age = time.time() - os.path.getmtime(cache_file)
            if cache_age < cache_expire_seconds:
                try:
                    with open(cache_file, 'rb') as f:
                        return pickle.load(f)
                except:
                    pass  # 缓存损坏，重新获取

        # 缓存不存在或过期，从 AkShare 获取
        print("从 AkShare 获取股票列表（仅首次需要，后续使用缓存）...")
        try:
            # 使用 AkShare 获取实时行情
            df = ak.stock_zh_a_spot_em()
            # AkShare 返回的实际列名
            rename_map = {
                '序号': 'index',
                '代码': 'code',
                '名称': 'name',
                '最新价': 'price',
                '涨跌幅': 'change_pct',
                '涨跌额': 'change',
                '成交量': 'volume',
                '成交额': 'amount',
                '振幅': 'amplitude',
                '最高': 'highest',
                '最低': 'lowest',
                '今开': 'open',
                '昨收': 'prev_close',
                '量比': 'volume_ratio',
                '换手率': 'turnover_rate',
                '市盈率-动态': 'pe',
                '市净率': 'pb',
                '总市值': 'mkt_cap',
                '流通市值': 'float_mkt_cap',
                '涨速': 'speed',
                '5分钟涨跌': 'min5_change',
                '60日涨跌幅': 'day60_change',
                '年初至今涨跌幅': 'ytd_change',
            }
            df = df.rename(columns=rename_map)

            # 构造 ts_code
            def get_ts_code(code):
                code = str(code)
                if code.startswith('6'): return f"{code}.SH"
                if code.startswith('0') or code.startswith('3'): return f"{code}.SZ"
                if code.startswith('4') or code.startswith('8'): return f"{code}.BJ"
                return code

            df['ts_code'] = df['code'].apply(get_ts_code)
            df['symbol'] = df['code']
            df['industry'] = ''  # AkShare spot 数据没有行业信息
            df['list_date'] = pd.to_datetime('now')  # AkShare没有上市日期，使用当前时间

            # 返回需要的列
            result = df[['ts_code', 'code', 'name', 'industry', 'list_date', 'price', 'pe', 'pb', 'mkt_cap']]

            # 保存缓存
            with open(cache_file, 'wb') as f:
                pickle.dump(result, f)
            print(f"股票列表已缓存到 {cache_file}（有效期24小时）")

            return result

        except Exception as ak_e:
            print(f"AkShare 获取股票列表失败: {ak_e}")
            return pd.DataFrame()
    
    def get_index_daily(self, ts_code, start_date, end_date):
        """
        获取指数日线数据
        
        Args:
            ts_code: 指数代码（如 '000001.SH'=上证指数）
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            DataFrame: 指数日线数据
        """
        df = self.pro.index_daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        df = df.sort_values('trade_date')
        return df
    
    def get_fina_indicator(self, ts_code):
        """
        获取财务指标数据 (支持 Tushare -> AkShare 降级)
        
        Args:
            ts_code: 股票代码
            
        Returns:
            DataFrame: 财务指标数据 (统一字段格式)
        """
        # 1. 尝试 Tushare
        if not self.use_fallback and self.pro:
            try:
                df = self.pro.fina_indicator(ts_code=ts_code)
                if not df.empty:
                    df['end_date'] = pd.to_datetime(df['end_date'])
                    df = df.sort_values('end_date', ascending=False)
                    return df
            except Exception as e:
                print(f"Tushare 财务接口失败 ({e})，尝试切换 AkShare...")
                # self.use_fallback = True # 财务失败不一定意味着日线也要全切，暂不设置全局标记
        
        # 2. 尝试 AkShare 降级
        return self._get_fina_from_akshare(ts_code)

    def _get_fina_from_akshare(self, ts_code):
        """
        从 AkShare 获取财务指标并映射字段
        使用 stock_financial_abstract 接口获取财务摘要数据
        """
        try:
            symbol = ts_code.split('.')[0]
            # 获取财务摘要数据（宽表格式）
            df_wide = ak.stock_financial_abstract(symbol=symbol)
            
            if df_wide.empty or len(df_wide) == 0:
                print(f"  AkShare 返回空数据: {ts_code}")
                return pd.DataFrame()
            
            # 获取日期列（除去'选项'和'指标'列）
            date_cols = [col for col in df_wide.columns if col not in ['选项', '指标']]
            
            if not date_cols:
                print(f"  未找到日期列: {ts_code}")
                return pd.DataFrame()
            
            # 查找关键指标行
            indicator_mapping = {
                'roe': ['净资产收益率(ROE)', '净资产收益率', 'ROE'],
                'grossprofit_margin': ['毛利率', '销售毛利率', '营业毛利率'],
                'debt_to_assets': ['资产负债率', '负债率'],
                'netprofit_yoy': ['归属母公司净利润增长率', '净利润增长率', '净利润同比增长率']
            }
            
            # 构建结果数据
            result_data = []
            for date_col in date_cols:
                row_data = {'end_date': date_col}
                
                for target_col, possible_names in indicator_mapping.items():
                    value = None
                    for name in possible_names:
                        indicator_row = df_wide[df_wide['指标'] == name]
                        if not indicator_row.empty:
                            val = indicator_row[date_col].values[0]
                            if pd.notna(val):
                                value = val
                                break
                    row_data[target_col] = value
                
                result_data.append(row_data)
            
            # 转换为 DataFrame
            df_res = pd.DataFrame(result_data)
            df_res['end_date'] = pd.to_datetime(df_res['end_date'])
            df_res = df_res.sort_values('end_date', ascending=False)
            
            # 转换数值类型
            for col in ['roe', 'grossprofit_margin', 'debt_to_assets', 'netprofit_yoy']:
                if col in df_res.columns:
                    df_res[col] = pd.to_numeric(df_res[col], errors='coerce')
            
            # 过滤掉所有关键指标都为空的行
            key_cols = ['roe', 'grossprofit_margin', 'debt_to_assets']
            df_res = df_res.dropna(subset=key_cols, how='all')
            
            if df_res.empty:
                print(f"  转换后无有效数据: {ts_code}")
                return pd.DataFrame()
            
            return df_res
            
        except Exception as e:
            print(f"  AkShare 财务数据获取失败 {ts_code}: {e}")
            return pd.DataFrame()
    
    def get_trade_calendar(self, exchange='SSE'):
        """
        获取交易日历
        
        Args:
            exchange: 交易所代码
            
        Returns:
            DataFrame: 交易日历
        """
        df = self.pro.trade_cal(exchange=exchange)
        df['cal_date'] = pd.to_datetime(df['cal_date'])
        return df


if __name__ == '__main__':
    # 测试代码
    import config
    
    fetcher = StockDataFetcher(config.TUSHARE_TOKEN)
    
    # 获取股票列表
    stocks = fetcher.get_stock_basic()
    print(f"获取到 {len(stocks)} 只股票")
    print(stocks.head())
