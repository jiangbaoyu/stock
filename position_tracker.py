#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
持仓跟踪模块
用于记录和管理长期持有股票的持仓信息
"""

import sqlite3
import pandas as pd
import logging
from datetime import datetime, date
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple
import os

import config_extended as cfg

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class Position:
    """持仓信息"""
    id: int = 0
    ts_code: str = ""
    name: str = ""
    buy_date: str = ""
    buy_price: float = 0.0
    current_price: float = 0.0
    shares: float = 0.0
    status: str = "HOLDING"  # HOLDING, SOLD, WATCH, WARN
    notes: str = ""
    create_time: str = ""
    update_time: str = ""


@dataclass
class AnnualReview:
    """年度检视结果"""
    id: int = 0
    ts_code: str = ""
    review_date: str = ""
    roe_current: float = 0.0
    roe_prev: float = 0.0
    net_profit_growth: float = 0.0
    status: str = "OK"  # OK, WARNING, BAD
    action: str = "HOLD"  # HOLD, SELL, REDUCE
    notes: str = ""
    create_time: str = ""


class PositionTracker:
    """持仓跟踪器"""

    def __init__(self, db_path: str = None):
        """
        初始化持仓跟踪器

        Args:
            db_path: 数据库路径
        """
        self.db_path = db_path or cfg.POSITIONS_DB
        self._init_database()

    def _init_database(self):
        """初始化数据库"""
        # 创建目录
        os.makedirs(os.path.dirname(self.db_path) if os.path.dirname(self.db_path) else ".", exist_ok=True)

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # 创建持仓表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts_code TEXT NOT NULL,
                name TEXT,
                buy_date TEXT,
                buy_price REAL,
                current_price REAL,
                shares REAL DEFAULT 0,
                status TEXT DEFAULT 'HOLDING',
                notes TEXT,
                create_time TEXT DEFAULT CURRENT_TIMESTAMP,
                update_time TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(ts_code, status)
            )
        ''')

        # 创建年度检视表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS annual_review (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts_code TEXT NOT NULL,
                review_date TEXT,
                roe_current REAL,
                roe_prev REAL,
                net_profit_growth REAL,
                status TEXT DEFAULT 'OK',
                action TEXT DEFAULT 'HOLD',
                notes TEXT,
                create_time TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # 创建备份表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS backup (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                backup_date TEXT DEFAULT CURRENT_TIMESTAMP,
                backup_file TEXT,
                notes TEXT
            )
        ''')

        # 创建索引
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_positions_code ON positions(ts_code)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_positions_status ON positions(status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_review_code ON annual_review(ts_code)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_review_date ON annual_review(review_date)')

        conn.commit()
        conn.close()

        logger.info(f"数据库初始化完成: {self.db_path}")

    def add_position(self, position: Position) -> int:
        """
        添加持仓

        Args:
            position: 持仓信息

        Returns:
            int: 新增记录的ID
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            INSERT INTO positions (ts_code, name, buy_date, buy_price, current_price, shares, status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            position.ts_code,
            position.name,
            position.buy_date,
            position.buy_price,
            position.current_price,
            position.shares,
            position.status,
            position.notes
        ))

        position_id = cursor.lastrowid
        conn.commit()
        conn.close()

        logger.info(f"添加持仓: {position.ts_code} {position.name}, 买入价: {position.buy_price}")
        return position_id

    def update_position(self, ts_code: str, **kwargs):
        """
        更新持仓信息

        Args:
            ts_code: 股票代码
            **kwargs: 要更新的字段
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        allowed_fields = ['name', 'current_price', 'shares', 'status', 'notes', 'update_time']
        updates = []
        values = []

        for key, value in kwargs.items():
            if key in allowed_fields:
                updates.append(f"{key} = ?")
                values.append(value)

        if updates:
            values.append(ts_code)
            query = f"UPDATE positions SET {', '.join(updates)} WHERE ts_code = ?"
            cursor.execute(query, values)
            conn.commit()

        conn.close()

    def get_position(self, ts_code: str) -> Optional[Position]:
        """
        获取指定股票的持仓信息

        Args:
            ts_code: 股票代码

        Returns:
            Position: 持仓信息，不存在则返回None
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            SELECT id, ts_code, name, buy_date, buy_price, current_price, shares, status, notes, create_time, update_time
            FROM positions WHERE ts_code = ? AND status = 'HOLDING'
        ''', (ts_code,))

        row = cursor.fetchone()
        conn.close()

        if row:
            return Position(*row)
        return None

    def get_all_positions(self, status: str = None) -> List[Position]:
        """
        获取所有持仓

        Args:
            status: 状态筛选，None表示全部

        Returns:
            List[Position]: 持仓列表
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        if status:
            cursor.execute('''
                SELECT id, ts_code, name, buy_date, buy_price, current_price, shares, status, notes, create_time, update_time
                FROM positions WHERE status = ?
            ''', (status,))
        else:
            cursor.execute('''
                SELECT id, ts_code, name, buy_date, buy_price, current_price, shares, status, notes, create_time, update_time
                FROM positions
            ''')

        rows = cursor.fetchall()
        conn.close()

        return [Position(*row) for row in rows]

    def update_current_prices(self, price_dict: Dict[str, float]):
        """
        批量更新当前价格

        Args:
            price_dict: {ts_code: current_price}
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        for ts_code, price in price_dict.items():
            cursor.execute('''
                UPDATE positions SET current_price = ?, update_time = CURRENT_TIMESTAMP
                WHERE ts_code = ? AND status = 'HOLDING'
            ''', (price, ts_code))

        conn.commit()
        conn.close()

        logger.info(f"更新了 {len(price_dict)} 只股票的当前价格")

    def close_position(self, ts_code: str, sell_price: float = None, notes: str = ""):
        """
        平仓

        Args:
            ts_code: 股票代码
            sell_price: 卖出价格
            notes: 平仓备注
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        updates = ["status = 'SOLD'", "update_time = CURRENT_TIMESTAMP"]
        values = []

        if sell_price:
            updates.append("current_price = ?")
            values.append(sell_price)

        if notes:
            updates.append("notes = ?")
            values.append(notes)

        values.append(ts_code)
        query = f"UPDATE positions SET {', '.join(updates)} WHERE ts_code = ? AND status = 'HOLDING'"

        cursor.execute(query, values)
        affected = cursor.rowcount
        conn.commit()
        conn.close()

        if affected > 0:
            logger.info(f"平仓: {ts_code}, 价格: {sell_price}, 备注: {notes}")

        return affected > 0

    def add_annual_review(self, review: AnnualReview) -> int:
        """
        添加年度检视记录

        Args:
            review: 检视记录

        Returns:
            int: 新增记录ID
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            INSERT INTO annual_review (ts_code, review_date, roe_current, roe_prev, net_profit_growth, status, action, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            review.ts_code,
            review.review_date,
            review.roe_current,
            review.roe_prev,
            review.net_profit_growth,
            review.status,
            review.action,
            review.notes
        ))

        review_id = cursor.lastrowid
        conn.commit()
        conn.close()

        logger.info(f"添加年度检视: {review.ts_code}, 状态: {review.status}, 动作: {review.action}")
        return review_id

    def get_annual_reviews(self, ts_code: str = None, year: int = None) -> List[AnnualReview]:
        """
        获取年度检视记录

        Args:
            ts_code: 股票代码，None表示全部
            year: 年份，None表示全部

        Returns:
            List[AnnualReview]: 检视记录列表
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        query = 'SELECT id, ts_code, review_date, roe_current, roe_prev, net_profit_growth, status, action, notes, create_time FROM annual_review WHERE 1=1'
        params = []

        if ts_code:
            query += ' AND ts_code = ?'
            params.append(ts_code)

        if year:
            query += " AND strftime('%Y', review_date) = ?"
            params.append(str(year))

        query += ' ORDER BY review_date DESC'

        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()

        return [AnnualReview(*row) for row in rows]

    def get_position_summary(self) -> pd.DataFrame:
        """
        获取持仓汇总

        Returns:
            DataFrame: 持仓汇总
        """
        positions = self.get_all_positions(status='HOLDING')

        if not positions:
            return pd.DataFrame()

        data = []
        for pos in positions:
            # 计算收益
            if pos.buy_price > 0:
                profit_pct = (pos.current_price - pos.buy_price) / pos.buy_price * 100
                profit_amount = (pos.current_price - pos.buy_price) * pos.shares
            else:
                profit_pct = 0
                profit_amount = 0

            # 计算持仓天数
            if pos.buy_date:
                buy_date = datetime.strptime(pos.buy_date, '%Y-%m-%d')
                hold_days = (datetime.now() - buy_date).days
            else:
                hold_days = 0

            data.append({
                '股票代码': pos.ts_code,
                '股票名称': pos.name,
                '买入日期': pos.buy_date,
                '买入价格': pos.buy_price,
                '当前价格': pos.current_price,
                '持股数量': pos.shares,
                '收益率%': profit_pct,
                '收益金额': profit_amount,
                '持仓天数': hold_days,
                '状态': pos.status,
                '备注': pos.notes
            })

        return pd.DataFrame(data)

    def get_positions_df(self) -> pd.DataFrame:
        """
        获取所有持仓（DataFrame格式）

        Returns:
            DataFrame: 所有持仓
        """
        positions = self.get_all_positions()

        data = [{
            'id': p.id,
            'ts_code': p.ts_code,
            'name': p.name,
            'buy_date': p.buy_date,
            'buy_price': p.buy_price,
            'current_price': p.current_price,
            'shares': p.shares,
            'status': p.status,
            'notes': p.notes,
            'create_time': p.create_time,
            'update_time': p.update_time
        } for p in positions]

        return pd.DataFrame(data)

    def export_to_csv(self, file_path: str):
        """
        导出持仓到CSV

        Args:
            file_path: 输出文件路径
        """
        df = self.get_position_summary()
        df.to_csv(file_path, index=False, encoding='utf-8-sig')
        logger.info(f"持仓导出至: {file_path}")

    def import_from_csv(self, file_path: str):
        """
        从CSV导入持仓

        Args:
            file_path: CSV文件路径
        """
        df = pd.read_csv(file_path, encoding='utf-8-sig')

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        for _, row in df.iterrows():
            cursor.execute('''
                INSERT OR REPLACE INTO positions (ts_code, name, buy_date, buy_price, current_price, shares, status, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                row.get('ts_code', ''),
                row.get('name', ''),
                row.get('buy_date', ''),
                row.get('buy_price', 0),
                row.get('current_price', 0),
                row.get('shares', 0),
                row.get('status', 'HOLDING'),
                row.get('notes', '')
            ))

        conn.commit()
        conn.close()

        logger.info(f"从CSV导入 {len(df)} 条持仓记录")


if __name__ == '__main__':
    # 测试代码
    tracker = PositionTracker()

    # 添加测试持仓
    test_position = Position(
        ts_code='600519.SH',
        name='贵州茅台',
        buy_date='2024-01-01',
        buy_price=1800.0,
        current_price=1850.0,
        shares=100,
        status='HOLDING',
        notes='测试持仓'
    )
    tracker.add_position(test_position)

    # 获取持仓
    positions = tracker.get_all_positions(status='HOLDING')
    print(f"\n当前持仓数量: {len(positions)}")
    for pos in positions:
        print(f"{pos.ts_code} {pos.name} - 买入价: {pos.buy_price}, 当前价: {pos.current_price}")

    # 持仓汇总
    summary = tracker.get_position_summary()
    print("\n持仓汇总:")
    print(summary)
