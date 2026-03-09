import streamlit as st
import pandas as pd
import json
import os
import glob
from datetime import datetime
import plotly.express as px
import plotly.graph_objects as go
import pickle

st.set_page_config(page_title="量化操作系统看板", layout="wide")

st.title("🚀 量化操作系统监控看板")

# --- 侧边栏配置 ---
st.sidebar.header("配置面板")
report_root = st.sidebar.text_input("研究产物路径", "reports")
backtest_result_path = st.sidebar.text_input("回测结果路径", "rqalpha_strategies/reports/result.pkl")

# --- 评分标准说明 ---
st.sidebar.markdown("---")
st.sidebar.header("📖 评分标准说明")

with st.sidebar.expander("查看详细评分规则", expanded=False):
    st.markdown("""
    ### 🎯 总分计算 (满分100分)
    
    **1️⃣ 基本面评分 (40分)**
    - **ROE得分** (0-15分):
      - ≥20%: 15分 | ≥15%: 12分 | ≥10%: 8分 | ≥5%: 4分
    - **毛利率得分** (0-10分):
      - ≥40%: 10分 | ≥30%: 8分 | ≥20%: 5分 | ≥10%: 2分
    - **负债率得分** (0-5分):
      - ≤40%: 5分 | ≤60%: 3分
    - **增长性** (0-10分):
      - 净利润同比增长 >20%: 10分 | >10%: 6分 | >0%: 3分
    
    **⚠️ 数据缺失处理**: 若财务数据获取失败，基本面得分上限降至20分
    
    ---
    
    **2️⃣ 趋势评分 (30分)**
    - **均线趋势** (0-15分):
      - 价格 > MA60: +10分
      - MA20 > MA60 (多头排列): +5分
    - **MACD动能** (0-15分):
      - DIF > 0 (零轴上方): +5分
      - MACD红柱: +5分
      - 金叉状态: +5分
    
    ---
    
    **3️⃣ 位置/估值评分 (30分)**
    - **MA60乖离率 (Bias)** (0-20分):
      - -15% ~ 5% (黄金区间): 20分
      - 5% ~ 15% (强势区间): 10分
      - >20% (乖离过大): 0分
      - <-20% (严重超跌): 15分
    - **RSI指标** (0-10分):
      - <30 (超卖): 10分
      - 30-55 (蓄势): 8分
      - >70 (超买): 0分
      - 其他: 5分
    
    ---
    
    **4️⃣ 风控惩罚 (扣分)**
    - 最大回撤 < -30%: -10分
    - 波动率过大: 额外扣分
    
    ---
    
    ### 🚫 硬过滤规则 (Gate)
    以下情况直接淘汰 (总分为0，建议SELL):
    - 三年平均ROE < 5%
    - 平均毛利率 < 10%
    - 资产负债率 > 60%
    """)

st.sidebar.markdown("---")
st.sidebar.caption("v1.0 | 量化选股系统")

# --- 1. 每日信号监控 (Research Layer) ---
st.header("1. 每日选股信号 (Research)")

# 扫描可用日期
if os.path.exists(report_root):
    dates = []
    for d in os.listdir(report_root):
        if d.isdigit() and len(d) == 8:
            dates.append(d)
    dates.sort(reverse=True)
    
    if dates:
        selected_date = st.selectbox("选择日期", dates)
        
        # 读取 Top10
        top10_path = os.path.join(report_root, selected_date, "top10.json")
        ranking_path = os.path.join(report_root, selected_date, "ranking_full.csv")
        
        if os.path.exists(top10_path):
            with open(top10_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            # 兼容列表或字典格式
            targets = data if isinstance(data, list) else data.get('targets', [])
            
            # 转换为 DataFrame 展示
            if targets:
                df_top10 = pd.DataFrame(targets)
                
                # 关键指标高亮
                st.subheader(f"📅 {selected_date} Top 10 推荐")
                
                # 展示核心字段
                cols = ['ts_code', 'name', 'total_score', 'action', 'target_weight', 'reasons', 'close', 'tradable']
                # 确保列存在
                display_cols = [c for c in cols if c in df_top10.columns]
                
                st.dataframe(df_top10[display_cols].style.highlight_max(axis=0, subset=['total_score']), use_container_width=True)
                
                # --- 股票详情透视 ---
                st.subheader("🔍 评分逻辑透视")
                # 下拉框选择要查看的股票
                stock_options = df_top10.apply(lambda x: f"{x['ts_code']} {x.get('name', '')}", axis=1).tolist()
                selected_stock_str = st.selectbox("选择股票查看详情", stock_options)
                
                if selected_stock_str:
                    ts_code = selected_stock_str.split()[0]
                    row = df_top10[df_top10['ts_code'] == ts_code].iloc[0]
                    
                    # 布局：左侧雷达图/仪表盘，右侧文字解析
                    c1, c2 = st.columns([1, 2])
                    
                    with c1:
                        # 绘制分项得分雷达图
                        categories = ['基本面', '趋势', '位置', '风控惩罚']
                        # 确保分项分数字段存在，默认0
                        values = [
                            row.get('fundamental_score', 0),
                            row.get('trend_score', 0),
                            row.get('position_score', 0),
                            abs(row.get('risk_penalty', 0)) # 惩罚展示为正值以便绘图，或另做处理
                        ]
                        
                        fig_radar = go.Figure(data=go.Scatterpolar(
                            r=values,
                            theta=categories,
                            fill='toself',
                            name=row.get('name', ts_code)
                        ))
                        fig_radar.update_layout(
                            polar=dict(
                                radialaxis=dict(visible=True, range=[0, 30]) # 假设单项满分30-40左右
                            ),
                            margin=dict(l=20, r=20, t=20, b=20),
                            height=300
                        )
                        st.plotly_chart(fig_radar, use_container_width=True)
                        st.metric("总分", f"{row['total_score']:.1f}", delta=None)

                    with c2:
                        st.markdown(f"### {row.get('name', '')} ({ts_code}) 深度解析")
                        
                        # 解析 Reasons 字符串 (假设是 " | " 分隔)
                        reasons_list = row['reasons'].split(" | ") if isinstance(row['reasons'], str) else []
                        
                        st.markdown("#### ✅ 核心推荐理由")
                        for r in reasons_list:
                            st.info(f"• {r}")
                            
                        st.markdown("#### 📊 分项得分详情")
                        # 使用 expander 展示细节
                        with st.expander("点击查看详细得分逻辑", expanded=True):
                            st.markdown(f"""
                            *   **基本面得分**: `{row.get('fundamental_score', 0)}` 
                                *   *(基于 ROE、毛利率、增长率等财务指标)*
                            *   **趋势得分**: `{row.get('trend_score', 0)}`
                                *   *(基于 均线排列、MACD 动能)*
                            *   **位置得分**: `{row.get('position_score', 0)}`
                                *   *(基于 乖离率 Bias、RSI 超买超卖)*
                            *   **风控扣分**: `{row.get('risk_penalty', 0)}`
                                *   *(基于 最大回撤、波动率)*
                            """)
                            
                        if row.get('is_partial'):
                            st.warning("⚠️ 注意：该股票使用部分财务数据进行评估（可能因财报未披露），分数置信度略低。")

                # 信号分布图
                if 'action' in df_top10.columns:
                    st.markdown("---")
                    st.caption("Top10 整体分布")
            else:
                st.warning("Top10 文件为空")
        else:
            st.error(f"未找到 {top10_path}")
            
        # 下载全量 CSV
        if os.path.exists(ranking_path):
            with open(ranking_path, "rb") as file:
                st.download_button(
                    label="下载全量排名 (CSV)",
                    data=file,
                    file_name=f"ranking_{selected_date}.csv",
                    mime="text/csv"
                )
    else:
        st.info("暂无历史信号数据，请先运行 daily_top10.py")
else:
    st.error(f"目录 {report_root} 不存在")

st.markdown("---")

# --- 2. 策略回测表现 (Execution Layer) ---
st.header("2. 策略回测表现 (Execution)")

if os.path.exists(backtest_result_path):
    try:
        with open(backtest_result_path, 'rb') as f:
            result = pickle.load(f)
            
        summary = result.get('summary', {})
        portfolio = result.get('portfolio', pd.DataFrame())
        
        # 2.1 核心指标卡片
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("总收益率", f"{summary.get('total_returns', 0):.2%}")
        col2.metric("年化收益", f"{summary.get('annualized_returns', 0):.2%}")
        col3.metric("最大回撤", f"{summary.get('max_drawdown', 0):.2%}")
        col4.metric("夏普比率", f"{summary.get('sharpe', 0):.2f}")
        
        # 2.2 净值曲线
        if not portfolio.empty:
            # 确保索引是日期类型
            portfolio.index = pd.to_datetime(portfolio.index)
            
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=portfolio.index, y=portfolio['unit_net_value'], mode='lines', name='策略净值'))
            
            # 如果有基准
            if 'benchmark_unit_net_value' in result:
                # 基准数据可能在另一个 DataFrame 或 Series
                pass 
                
            fig.update_layout(title='策略净值曲线', xaxis_title='日期', yaxis_title='净值')
            st.plotly_chart(fig, use_container_width=True)
            
            # 2.3 持仓分析 (如有)
            st.subheader("每日持仓市值")
            st.line_chart(portfolio['market_value'])
            
    except Exception as e:
        st.error(f"读取回测结果失败: {e}")
else:
    st.info("暂无回测结果，请运行 rqalpha run 生成")

# --- 底部说明 ---
st.markdown("---")
st.caption("Designed for RQAlpha System | Powered by Streamlit")

# --- 3. 长期持有买入池 (Long-Term Buy Pool) ---
st.header("3. 长期持有买入池 (5-10年)")

long_term_root = st.sidebar.text_input("长期池报告路径", "reports/long_term")

# 读取可用日期
if os.path.exists(long_term_root):
    lt_dates = []
    for d in os.listdir(long_term_root):
        if d.isdigit() and len(d) == 8:
            lt_dates.append(d)
    lt_dates.sort(reverse=True)

    if lt_dates:
        lt_selected_date = st.selectbox("选择日期", lt_dates, key="lt_date")

        # 读取 Top10
        lt_top10_path = os.path.join(long_term_root, lt_selected_date, "top10.json")
        lt_ranking_path = os.path.join(long_term_root, lt_selected_date, "ranking_full.csv")

        if os.path.exists(lt_top10_path):
            with open(lt_top10_path, 'r', encoding='utf-8') as f:
                lt_data = json.load(f)

            lt_targets = lt_data if isinstance(lt_data, list) else lt_data.get('targets', [])

            if lt_targets:
                lt_df_top10 = pd.DataFrame(lt_targets)

                st.subheader(f"📅 {lt_selected_date} 长期买入池 Top 10")

                # 核心字段
                lt_cols = ['ts_code', 'name', 'total_score', 'fundamental_score', 'trend_score', 'position_score', 'action', 'close']
                lt_display_cols = [c for c in lt_cols if c in lt_df_top10.columns]

                st.dataframe(lt_df_top10[lt_display_cols].style.highlight_max(axis=0, subset=['total_score']), use_container_width=True)

                # 持仓跟踪
                st.subheader("持仓跟踪")
                try:
                    from position_tracker import PositionTracker
                    tracker = PositionTracker()
                    positions_df = tracker.get_position_summary()

                    if not positions_df.empty:
                        st.dataframe(positions_df, use_container_width=True)

                        # 持仓收益统计
                        if not positions_df.empty:
                            st.write("持仓统计:")
                            total_return = (positions_df['收益金额'].sum() / 100000) * 100
                            st.metric("总收益率", f"{total_return:.2f}%")

                except Exception as e:
                    st.warning(f"持仓跟踪暂不可用: {e}")

                # 风险评估
                st.subheader("风险评估")
                try:
                    from risk_assessor import RiskAssessor
                    assessor = RiskAssessor()
                    risk_assessment = assessor.assess_portfolio_risk()

                    # 整体风险
                    col1, col2, col3 = st.columns(3)
                    col1.metric("风险等级", risk_assessment['overall_risk'])
                    col2.metric("严重预警", risk_assessment['overall_score'] if isinstance(risk_assessment['overall_score'], int) else risk_assessment['overall_score'].get('critical_count', 0))
                    col3.metric("一般预警", risk_assessment['overall_score'].get('warning_count', 0) if isinstance(risk_assessment['overall_score'], dict) else 0)

                    # 预警详情
                    if risk_assessment['alerts']:
                        st.write("风险预警:")
                        for alert in risk_assessment['alerts']:
                            level_color = "🔴" if alert.alert_level == 'CRITICAL' else "🟡"
                            st.write(f"  {level_color} {alert.ts_code}: {alert.alert_message}")

                except Exception as e:
                    st.warning(f"风险评估暂不可用: {e}")

        else:
            st.error(f"未找到 {lt_top10_path}")

        # 下载全量 CSV
        if os.path.exists(lt_ranking_path):
            with open(lt_ranking_path, "rb") as file:
                st.download_button(
                    label="下载全量长期池 (CSV)",
                    data=file,
                    file_name=f"long_term_pool_{lt_selected_date}.csv",
                    mime="text/csv"
                )
    else:
        st.info("暂无长期买入池数据，请先运行 long_term_pool.py")
else:
    st.error(f"目录 {long_term_root} 不存在")

st.markdown("---")
st.caption("v2.0 | 长期持有买入池系统")
