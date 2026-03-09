#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
回测参数应用工具
将回测验证得到的最优参数应用到配置文件
"""

import pandas as pd
import sys
import os
from datetime import datetime

# 配置文件路径
CONFIG_FILE = 'config_extended.py'


def read_backtest_summary(file_path: str) -> pd.DataFrame:
    """
    读取回测汇总结果
    """
    df = pd.read_csv(file_path)

    # 找到最佳方案（第一个）
    best = df.iloc[0] if len(df) > 0 else None

    return df, best


def extract_best_parameters(best_row: pd.Series) -> dict:
    """
    提取最优参数
    """
    if best_row is None:
        print("错误：没有回测结果数据")
        return {}

    # 参数字典
    params = {}

    # 提取基本面门槛
    if 'fundamental_gate' in best_row and isinstance(best_row['fundamental_gate'], str):
        try:
            import ast
            gate = ast.literal_eval(best_row['fundamental_gate'])
            params.update({
                'min_roe_avg': gate.get('min_roe_avg', 15.0),
                'min_net_profit_growth': gate.get('min_net_profit_growth', 10.0),
                'max_debt_to_asset': gate.get('max_debt_to_asset', 70.0),
                'min_grossprofit_margin': gate.get('min_grossprofit_margin', 25.0),
                'min_cash_ratio': gate.get('min_cash_ratio', 0.8),
            })
        except:
            pass

    # 提取基本面评分规则
    if 'fundamental_rules' in best_row and isinstance(best_row['fundamental_rules'], str):
        try:
            import ast
            rules = ast.literal_eval(best_row['fundamental_rules'])
            params['fundamental_rules'] = rules
        except:
            pass

    # 提取技术评分规则
    if 'technical_rules' in best_row and isinstance(best_row['technical_rules'], str):
        try:
            import ast
            rules = ast.literal_eval(best_row['technical_rules'])
            params['technical_rules'] = rules
        except:
            pass

    # 提取估值评分规则
    if 'position_rules' in best_row and isinstance(best_row['position_rules'], str):
        try:
            import ast
            rules = ast.literal_eval(best_row['position_rules'])
            params['position_rules'] = rules
        except:
            pass

    return params


def backup_config(file_path: str) -> str:
    """
    备份当前配置文件
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = f"{file_path}.backup_{timestamp}"

    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    with open(backup_path, 'w', encoding='utf-8') as f:
        f.write(content)

    return backup_path


def apply_parameters_to_config(file_path: str, params: dict) -> bool:
    """
    将参数应用到配置文件
    """
    print(f"\n应用参数到 {file_path}...")

    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    # 逐行查找并替换参数
    modified_lines = []
    fundamental_gate_section = False
    rules_section = False

    for line in lines:
        new_line = line

        # 处理基本面门槛
        if 'FUNDAMENTAL_GATE' in line and '=' in line:
            if 'min_roe_avg' in params:
                new_line = f"    'min_roe_avg': {params['min_roe_avg']},"
            elif 'min_net_profit_growth' in params:
                new_line = f"    'min_net_profit_growth': {params['min_net_profit_growth']},"
            elif 'max_debt_to_asset' in params:
                new_line = f"    'max_debt_to_asset': {params['max_debt_to_asset']},"
            elif 'min_grossprofit_margin' in params:
                new_line = f"    'min_grossprofit_margin': {params['min_grossprofit_margin']},"
            elif 'min_cash_ratio' in params:
                new_line = f"    'min_cash_ratio': {params['min_cash_ratio']},"

        # 处理评分规则（暂时只打印，不自动替换）
        # 因为规则结构较复杂，建议手动编辑

        modified_lines.append(new_line)

    # 写回文件
    with open(file_path, 'w', encoding='utf-8') as f:
        f.writelines(modified_lines)

    print(f"✅ 基本面门槛参数已更新")

    # 如果有评分规则需要更新，打印说明
    if 'fundamental_rules' in params:
        print(f"\n⚠️  评分规则需要手动编辑，请在配置文件中替换以下部分：")
        print(f"\n# 基本面评分规则（满分60分）")
        print(f"FUNDAMENTAL_SCORE_RULES = {")
        print(f"    'roe': {{  # ROE评分（0-20分）")
        for k, v in params.get('fundamental_rules', {}).get('roe', {}).items():
            print(f"        {k}: {v},")
        print(f"    }},")
        print("}")

    if 'technical_rules' in params:
        print(f"\n⚠️  技术评分规则需要手动编辑...")
        print(f"\n# 技术评分规则（满分15分）")
        print(f"TECHNICAL_SCORE_RULES = {")
        for k, v in params.get('technical_rules', {}).items():
            print(f"    '{k}': {v},")
        print("}")

    if 'position_rules' in params:
        print(f"\n⚠️  估值评分规则需要手动编辑...")
        print(f"\n# 估值评分规则（满分25分）")
        print(f"POSITION_SCORE_RULES = {")
        for k, v in params.get('position_rules', {}).items():
            print(f"    '{k}': {v},")
        print("}")

    return True


def print_comparison(best_row: pd.Series):
    """
    打印当前配置与最优参数的对比
    """
    print("\n" + "=" * 70)
    print("参数对比分析")
    print("=" * 70)

    # 读取当前配置
    import config_extended as cfg

    print("\n【最优方案回测结果】")
    print(f"方案名称: {best_row['param_name']}")
    print(f"综合得分: {best_row['composite_score']:.3f}")
    print(f"夏普比率: {best_row['sharpe']:.3f}")
    print(f"预期年化收益: {best_row['expected_return']*100:.2f}%")
    print(f"年化波动率: {best_row['volatility']*100:.2f}%")
    print(f"平均评分: {best_row['avg_score']:.2f}")

    print("\n" + "-" * 70)
    print("【当前配置参数】")
    print(f"ROE门槛: {cfg.FUNDAMENTAL_GATE.get('min_roe_avg', 'N/A')}%")
    print(f"增长率门槛: {cfg.FUNDAMENTAL_GATE.get('min_net_profit_growth', 'N/A')}%")
    print(f"毛利率门槛: {cfg.FUNDAMENTAL_GATE.get('min_grossprofit_margin', 'N/A')}%")
    print(f"负债率上限: {cfg.FUNDAMENTAL_GATE.get('max_debt_to_asset', 'N/A')}%")

    print("\n" + "=" * 70)


def main():
    """主函数"""
    print("\n" + "=" * 70)
    print("回测参数应用工具")
    print("=" * 70)

    # 查找最新的回测结果文件
    results_dir = './backtest_results'

    if not os.path.exists(results_dir):
        print(f"\n错误：回测结果目录不存在: {results_dir}")
        print("请先运行: python backtest_validator.py")
        return

    # 列出所有汇总文件
    summary_files = [f for f in os.listdir(results_dir) if f.startswith('backtest_summary_') and f.endswith('.csv')]

    if not summary_files:
        print(f"\n错误：没有找到回测汇总文件")
        return

    # 按时间排序，取最新的
    summary_files.sort(reverse=True)
    latest_file = os.path.join(results_dir, summary_files[0])

    print(f"\n找到回测结果文件: {latest_file}")

    # 读取数据
    df_summary, best_row = read_backtest_summary(latest_file)

    # 打印对比
    print_comparison(best_row)

    # 提取参数
    best_params = extract_best_parameters(best_row)

    if not best_params:
        print(f"\n⚠️  无法提取参数信息")
        return

    # 询问是否应用
    print(f"\n推荐方案: {best_row['param_name']}")
    choice = input("\n是否应用此方案到配置文件？(y/n): ").strip().lower()

    if choice == 'y':
        # 备份当前配置
        backup_file = backup_config(CONFIG_FILE)
        print(f"\n✅ 当前配置已备份到: {backup_file}")

        # 应用新参数
        apply_parameters_to_config(CONFIG_FILE, best_params)

        print(f"\n✅ 配置文件已更新: {CONFIG_FILE}")
        print(f"\n下一步: 请检查并手动编辑评分规则部分（如果有提示）")
        print(f"然后运行: python long_term_pool.py --test")
    else:
        print("\n操作取消")


if __name__ == '__main__':
    main()
