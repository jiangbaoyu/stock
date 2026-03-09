#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票池提供者
支持从 CSV/JSON 读取每日股票池
"""
import pandas as pd
import json
import os
import re
from typing import List

class PoolProvider:
    """股票池提供者"""
    
    @staticmethod
    def load_pool(file_path: str) -> List[str]:
        """
        加载股票池文件
        
        Args:
            file_path: 文件路径 (支持 .csv 或 .json)
            
        Returns:
            List[str]: 股票代码列表 (如 ['600519.SH', '000001.SZ'])
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"股票池文件不存在: {file_path}")
            
        ext = os.path.splitext(file_path)[1].lower()
        stocks = []
        
        try:
            if ext == '.csv':
                df = pd.read_csv(file_path)
                # 假设有一列叫 'ts_code' 或 'code'
                col = 'ts_code' if 'ts_code' in df.columns else 'code'
                if col in df.columns:
                    stocks = df[col].astype(str).tolist()
                else:
                    # 如果没有表头，假设第一列是代码
                    stocks = df.iloc[:, 0].astype(str).tolist()
            elif ext == '.json':
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        stocks = data
                    elif isinstance(data, dict) and 'stocks' in data:
                        stocks = data['stocks']
                    else:
                        raise ValueError("JSON格式不正确，应为列表或包含'stocks'字段的字典")
            else:
                raise ValueError(f"不支持的文件格式: {ext}")
                
            # 清洗和校验
            valid_stocks = []
            for code in stocks:
                code = code.strip()
                # 简单正则校验：数字.后缀 或 纯数字
                # 补全后缀逻辑可以根据需要添加，这里假设输入已经是 ts_code 格式或者 akshare 格式
                # 强制转换为 Tushare 格式 (6位数字.后缀)
                if re.match(r'^\d{6}\.(SH|SZ|BJ)$', code):
                    valid_stocks.append(code)
                elif re.match(r'^\d{6}$', code):
                    # 尝试自动补全 (简单的规则，不一定100%准确，最好输入完整代码)
                    if code.startswith('6'):
                        valid_stocks.append(f"{code}.SH")
                    elif code.startswith('0') or code.startswith('3'):
                        valid_stocks.append(f"{code}.SZ")
                    elif code.startswith('4') or code.startswith('8'):
                        valid_stocks.append(f"{code}.BJ")
            
            # 去重
            return list(set(valid_stocks))
            
        except Exception as e:
            print(f"读取股票池失败: {e}")
            return []

if __name__ == '__main__':
    # Test
    import tempfile
    
    # Create dummy csv
    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as tmp:
        tmp.write("ts_code\n600519.SH\n000001.SZ\nINVALID\n601318")
        tmp_path = tmp.name
        
    print(f"Testing with {tmp_path}")
    codes = PoolProvider.load_pool(tmp_path)
    print(f"Loaded codes: {codes}")
    os.remove(tmp_path)
