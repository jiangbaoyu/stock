#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
备份恢复模块
管理持仓数据和数据库的备份与恢复
"""

import sqlite3
import os
import shutil
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import json

import config_extended as cfg

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class BackupManager:
    """备份管理器"""

    def __init__(self, db_path: str = None):
        """
        初始化备份管理器

        Args:
            db_path: 数据库路径
        """
        self.db_path = db_path or cfg.POSITIONS_DB
        self.backup_dir = cfg.BACKUP_DIR
        self.config = cfg.BACKUP_CONFIG

        # 创建备份目录
        os.makedirs(self.backup_dir, exist_ok=True)

    def backup_database(self, backup_type: str = 'MANUAL', notes: str = "") -> str:
        """
        备份数据库

        Args:
            backup_type: 备份类型 MANUAL/AUTO
            notes: 备份备注

        Returns:
            str: 备份文件路径
        """
        if not self.config.get('enabled', True):
            logger.info("备份功能已禁用")
            return None

        # 生成备份文件名
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_file = f"backup_{timestamp}.db"
        backup_path = os.path.join(self.backup_dir, backup_file)

        # 执行备份
        try:
            shutil.copy2(self.db_path, backup_path)

            # 获取文件信息
            file_size = os.path.getsize(backup_path) / 1024  # KB

            # 统计表记录数
            table_counts = self._get_table_counts(backup_path)

            # 记录备份
            self._record_backup(backup_file, backup_type, file_size, table_counts, notes)

            logger.info(f"数据库备份成功: {backup_path} ({file_size:.1f} KB)")
            return backup_path

        except Exception as e:
            logger.error(f"数据库备份失败: {e}")
            raise

    def restore_database(self, backup_path: str, force: bool = False) -> bool:
        """
        恢复数据库

        Args:
            backup_path: 备份文件路径
            force: 是否强制恢复（跳过确认）

        Returns:
            bool: 是否恢复成功
        """
        if not os.path.exists(backup_path):
            logger.error(f"备份文件不存在: {backup_path}")
            return False

        # 确认
        if not force:
            response = input(f"确认从 {backup_path} 恢复数据库？(yes/no): ")
            if response.lower() != 'yes':
                logger.info("恢复操作已取消")
                return False

        try:
            # 备份当前数据库
            current_backup = self.backup_database('AUTO', f"恢复前的备份 {datetime.now().strftime('%Y%m%d_%H%M%S')}")

            # 执行恢复
            shutil.copy2(backup_path, self.db_path)

            logger.info(f"数据库已从 {backup_path} 恢复")
            logger.info(f"当前数据库已备份至: {current_backup}")
            return True

        except Exception as e:
            logger.error(f"数据库恢复失败: {e}")
            return False

    def list_backups(self, limit: int = 20) -> List[Dict[str, Any]]:
        """
        列出所有备份

        Args:
            limit: 最多返回的备份数

        Returns:
            List[Dict]: 备份列表
        """
        backups = []

        # 扫描备份目录
        for filename in os.listdir(self.backup_dir):
            if filename.startswith('backup_') and filename.endswith('.db'):
                filepath = os.path.join(self.backup_dir, filename)

                # 获取文件信息
                stat = os.stat(filepath)
                size_mb = stat.st_size / 1024 / 1024

                # 解析时间戳
                try:
                    timestamp_str = filename.replace('backup_', '').replace('.db', '')
                    backup_date = datetime.strptime(timestamp_str, '%Y%m%d_%H%M%S')
                except:
                    backup_date = datetime.fromtimestamp(stat.st_mtime)

                backups.append({
                    'filename': filename,
                    'path': filepath,
                    'size_mb': size_mb,
                    'backup_date': backup_date,
                    'age_days': (datetime.now() - backup_date).days,
                })

        # 按日期排序
        backups.sort(key=lambda x: x['backup_date'], reverse=True)

        return backups[:limit]

    def clean_old_backups(self, retention_days: int = None) -> int:
        """
        清理旧备份

        Args:
            retention_days: 保留天数

        Returns:
            int: 删除的备份数量
        """
        if retention_days is None:
            retention_days = self.config.get('retention_days', 90)

        backups = self.list_backups(limit=1000)  # 获取所有备份

        deleted_count = 0

        for backup in backups:
            if backup['age_days'] > retention_days:
                try:
                    os.remove(backup['path'])
                    deleted_count += 1
                    logger.info(f"删除旧备份: {backup['filename']}")
                except Exception as e:
                    logger.warning(f"删除备份失败 {backup['filename']}: {e}")

        logger.info(f"清理完成，删除 {deleted_count} 个旧备份")
        return deleted_count

    def _get_table_counts(self, db_path: str) -> Dict[str, int]:
        """
        获取数据库各表的记录数

        Args:
            db_path: 数据库路径

        Returns:
            Dict: 表名 -> 记录数
        """
        counts = {}

        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()

            tables = ['positions', 'annual_review', 'backup_records', 'transactions', 'risk_alerts']

            for table in tables:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                count = cursor.fetchone()[0]
                counts[table] = count

            conn.close()

        except Exception as e:
            logger.warning(f"获取表记录数失败: {e}")

        return counts

    def _record_backup(
        self,
        backup_file: str,
        backup_type: str,
        file_size: float,
        table_counts: Dict[str, int],
        notes: str
    ):
        """
        记录备份信息

        Args:
            backup_file: 备份文件名
            backup_type: 备份类型
            file_size: 文件大小
            table_counts: 表记录数
            notes: 备注
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            total_records = sum(table_counts.values())

            cursor.execute('''
                INSERT INTO backup_records
                (backup_date, backup_file, backup_type, file_size, file_count, notes)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                backup_file,
                backup_type,
                file_size,
                total_records,
                notes
            ))

            conn.commit()
            conn.close()

        except Exception as e:
            logger.warning(f"记录备份信息失败: {e}")

    def get_backup_summary(self) -> Dict[str, Any]:
        """
        获取备份摘要

        Returns:
            Dict: 备份摘要
        """
        backups = self.list_backups(limit=1000)

        if not backups:
            return {'total_count': 0, 'total_size_mb': 0, 'latest': None}

        total_size = sum(b['size_mb'] for b in backups)

        return {
            'total_count': len(backups),
            'total_size_mb': total_size,
            'latest': backups[0],
            'oldest': backups[-1],
            'retention_days': self.config.get('retention_days', 90),
        }

    def export_backup_list(self, output_path: str):
        """
        导出备份列表

        Args:
            output_path: 输出文件路径
        """
        backups = self.list_backups(limit=1000)

        data = []
        for backup in backups:
            data.append({
                '文件名': backup['filename'],
                '备份日期': backup['backup_date'].strftime('%Y-%m-%d %H:%M:%S'),
                '文件大小(MB)': f"{backup['size_mb']:.2f}",
                '保存天数': backup['age_days'],
            })

        df = pd.DataFrame(data)
        df.to_csv(output_path, index=False, encoding='utf-8-sig')

        logger.info(f"备份列表已导出: {output_path}")


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="备份恢复管理工具")
    parser.add_argument('--backup', action='store_true', help="执行备份")
    parser.add_argument('--restore', type=str, help="恢复数据库（指定备份文件）")
    parser.add_argument('--list', action='store_true', help="列出所有备份")
    parser.add_argument('--clean', action='store_true', help="清理旧备份")
    parser.add_argument('--retention', type=int, help="保留天数")
    parser.add_argument('--export', type=str, help="导出备份列表")
    parser.add_argument('--summary', action='store_true', help="显示备份摘要")
    parser.add_argument('--force', action='store_true', help="强制操作（不提示确认）")

    args = parser.parse_args()

    manager = BackupManager()

    if args.backup:
        path = manager.backup_database()
        print(f"备份完成: {path}")

    elif args.restore:
        success = manager.restore_database(args.restore, args.force)
        if success:
            print("恢复完成")
        else:
            print("恢复失败")

    elif args.list:
        backups = manager.list_backups()
        print(f"\n共 {len(backups)} 个备份:\n")
        for backup in backups:
            print(f"  {backup['filename']:25} "
                  f"{backup['backup_date'].strftime('%Y-%m-%d %H:%M'):20} "
                  f"{backup['size_mb']:8.2f}MB "
                  f"{backup['age_days']:6}天前")

    elif args.clean:
        retention = args.retention or manager.config.get('retention_days', 90)
        count = manager.clean_old_backups(retention)
        print(f"已删除 {count} 个旧备份")

    elif args.summary:
        summary = manager.get_backup_summary()
        print("\n备份摘要:")
        print(f"  总数: {summary['total_count']}")
        print(f"  总大小: {summary['total_size_mb']:.2f} MB")
        print(f"  最新: {summary['latest']['filename']}")
        print(f"  保留期: {summary['retention_days']}天")

    elif args.export:
        manager.export_backup_list(args.export)
        print(f"已导出: {args.export}")

    else:
        parser.print_help()


if __name__ == '__main__':
    main()
