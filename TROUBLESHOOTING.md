# 长期持有买入池系统故障排查手册

生成日期: 2026-02-19

---

## 一、数据获取相关问题

### 1.1 Tushare Token 错误

**现象**: `报错：Tushare token 验证失败`

**解决方案**:
1. 检查 `config.py` 中的 `TUSHARE_TOKEN` 是否正确填写
2. 访问 https://tushare.pro 确认 Token 是否有效
3. 检查网络是否可以访问 Tushare 服务器

### 1.2 数据获取超时

**现象**: `TimeoutError: Request timeout`

**解决方案**:
1. 检查网络连接
2. 增加 `config_extended.py` 中的 `timeout_seconds`
3. 减少批量请求的数量

### 1.3 全市场筛选返回空

**现象**: `全市场过滤后，通过筛选的股票为0`

**可能原因**:
1. ST股过多导致全部被过滤
2. 网络问题导致数据获取失败
3. 交易所数据源问题

**解决方案**:
1. 查看日志文件 `./logs/long_term_pool.log`
2. 尝试使用 `--test` 模式运行
3. 检查过滤规则配置

---

## 二、数据库相关问题

### 2.1 数据库初始化失败

**现象**: `sqlite3.OperationalError: database is locked`

**解决方案**:
1. 检查是否有其他进程正在使用数据库
2. 停止所有 Python 进程后重试
3. 删除数据库文件后重新初始化

### 2.2 持仓记录丢失

**现象**: `持仓记录突然消失`

**解决方案**:
1. 检查数据库文件是否损坏
2. 从备份恢复：`python backup_manager.py --restore backup_xxx.db`
3. 检查数据库路径配置

### 2.3 表结构不匹配

**现象**: `OperationalError: no such table: positions`

**解决方案**:
1. 运行数据库初始化：`python db_init.py --init`
2. 或者运行迁移脚本：`python db_init.py --migrate`

---

## 三、运行时错误

### 3.1 ModuleNotFoundError

**现象**: `ModuleNotFoundError: No module named 'xxx'`

**解决方案**:
1. 确保虚拟环境已激活
2. 安装缺失的依赖：`pip install xxx`
3. 重新安装所有依赖：`pip install -r requirements.txt`

### 3.2 ImportError

**现象**: `ImportError: cannot import name 'xxx' from 'yyy'`

**常见场景**:
- 循环导入
- 模块路径问题

**解决方案**:
1. 检查代码中是否有循环导入
2. 确保所有文件在正确的目录中
3. 尝试重新启动 Python

### 3.3 KeyError

**现象**: `KeyError: 'ts_code'`

**解决方案**:
1. 检查数据框是否包含所需列
2. 查看数据框的列名：`print(df.columns)`
3. 检查代码中的列名是否正确

---

## 四、性能问题

### 4.1 全市场筛选很慢

**现象**: `全市场筛选耗时超过10分钟`

**解决方案**:
1. 运行性能优化模块：`python performance_optimizer.py --benchmark 1000`
2. 调整 `config_extended.py` 中的 `max_workers`
3. 使用缓存：数据会自动缓存到 `./cache` 目录

### 4.2 内存占用过高

**现象**: `MemoryError` 或系统变慢

**解决方案**:
1. 减少批量处理的大小
2. 分批处理股票列表
3. 关闭不使用的应用

---

## 五、邮件通知问题

### 5.1 邮件发送失败

**现象**: `SMTPAuthenticationError: Authentication failed`

**解决方案**:
1. 检查邮箱配置是否正确
2. 对于163等邮箱，使用"授权码"而非登录密码
3. 检查 SMTP 端口是否正确（SSL用465）

### 5.2 邮件内容乱码

**现象**: `邮件中的中文显示为乱码`

**解决方案**:
1. 确保 `mailer.py` 中使用正确的编码格式
2. 设置邮件主题为 UTF-8 编码
3. 使用 HTML 邮件格式

---

## 六、看板相关问题

### 6.1 看板无法启动

**现象**: `Streamlit 端口无法打开`

**解决方案**:
1. 检查 Streamlit 是否已安装：`pip install streamlit`
2. 检查端口是否被占用：`lsof -i :8501`
3. 尝试重新启动

### 6.2 数据显示异常

**现象**: `看板中显示 "暂无数据"`

**解决方案**:
1. 确认报告文件存在于 `reports/long_term/` 目录
2. 检查文件权限
3. 查看浏览器控制台是否有错误

---

## 七、回测问题

### 7.1 回测结果异常

**现象**: `年化收益率异常（如超过100%）`

**可能原因**:
1. 数据获取错误
2. 计算逻辑错误
3. 价格数据未复权

**解决方案**:
1. 检查数据质量
2. 验证计算逻辑
3. 使用复权后的价格数据

### 7.2 回测卡死

**现象**: `回测程序长时间无响应`

**解决方案**:
1. 减少回测时间范围
2. 减少测试股票数量
3. 检查是否有死循环

---

## 八、日志分析

### 8.1 查看日志

**日志位置**:
- 主日志: `./logs/long_term_pool.log`
- 回测日志: `./logs/backtest.log`
- 批量更新日志: `./logs/batch_updater.log`

### 8.2 启用调试模式

**方法**:
```python
# 在 config_extended.py 中设置
DEBUG_MODE = True
```

---

## 九、获取帮助

如果以上方法都无法解决问题：

1. 查看项目文档
   - [README.md](./README.md)
   - [DEPLOYMENT.md](./DEPLOYMENT.md)

2. 提交 Issue
   - 访问项目仓库
   - 提交详细的错误信息和复现步骤

3. 联系技术支持
   - 提供系统环境信息
   - 提供错误日志
   - 描述问题场景
