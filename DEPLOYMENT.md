# 长期持有买入池系统部署文档

生成日期: 2026-02-19

---

## 一、环境要求

### 1.1 操作系统
- macOS 10.14+
- Linux (Ubuntu 20.04+, CentOS 7+)
- Windows 10+

### 1.2 Python 版本
- Python 3.9 或更高版本

### 1.3 依赖软件
- pip (Python 包管理器)
- 可选：git (版本控制)

---

## 二、快速部署

### 2.1 克隆或下载项目

```bash
# 如果使用 Git
git clone https://github.com/your-repo/stock.git
cd stock

# 或者下载并解压项目文件
```

### 2.2 创建虚拟环境

```bash
# 创建虚拟环境
python3 -m venv .venv

# 激活虚拟环境
# macOS/Linux:
source .venv/bin/activate
# Windows:
.venv\Scripts\activate
```

### 2.3 安装依赖

```bash
pip install -r requirements.txt
```

额外依赖（如果需要看板或回测）：
```bash
pip install streamlit plotly
pip install rqalpha
```

### 2.4 配置系统

1. 配置 Tushare Token
```bash
# 编辑 config.py 或 config_extended.py
# 将你的 Tushare token 填入
```

2. 配置邮件发送（可选）
```python
# 编辑 config_extended.py
EMAIL_CONFIG = {
    "enabled": True,
    "smtp_server": "smtp.163.com",
    "smtp_port": 465,
    "sender_email": "your_email@163.com",
    "sender_password": "your_auth_code",  # 授权码，非密码
    "receiver_email": "receiver@163.com",
}
```

### 2.5 初始化数据库

```bash
python db_init.py --init
```

---

## 三、运行方式

### 3.1 生成长期买入池

```bash
# 基础用法：使用当前日期
python3 long_term_pool.py

# 指定日期
python3 long_term_pool.py --date 20241231

# 指定输出数量
python3 long_term_pool.py --top 5

# 启用邮件通知
python3 long_term_pool.py --email

# 测试模式（使用小样本）
python3 long_term_pool.py --test
```

### 3.2 启动看板

```bash
streamlit run dashboard/app.py
```

访问 http://localhost:8501

### 3.3 持仓跟踪

```bash
# 添加持仓
python3 position_tracker.py

# 查看持仓汇总
python3 position_tracker.py --summary

# 导出持仓
python3 position_tracker.py --export holdings.csv
```

### 3.4 年度检视

```bash
# 检视所有持仓
python3 annual_review.py

# 检视单只股票
python3 annual_review.py --code 600519.SH

# 导出检视报告
python3 annual_review.py --export review_report.csv
```

---

## 四、自动化部署

### 4.1 定时任务配置 (Crontab)

```bash
# 编辑 crontab
crontab -e

# 添加以下任务（每天收盘后运行）
# 0 17 * * * cd /Users/jiangby/Dev/stock && /usr/bin/python3 long_term_pool.py >> /tmp/long_term_pool.log 2>&1

# 每月1日执行年度检视
0 1 1 * * cd /Users/jiangby/Dev/stock && /usr/bin/python3 annual_review.py --scheduled >> /tmp/annual_review.log 2>&1

# 每周日凌晨备份数据库
0 3 * * 0 cd /Users/jiangby/Dev/stock && /usr/bin/python3 backup_manager.py >> /tmp/backup.log 2>&1
```

### 4.2 使用脚本配置

项目提供自动化部署脚本：

```bash
# 安装并配置定时任务
bash deploy.sh --install

# 更新定时任务
bash deploy.sh --update-cron

# 启动看板服务
bash deploy.sh --start-dashboard
```

---

## 五、数据库管理

### 5.1 数据库结构

```
positions.db
├── positions            # 持仓表
├── annual_review        # 年度检视表
├── backup_records       # 备份记录表
├── transactions         # 交易记录表
└── risk_alerts          # 风险预警表
```

### 5.2 备份操作

```bash
# 手动备份
python3 backup_manager.py --backup

# 列出所有备份
python3 backup_manager.py --list

# 恢复指定备份
python3 backup_manager.py --restore backup_20240201_153022.db

# 清理旧备份（保留90天）
python3 backup_manager.py --clean --retention 90
```

---

## 六、常见问题

### 6.1 Tushare Token 相关

**Q: 如何获取 Tushare Token？**
1. 访问 https://tushare.pro
2. 注册并登录账号
3. 在"个人中心"获取 token

**Q: 免费版有什么限制？**
- 每分钟请求次数有限制
- 部分接口需要积分
- 建议合理设置请求频率

### 6.2 数据获取失败

**Q: 数据获取失败怎么办？**
系统会自动降级到 AkShare，无需手动干预

**Q: 如何处理停牌股票？**
系统会自动过滤停牌股票

### 6.3 性能优化

**Q: 全市场筛选很慢怎么办？**
1. 使用性能优化模块：`python3 performance_optimizer.py`
2. 调整最大线程数：在 config_extended.py 中设置
3. 启用缓存：系统默认已启用

### 6.4 看板相关

**Q: 看板无法启动？**
```bash
# 检查端口是否被占用
lsof -i :8501

# 指定其他端口启动
streamlit run dashboard/app.py --server.port 8502
```

---

## 七、升级维护

### 7.1 更新代码

```bash
# 拉最新代码
git pull origin main

# 安装新依赖
pip install -r requirements.txt
```

### 7.2 数据迁移

如果数据库结构发生变化，运行迁移脚本：

```bash
python db_init.py --migrate
```

---

## 八、安全建议

1. **Token 保护**
   - 不要将 Token 提交到代码仓库
   - 使用环境变量存储敏感信息

2. **数据备份**
   - 定期备份数据库
   - 保留多个历史版本

3. **网络配置**
   - 配置代理（如需要）
   - 设置合理的超时时间

---

## 九、故障排查

详细故障排查请参见 [TROUBLESHOOTING.md](./TROUBLESHOOTING.md)

---

## 十、技术支持

- 项目地址: https://github.com/your-repo/stock
- 问题反馈: 提交 Issue

---

**部署完成后，建议先运行测试模式验证系统正常工作：**

```bash
python3 long_term_pool.py --test
```
