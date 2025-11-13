import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

st.set_page_config(
    page_title="Automated FTP Tracking Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("Automated FTP Tracking & Analytics Dashboard")
st.markdown("This dashboard provides automated visual insights into First Time Pass (FTP) trends, phase-level performance, and process stability across time.")

# ----------------------- File Upload -----------------------
uploaded_file = st.file_uploader("Upload FTP Data File (Excel or CSV)", type=["xlsx", "xls", "csv"])

if uploaded_file:
    # Load data
    if uploaded_file.name.lower().endswith(".csv"):
        df = pd.read_csv(uploaded_file)
    else:
        df = pd.read_excel(uploaded_file)

    # Clean and format
    df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
    df.dropna(subset=['Date'], inplace=True)
    df['Is_First_Time_Pass'] = df['Is_First_Time_Pass'].astype(str).str.strip().str.upper()

    # Sidebar filters
    st.sidebar.header("Filters")
    phases = sorted(df['Phase'].dropna().unique())
    selected_phases = st.sidebar.multiselect("Select Phases", phases, default=phases)
    min_date, max_date = df['Date'].min(), df['Date'].max()
    date_range = st.sidebar.slider("Select Date Range", min_value=min_date.to_pydatetime(), max_value=max_date.to_pydatetime(), value=(min_date.to_pydatetime(), max_date.to_pydatetime()))
    ftp_threshold = st.sidebar.slider("FTP Threshold (%)", 80, 100, 95)

    df = df[(df['Phase'].isin(selected_phases)) & (df['Date'].between(date_range[0], date_range[1]))]

    # ----------------------- FTP Summary -----------------------
    ftp_summary = (
        df.groupby('Date')
        .agg(
            Total_Cases=('Transaction_ID', 'count'),
            First_Passes=('Is_First_Time_Pass', lambda s: (s == 'Y').sum())
        )
        .reset_index()
        .sort_values('Date')
    )
    ftp_summary['FTP_Rate'] = (ftp_summary['First_Passes'] / ftp_summary['Total_Cases']) * 100
    ftp_summary['Rolling_Avg'] = ftp_summary['FTP_Rate'].rolling(window=7, min_periods=1).mean()
    ftp_summary['Cumulative_FTP'] = ftp_summary['First_Passes'].cumsum() / ftp_summary['Total_Cases'].cumsum() * 100

    # ----------------------- KPIs -----------------------
    st.markdown("---")
    st.subheader("Key FTP Metrics")
    col1, col2, col3 = st.columns(3)
    current_ftp = ftp_summary['FTP_Rate'].iloc[-1]
    avg_ftp = ftp_summary['FTP_Rate'].mean()
    total_cases = df['Transaction_ID'].count()

    color = "#00C851" if current_ftp >= ftp_threshold else "#ffbb33" if current_ftp >= (ftp_threshold - 5) else "#ff4444"
    st.markdown(f"""
        <div style='background-color:{color};padding:10px;border-radius:8px;text-align:center;color:white;font-size:16px'>
            Current FTP: {current_ftp:.2f}% | Average FTP: {avg_ftp:.2f}% | Target: {ftp_threshold}%
        </div>
    """, unsafe_allow_html=True)

    col1.metric("Current FTP Rate", f"{current_ftp:.2f}%")
    col2.metric("Average FTP Rate", f"{avg_ftp:.2f}%")
    col3.metric("Total Transactions", f"{total_cases:,}")

    # ----------------------- Multi-tab Visuals -----------------------
    st.markdown("---")
    st.subheader("Automated FTP Tracking Insights")
    tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
        "FTP Trend",
        "Cumulative FTP",
        "FTP by Phase",
        "FTP Stability Heatmap",
        "Low-FTP Alert Days",
        "FTP Control Chart",
        "Rework Reasons"
    ])

    # FTP Trend
    with tab1:
        fig1 = px.line(ftp_summary, x='Date', y=['FTP_Rate', 'Rolling_Avg'], title="FTP Trend (with Rolling Average)")
        fig1.update_layout(template="plotly_white", yaxis_title="FTP %", legend_title_text="Metric")
        st.plotly_chart(fig1, use_container_width=True)

    # Cumulative FTP
    with tab2:
        fig2 = px.area(ftp_summary, x='Date', y='Cumulative_FTP', title="Cumulative FTP Over Time", color_discrete_sequence=['#2E86DE'])
        fig2.update_layout(template="plotly_white", yaxis_title="Cumulative FTP %")
        st.plotly_chart(fig2, use_container_width=True)

    # FTP by Phase
    with tab3:
        ftp_by_phase = (
            df.groupby('Phase')
            .agg(
                Total_Cases=('Transaction_ID', 'count'),
                First_Passes=('Is_First_Time_Pass', lambda s: (s == 'Y').sum())
            )
            .reset_index()
        )
        ftp_by_phase['FTP_Rate'] = (ftp_by_phase['First_Passes'] / ftp_by_phase['Total_Cases']) * 100
        fig3 = px.bar(ftp_by_phase, x='Phase', y='FTP_Rate', title="FTP Rate by Phase", text='FTP_Rate', color='FTP_Rate', color_continuous_scale='Tealgrn')
        fig3.update_traces(texttemplate='%{text:.2f}%', textposition='outside')
        fig3.update_layout(template="plotly_white", yaxis_title="FTP %")
        st.plotly_chart(fig3, use_container_width=True)

    # FTP Stability Heatmap (month-week)
    with tab4:
        ftp_summary['Month'] = ftp_summary['Date'].dt.strftime('%b')
        ftp_summary['Week'] = ftp_summary['Date'].dt.isocalendar().week
        fig4 = px.density_heatmap(
            ftp_summary,
            x='Week',
            y='Month',
            z='FTP_Rate',
            color_continuous_scale='RdYlGn',
            title="FTP Stability Heatmap (Week vs Month)"
        )
        fig4.update_layout(template="plotly_white")
        st.plotly_chart(fig4, use_container_width=True)

    # Low FTP Alert Days
    with tab5:
        low_ftp_days = ftp_summary[ftp_summary['FTP_Rate'] < ftp_threshold]
        if not low_ftp_days.empty:
            fig5 = px.bar(low_ftp_days, x='Date', y='FTP_Rate', title="Low FTP Days (< Threshold)", color_discrete_sequence=['#E74C3C'])
            st.plotly_chart(fig5, use_container_width=True)
        else:
            st.success("All days meet or exceed the FTP threshold.")

    # Control Chart
    with tab6:
        mean = ftp_summary['FTP_Rate'].mean()
        std = ftp_summary['FTP_Rate'].std()
        ucl, lcl = mean + (3 * std), mean - (3 * std)
        fig6 = go.Figure()
        fig6.add_trace(go.Scatter(x=ftp_summary['Date'], y=ftp_summary['FTP_Rate'], mode='lines+markers', name='FTP Rate'))
        fig6.add_hline(y=ucl, line_dash="dash", line_color="red", annotation_text="UCL")
        fig6.add_hline(y=lcl, line_dash="dash", line_color="red", annotation_text="LCL")
        fig6.add_hline(y=mean, line_dash="dot", line_color="green", annotation_text="Mean")
        fig6.update_layout(title="FTP Control Chart", yaxis_title="FTP %", template="plotly_white")
        st.plotly_chart(fig6, use_container_width=True)

    # Rework Reasons
    with tab7:
        rework_df = df[df['Is_First_Time_Pass'] != 'Y']
        if rework_df.empty:
            st.info("No rework cases found for this selection.")
        else:
            rework_reason = rework_df['Rework_Reason'].value_counts().reset_index()
            rework_reason.columns = ['Reason', 'Count']
            fig7 = px.bar(rework_reason, x='Reason', y='Count', title="Top Rework Reasons", text='Count', color='Reason', color_discrete_sequence=px.colors.qualitative.Vivid)
            fig7.update_traces(texttemplate='%{text}', textposition='outside')
            st.plotly_chart(fig7, use_container_width=True)

else:
    st.info("Upload an Excel or CSV file to begin analysis.")
