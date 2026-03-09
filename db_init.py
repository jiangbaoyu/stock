#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据库初始化脚本
创建长期持有买入池系统所需的数据库表和索引
"""

import sqlite3
import logging
import os
from datetime import datetime

import config_extended as cfg

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DatabaseInitializer:
    """数据库初始化器"""

    def __init__(self, db_path: str = None):
        """
        初始化数据库初始化器

        Args:
            db_path: 数据库路径
        """
        self.db_path = db_path or cfg.POSITIONS_DB
        self.tables = []

    def create_database(self):
        """创建数据库文件和目录"""
        db_dir = os.path.dirname(self.db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)

        logger.info(f"数据库路径: {self.db_path}")

    def init_all(self):
        """初始化所有表"""
        self.create_database()
        self._create_positions_table()
        self._create_annual_review_table()
        self._create_backup_table()
        self._create_transaction_table()
        self._create_risk_alert_table()
        self._create_all_indexes()
        self._insert_default_data()

        logger.info("数据库初始化完成")

    def _create_positions_table(self):
        """创建持仓表"""
        sql = '''
            CREATE TABLE IF NOT EXISTS positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts_code TEXT NOT NULL COLLATE NOCASE,
                name TEXT,
                buy_date TEXT,
                buy_price REAL,
                current_price REAL,
                shares REAL DEFAULT 0,
                market_value REAL DEFAULT 0,
                status TEXT DEFAULT 'HOLDING' CHECK(status IN ('HOLDING', 'SOLD', 'WATCH', 'WARN')),
                buy_reason TEXT,
                notes TEXT,
                create_time TEXT DEFAULT CURRENT_TIMESTAMP,
                update_time TEXT DEFAULT CURRENT_TIMESTAMP,

                -- 约束：同一股票只能有一个HOLDING状态的记录
                UNIQUE(ts_code, status)
            )
        '''
        self._execute_sql(sql, 'positions')
        logger.info("创建/更新 positions 表")

    def _create_annual_review_table(self):
        """创建年度检视表"""
        sql = '''
            CREATE TABLE IF NOT EXISTS annual_review (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts_code TEXT NOT NULL,
                review_date TEXT NOT NULL,
                year INTEGER,

                -- 基本面指标
                roe_current REAL,
                roe_prev REAL,
                roe_change REAL,
                net_profit_growth REAL,
                gross_margin_current REAL,
                debt_ratio_current REAL,

                -- 检视结果
                status TEXT DEFAULT 'OK' CHECK(status IN ('OK', 'WARNING', 'BAD')),
                action TEXT DEFAULT 'HOLD' CHECK(action IN ('HOLD', 'SELL', 'REDUCE', 'BUY')),
                action_reason TEXT,
                notes TEXT,

                -- 元数据
                create_time TEXT DEFAULT CURRENT_TIMESTAMP
            )
        '''
        self._execute_sql(sql, 'annual_review')
        logger.info("创建/更新 annual_review 表")

    def _create_backup_table(self):
        """创建备份记录表"""
        sql = '''
            CREATE TABLE IF NOT EXISTS backup_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                backup_date TEXT NOT NULL,
                backup_file TEXT NOT NULL,
                backup_type TEXT DEFAULT 'MANUAL' CHECK(backup_type IN ('MANUAL', 'AUTO')),
                file_size REAL,
                file_count INTEGER,
                notes TEXT,
                create_time TEXT DEFAULT CURRENT_TIMESTAMP
            )
        '''
        self._execute_sql(sql, 'backup_records')
        logger.info("创建/更新 backup_records 表")

    def _create_transaction_table(self):
        """创建交易记录表"""
        sql = '''
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts_code TEXT NOT NULL,
                name TEXT,
                transaction_type TEXT NOT NULL CHECK(transaction_type IN ('BUY', 'SELL')),
                transaction_date TEXT NOT NULL,
                price REAL NOT NULL,
                shares REAL NOT NULL,
                amount REAL,
                commission REAL DEFAULT 0,
                notes TEXT,
                create_time TEXT DEFAULT CURRENT_TIMESTAMP
            )
        '''
        self._execute_sql(sql, 'transactions')
        logger.info("创建/更新 transactions 表")

    def _create_risk_alert_table(self):
        """创建风险预警表"""
        sql = '''
            CREATE TABLE IF NOT EXISTS risk_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_type TEXT NOT NULL CHECK(alert_type IN ('DRAWDOWN', 'CONCENTRATION', 'VOLATILITY', 'FUNDAMENTAL')),
                ts_code TEXT NOT NULL,
                alert_level TEXT DEFAULT 'INFO' CHECK(alert_level IN ('INFO', 'WARNING', 'CRITICAL')),
                alert_message TEXT,
                alert_value REAL,
                threshold_value REAL,
                is_resolved INTEGER DEFAULT 0,
                resolved_time TEXT,
                create_time TEXT DEFAULT CURRENT_TIMESTAMP
            )
        '''
        self._execute_sql(sql, 'risk_alerts')
        logger.info("创建/更新 risk_alerts 表")

    def _create_all_indexes(self):
        """创建所有索引"""
        indexes = [
            ('idx_positions_code', 'positions', ['ts_code']),
            ('idx_positions_status', 'positions', ['status']),
            ('idx_positions_buy_date', 'positions', ['buy_date']),
            ('idx_review_code', 'annual_review', ['ts_code']),
            ('idx_review_year', 'annual_review', ['year']),
            ('idx_review_date', 'annual_review', ['review_date']),
            ('idx_transaction_code', 'transactions', ['ts_code']),
            ('idx_transaction_date', 'transactions', ['transaction_date']),
            ('idx_alert_code', 'risk_alerts', ['ts_code']),
            ('idx_alert_resolved', 'risk_alerts', ['is_resolved']),
            ('idx_alert_create_time', 'risk_alerts', ['create_time']),
        ]

        for idx_name, table, columns in indexes:
            col_list = ', '.join(columns)
            sql = f'CREATE INDEX IF NOT EXISTS {idx_name} ON {table}({col_list})'
            self._execute_sql(sql, None)

        logger.info("创建所有索引")

    def _insert_default_data(self):
        """插入默认数据"""
        # 检查是否已有数据
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('SELECT COUNT(*) FROM positions')
        count = cursor.fetchone()[0]

        if count == 0:
            logger.info("数据库为空，插入默认配置数据...")
            # 这里可以插入一些默认配置或示例数据

        conn.close()

    def _execute_sql(self, sql: str, table_name: str = None):
        """
        执行SQL语句

        Args:
            sql: SQL语句
            table_name: 表名（用于记录）
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(sql)
            conn.commit()
            conn.close()

            if table_name and table_name not in self.tables:
                self.tables.append(table_name)

        except sqlite3.Error as e:
            logger.error(f"执行SQL失败: {e}\nSQL: {sql}")
            raise

    def drop_all_tables(self):
        """删除所有表（危险操作，仅用于测试）"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        tables = ['positions', 'annual_review', 'backup_records', 'transactions', 'risk_alerts']

        for table in tables:
            try:
                cursor.execute(f'DROP TABLE IF EXISTS {table}')
                logger.info(f"删除表: {table}")
            except sqlite3.Error as e:
                logger.warning(f"删除表 {table} 失败: {e}")

        conn.commit()
        conn.close()

    def get_table_info(self) -> dict:
        """
        获取表结构信息

        Returns:
            dict: {表名: [列信息]}
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        tables_info = {}

        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]

        for table in tables:
            cursor.execute(f'PRAGMA table_info({table})')
            columns = cursor.fetchall()
            tables_info[table] = columns

        conn.close()

        return tables_info

    def print_schema(self):
        """打印数据库结构"""
        schema = self.get_table_info()

        print("\n" + "="*60)
        print("数据库结构")
        print("="*60)

        for table, columns in schema.items():
            print(f"\n表: {table}")
            print("-"*60)
            print(f"{'字段名':<20} {'类型':<15} {'是否非空':<10} {'默认值'}")
            print("-"*60)
            for col in columns:
                col_id, name, type_name, not_null, default_val = col[:5]
                print(f"{name:<20} {type_name:<15} {'是' if not_null else '否':<10} {default_val if default_val else 'NULL'}")

        print("\n" + "="*60)


class DatabaseMigrator:
    """数据库迁移工具"""

    def __init__(self, db_path: str = None):
        self.db_path = db_path or cfg.POSITIONS_DB

    def backup_database(self, backup_path: str = None):
        """
        备份数据库

        Args:
            backup_path: 备份文件路径
        """
        import shutil

        if not backup_path:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_dir = cfg.BACKUP_DIR
            os.makedirs(backup_dir, exist_ok=True)
            backup_path = os.path.join(backup_dir, f'backup_{timestamp}.db')

        shutil.copy2(self.db_path, backup_path)
        logger.info(f"数据库已备份至: {backup_path}")

        return backup_path

    def restore_database(self, backup_path: str):
        """
        恢复数据库

        Args:
            backup_path: 备份文件路径
        """
        import shutil

        if not os.path.exists(backup_path):
            raise FileNotFoundError(f"备份文件不存在: {backup_path}")

        shutil.copy2(backup_path, self.db_path)
        logger.info(f"数据库已从 {backup_path} 恢复")


if __name__ == '__main__':
    # 解析命令行参数
    import argparse

    parser = argparse.ArgumentParser(description='长期持有买入池数据库初始化')
    parser.add_argument('--init', action='store_true', help='初始化数据库')
    parser.add_argument('--schema', action='store_true', help='查看数据库结构')
    parser.add_argument('--drop', action='store_true', help='删除所有表（危险操作）')
    parser.add_argument('--backup', action='store_true', help='备份数据库')
    parser.add_argument('--restore', type=str, help='从备份恢复数据库')
    parser.add_argument('--db', type=str, help='指定数据库路径')

    args = parser.parse_args()

    if args.db:
        cfg.POSITIONS_DB = args.db

    initializer = DatabaseInitializer(cfg.POSITIONS_DB)

    if args.init:
        initializer.init_all()

    if args.schema:
        initializer.print_schema()

    if args.drop:
        response = input("⚠️  警告：这将删除所有表和数据！确认吗？(yes/no): ")
        if response.lower() == 'yes':
            initializer.drop_all_tables()
        else:
            print("操作已取消")

    if args.backup:
        migrator = DatabaseMigrator(cfg.POSITIONS_DB)
        backup_path = migrator.backup_database()
        print(f"备份完成: {backup_path}")

    if args.restore:
        migrator = DatabaseMigrator(cfg.POSITIONS_DB)
        migrator.restore_database(args.restore)
        print("恢复完成")

    if not any([args.init, args.schema, args.drop, args.backup, args.restore]):
        print("请使用 --help 查看可用命令")
        print("\n示例:")
        print("  python db_init.py --init      # 初始化数据库")
        print("  python db_init.py --schema    # 查看数据库结构")
        print("  python db_init.py --backup    # 备份数据库")
