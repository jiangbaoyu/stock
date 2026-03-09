#!/bin/bash
# 长期持有买入池系统启动脚本

cd "$(cd "$(dirname "$0")" && pwd)"

# 激活虚拟环境
if [ -d ".venv" ]; then
    source .venv/bin/activate
fi

# 检查数据库
if [ ! -f "positions.db" ]; then
    echo "初始化数据库..."
    python db_init.py --init
fi

# 生成今日买入池
echo "生成长期买入池..."
python long_term_pool.py --email

echo "启动完成！"
