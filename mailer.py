# mailer.py
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
import os
import logging
import config

logger = logging.getLogger(__name__)

class ReportMailer:
    """邮件发送工具类"""
    
    def __init__(self):
        self.conf = config.EMAIL_CONFIG
        self.enabled = self.conf.get("enabled", False)
        
    def send_report(self, date_str, top10_df, attachment_path=None):
        """
        发送分析报告
        
        Args:
            date_str: 报告日期 (YYYYMMDD)
            top10_df: Top10 结果 DataFrame (用于生成 HTML 表格)
            attachment_path: 附件文件路径 (可选, 如 CSV 报告)
        """
        if not self.enabled:
            logger.info("邮件发送已禁用，跳过。")
            return

        sender = self.conf["sender_email"]
        password = self.conf["sender_password"]
        receiver = self.conf["receiver_email"]
        smtp_server = self.conf["smtp_server"]
        smtp_port = self.conf["smtp_port"]

        # 检查配置是否已修改
        if "your_email" in sender or "your_auth_code" in password:
            logger.warning("邮件配置未修改 (包含默认值)，无法发送邮件。请修改 config.py。")
            return

        msg = MIMEMultipart()
        msg["Subject"] = f"📈 量化Top10日报 - {date_str}"
        msg["From"] = sender
        msg["To"] = receiver

        # 生成 HTML 正文
        html_content = f"""
        <html>
            <body>
                <h2>📅 {date_str} 量化选股 Top10 推荐</h2>
                <p>今日筛选结果如下，详情请查看附件或登录 Dashboard。</p>
                {self._df_to_html(top10_df)}
                <br>
                <p style="font-size: 12px; color: gray;">
                    注：本邮件由系统自动发送，仅供参考，不构成投资建议。<br>
                    生成时间: {os.popen('date').read().strip()}
                </p>
            </body>
        </html>
        """
        msg.attach(MIMEText(html_content, "html"))

        # 添加附件
        if attachment_path and os.path.exists(attachment_path):
            try:
                with open(attachment_path, "rb") as f:
                    part = MIMEApplication(f.read(), Name=os.path.basename(attachment_path))
                part['Content-Disposition'] = f'attachment; filename="{os.path.basename(attachment_path)}"'
                msg.attach(part)
            except Exception as e:
                logger.error(f"添加附件失败: {e}")

        # 发送
        try:
            # 使用 SSL 连接
            with smtplib.SMTP_SSL(smtp_server, smtp_port) as server:
                server.login(sender, password)
                server.sendmail(sender, receiver, msg.as_string())
            logger.info(f"✅ 邮件已成功发送至 {receiver}")
        except Exception as e:
            logger.error(f"❌ 邮件发送失败: {e}")

    def _df_to_html(self, df):
        """将 DataFrame 转换为美观的 HTML 表格"""
        if df.empty:
            return "<p>今日无符合条件的股票。</p>"
            
        # 选取关键列
        cols = ['ts_code', 'name', 'total_score', 'action', 'target_weight', 'close', 'reasons']
        # 确保列存在
        display_cols = [c for c in cols if c in df.columns]
        
        # 截断过长的理由
        df_show = df[display_cols].copy()
        if 'reasons' in df_show.columns:
            df_show['reasons'] = df_show['reasons'].apply(lambda x: x[:30] + "..." if len(str(x)) > 30 else x)
            
        # 使用 Pandas 自带样式
        # 这里只做简单的 HTML 转换，配合一些内联 CSS
        table_html = df_show.to_html(index=False, border=0, classes='styled-table')
        
        # 注入 CSS 样式
        style = """
        <style>
            .styled-table {
                border-collapse: collapse;
                margin: 25px 0;
                font-size: 0.9em;
                font-family: sans-serif;
                min-width: 400px;
                box-shadow: 0 0 20px rgba(0, 0, 0, 0.15);
            }
            .styled-table thead tr {
                background-color: #009879;
                color: #ffffff;
                text-align: left;
            }
            .styled-table th,
            .styled-table td {
                padding: 12px 15px;
            }
            .styled-table tbody tr {
                border-bottom: 1px solid #dddddd;
            }
            .styled-table tbody tr:nth-of-type(even) {
                background-color: #f3f3f3;
            }
            .styled-table tbody tr:last-of-type {
                border-bottom: 2px solid #009879;
            }
        </style>
        """
        return style + table_html
