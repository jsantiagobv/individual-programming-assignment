#!/usr/bin/env python3
"""
Streamlit Dashboard for Real-Time Air Quality Analytics

This dashboard provides real-time visualization of air quality data
processed by the streaming analytics engine.

Author: Santiago Bolaños Vega
Date: 2025-09-22
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import seaborn as sns
import matplotlib.pyplot as plt
import time
import os
import sys
from datetime import datetime, timedelta
from scipy import stats
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

# Import analytics module from same directory
from streaming_analytics import StreamingAnalytics

# Page configuration
st.set_page_config(
    page_title="Air Quality Streaming Analytics",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .anomaly-alert {
        background-color: #ffebee;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #f44336;
    }
</style>
""", unsafe_allow_html=True)

@st.cache_resource
def initialize_analytics():
    """Initialize the streaming analytics engine."""
    csv_file = "../phase_1_streaming_infrastructure/data/processed/air_quality_clean.csv"
    return StreamingAnalytics(csv_file)

@st.cache_data(ttl=2)
def load_filtered_data(csv_file: str, range_key: str) -> pd.DataFrame:
    """Load CSV and filter by selected time range using dataset max timestamp as reference."""
    if not os.path.exists(csv_file):
        return pd.DataFrame()

    df = pd.read_csv(csv_file)
    if 'timestamp' not in df.columns:
        return pd.DataFrame()

    df['datetime'] = pd.to_datetime(df['timestamp'], errors='coerce')
    df = df[df['datetime'].notna()].copy()
    if df.empty:
        return df

    end_time = df['datetime'].max()
    ranges = {
        'Today': pd.Timedelta(days=1),
        'Last 7 days': pd.Timedelta(days=7),
        'Last 30 days': pd.Timedelta(days=30),
        'Last 365 days': pd.Timedelta(days=365),
        'All data': None,
    }
    delta = ranges.get(range_key)
    if delta is None:
        return df.sort_values('datetime')

    start_time = end_time - delta
    return df[(df['datetime'] >= start_time) & (df['datetime'] <= end_time)].sort_values('datetime')

def create_stacked_timeseries(df: pd.DataFrame):
    """Render four full-width stacked time series plots for pollutants."""
    if df.empty:
        st.info("No data available for time series visualization.")
        return

    pollutants = [
        ('co_gt', 'CO (mg/m³)', '#1f77b4'),
        ('nox_gt', 'NOx (ppb)', '#ff7f0e'),
        ('no2_gt', 'NO2 (µg/m³)', '#2ca02c'),
        ('c6h6_gt', 'Benzene (µg/m³)', '#d62728'),
    ]

    for col, title, color in pollutants:
        if col in df.columns:
            series = pd.to_numeric(df[col], errors='coerce')
            fig = go.Figure(
                data=[go.Scatter(x=df['datetime'], y=series, mode='lines', line=dict(color=color, width=2))]
            )
            fig.update_layout(
                title=title,
                xaxis_title="Time",
                yaxis_title=title,
                height=300,
                margin=dict(l=40, r=20, t=60, b=40)
            )
            st.plotly_chart(fig, use_container_width=True)

def create_correlation_heatmap_from_df(df: pd.DataFrame):
    """Create correlation heatmap for pollutants from filtered DataFrame."""
    if df.empty:
        return None
    cols = ['co_gt', 'nox_gt', 'no2_gt', 'c6h6_gt']
    present = [c for c in cols if c in df.columns]
    if len(present) < 2:
        return None
    numeric_df = df[present].apply(pd.to_numeric, errors='coerce').dropna()
    if len(numeric_df) < 2:
        return None
    corr_matrix = numeric_df.corr()
    fig = px.imshow(
        corr_matrix,
        text_auto=True,
        aspect="auto",
        color_continuous_scale="RdBu_r",
        title="Pollutant Correlation Matrix (Selected Range)"
    )
    fig.update_layout(height=400)
    return fig

def create_anomaly_plot(analytics):
    """Create anomaly detection visualization."""
    anomalies = analytics.current_stats.get('anomalies', [])
    
    if not anomalies:
        return None
    
    df_anomalies = pd.DataFrame(anomalies)
    
    fig = go.Figure()
    
    for pollutant in df_anomalies['pollutant'].unique():
        pollutant_data = df_anomalies[df_anomalies['pollutant'] == pollutant]
        
        fig.add_trace(go.Scatter(
            x=pollutant_data['timestamp'],
            y=pollutant_data['value'],
            mode='markers',
            name=f'{pollutant} Anomalies',
            marker=dict(
                size=10,
                color=pollutant_data['z_score'],
                colorscale='Reds',
                showscale=True,
                colorbar=dict(title="Z-Score")
            ),
            hovertemplate=f'<b>{pollutant} Anomaly</b><br>' +
                         'Time: %{x}<br>' +
                         'Value: %{y}<br>' +
                         'Z-Score: %{marker.color}<br>' +
                         '<extra></extra>'
        ))
    
    fig.update_layout(
        title="Detected Anomalies",
        xaxis_title="Time",
        yaxis_title="Pollutant Value",
        height=400
    )
    
    return fig

def create_temporal_patterns(analytics):
    """Create temporal pattern analysis."""
    patterns = analytics.current_stats.get('temporal_patterns', {})
    
    if not patterns:
        return None
    
    fig = make_subplots(
        rows=1, cols=2,
        subplot_titles=('Hourly CO Pattern', 'Daily CO Pattern'),
        horizontal_spacing=0.1
    )
    
    # Hourly pattern
    if 'hourly_co_pattern' in patterns:
        hours = list(patterns['hourly_co_pattern'].keys())
        values = list(patterns['hourly_co_pattern'].values())
        
        fig.add_trace(
            go.Scatter(
                x=hours,
                y=values,
                mode='lines+markers',
                name='Hourly CO',
                line=dict(color='#1f77b4', width=3)
            ),
            row=1, col=1
        )
    
    # Daily pattern
    if 'daily_co_pattern' in patterns:
        days = list(patterns['daily_co_pattern'].keys())
        values = list(patterns['daily_co_pattern'].values())
        day_names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
        
        fig.add_trace(
            go.Scatter(
                x=[day_names[d] for d in days],
                y=values,
                mode='lines+markers',
                name='Daily CO',
                line=dict(color='#ff7f0e', width=3)
            ),
            row=1, col=2
        )
    
    fig.update_layout(
        height=400,
        title_text="Temporal Patterns in CO Levels",
        title_x=0.5,
        showlegend=False
    )
    
    return fig

def detect_outliers_zscore(df: pd.DataFrame, columns: list, threshold: float = 3.0) -> pd.DataFrame:
    """Detect outliers using Z-score method."""
    outliers = []
    
    for col in columns:
        if col in df.columns:
            # Convert to numeric but keep original indices
            numeric_values = pd.to_numeric(df[col], errors='coerce')
            
            # Find valid (non-NaN) values
            valid_mask = numeric_values.notna()
            if valid_mask.sum() < 10:  # Need minimum data points
                continue
            
            # Get valid values and their original indices
            valid_values = numeric_values[valid_mask]
            valid_indices = valid_values.index
            
            # Calculate Z-scores on valid values
            z_scores = np.abs(stats.zscore(valid_values))
            outlier_mask = z_scores > threshold
            
            if outlier_mask.any():
                # Get outlier indices in the original DataFrame
                outlier_indices = valid_indices[outlier_mask]
                outlier_values = valid_values[outlier_mask]
                outlier_z_scores = z_scores[outlier_mask]
                
                for i, idx in enumerate(outlier_indices):
                    # Get timestamp using the original DataFrame index
                    timestamp = 'unknown'
                    try:
                        if 'datetime' in df.columns and idx in df.index:
                            timestamp = df.loc[idx, 'datetime']
                        elif 'datetime' in df.columns and idx < len(df):
                            timestamp = df.iloc[idx]['datetime']
                    except (IndexError, KeyError):
                        timestamp = 'unknown'
                    
                    outliers.append({
                        'index': idx,
                        'column': col,
                        'value': float(outlier_values.iloc[i]),
                        'z_score': float(outlier_z_scores[i]),
                        'timestamp': timestamp,
                        'method': 'z_score'
                    })
    
    return pd.DataFrame(outliers)

def detect_outliers_iqr(df: pd.DataFrame, columns: list) -> pd.DataFrame:
    """Detect outliers using Interquartile Range (IQR) method."""
    outliers = []
    
    for col in columns:
        if col in df.columns:
            # Convert to numeric but keep original indices
            numeric_values = pd.to_numeric(df[col], errors='coerce')
            
            # Find valid (non-NaN) values
            valid_mask = numeric_values.notna()
            if valid_mask.sum() < 10:  # Need minimum data points
                continue
            
            # Get valid values and their original indices
            valid_values = numeric_values[valid_mask]
            valid_indices = valid_values.index
            
            # Calculate IQR bounds
            Q1 = valid_values.quantile(0.25)
            Q3 = valid_values.quantile(0.75)
            IQR = Q3 - Q1
            lower_bound = Q1 - 1.5 * IQR
            upper_bound = Q3 + 1.5 * IQR
            
            # Find outliers
            outlier_mask = (valid_values < lower_bound) | (valid_values > upper_bound)
            
            if outlier_mask.any():
                # Get outlier indices in the original DataFrame
                outlier_indices = valid_indices[outlier_mask]
                outlier_values = valid_values[outlier_mask]
                
                for i, idx in enumerate(outlier_indices):
                    # Get timestamp using the original DataFrame index
                    timestamp = 'unknown'
                    try:
                        if 'datetime' in df.columns and idx in df.index:
                            timestamp = df.loc[idx, 'datetime']
                        elif 'datetime' in df.columns and idx < len(df):
                            timestamp = df.iloc[idx]['datetime']
                    except (IndexError, KeyError):
                        timestamp = 'unknown'
                    
                    outliers.append({
                        'index': idx,
                        'column': col,
                        'value': float(outlier_values.iloc[i]),
                        'iqr_score': float((outlier_values.iloc[i] - Q1) / IQR) if IQR > 0 else 0,
                        'timestamp': timestamp,
                        'method': 'iqr'
                    })
    
    return pd.DataFrame(outliers)

def detect_outliers_isolation_forest(df: pd.DataFrame, columns: list, contamination: float = 0.1) -> pd.DataFrame:
    """Detect outliers using Isolation Forest method."""
    outliers = []
    
    # Prepare data for Isolation Forest
    numeric_cols = [col for col in columns if col in df.columns]
    if len(numeric_cols) < 2:
        return pd.DataFrame(outliers)
    
    # Get numeric data
    data = df[numeric_cols].apply(pd.to_numeric, errors='coerce').dropna()
    if len(data) < 10:
        return pd.DataFrame(outliers)
    
    # Standardize the data
    scaler = StandardScaler()
    data_scaled = scaler.fit_transform(data)
    
    # Apply Isolation Forest
    iso_forest = IsolationForest(contamination=contamination, random_state=42)
    outlier_labels = iso_forest.fit_predict(data_scaled)
    
    # Get outlier indices
    outlier_indices = data[outlier_labels == -1].index
    
    for idx in outlier_indices:
        if idx < len(df):
            # Get timestamp using the original DataFrame index
            timestamp = 'unknown'
            try:
                if 'datetime' in df.columns and idx in df.index:
                    timestamp = df.loc[idx, 'datetime']
                elif 'datetime' in df.columns and idx < len(df):
                    timestamp = df.iloc[idx]['datetime']
            except (IndexError, KeyError):
                timestamp = 'unknown'
            
            outliers.append({
                'index': idx,
                'columns': ', '.join(numeric_cols),
                'timestamp': timestamp,
                'method': 'isolation_forest',
                'anomaly_score': float(iso_forest.decision_function(data_scaled[data.index == idx])[0])
            })
    
    return pd.DataFrame(outliers)

def create_outlier_visualization(df: pd.DataFrame, outliers_df: pd.DataFrame, method: str):
    """Create visualization showing outliers on time series."""
    if outliers_df.empty or df.empty:
        return None
    
    # Get pollutant columns
    pollutant_cols = ['co_gt', 'nox_gt', 'no2_gt', 'c6h6_gt']
    available_cols = [col for col in pollutant_cols if col in df.columns]
    
    if not available_cols:
        return None
    
    fig = make_subplots(
        rows=len(available_cols), cols=1,
        subplot_titles=[f'{col.upper()} Outliers ({method})' for col in available_cols],
        vertical_spacing=0.1
    )
    
    colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728']
    
    for i, col in enumerate(available_cols):
        if col in df.columns:
            values = pd.to_numeric(df[col], errors='coerce')
            
            # Add main time series
            fig.add_trace(
                go.Scatter(
                    x=df['datetime'],
                    y=values,
                    mode='lines',
                    name=f'{col}',
                    line=dict(color=colors[i], width=1),
                    opacity=0.7
                ),
                row=i+1, col=1
            )
            
            # Add outliers
            col_outliers = outliers_df[outliers_df['column'] == col] if 'column' in outliers_df.columns else pd.DataFrame()
            if not col_outliers.empty:
                outlier_values = []
                outlier_times = []
                
                for _, outlier_row in col_outliers.iterrows():
                    idx = outlier_row['index']
                    outlier_value = outlier_row['value']
                    outlier_time = outlier_row['timestamp']
                    
                    # Use the actual outlier values and times from detection
                    outlier_values.append(outlier_value)
                    outlier_times.append(outlier_time)
                
                fig.add_trace(
                    go.Scatter(
                        x=outlier_times,
                        y=outlier_values,
                        mode='markers',
                        name=f'{col} outliers',
                        marker=dict(color='red', size=8, symbol='x'),
                        showlegend=False
                    ),
                    row=i+1, col=1
                )
    
    fig.update_layout(
        height=300 * len(available_cols),
        title_text=f"Outlier Detection Results ({method})",
        title_x=0.5,
        showlegend=False
    )
    
    return fig

def main():
    """Main dashboard function."""
    
    # Initialize session state for efficient updates
    if 'last_refresh' not in st.session_state:
        st.session_state.last_refresh = time.time()
    
    # Header
    st.markdown('<h1 class="main-header">🌍 Air Quality Streaming Analytics Dashboard</h1>', 
                unsafe_allow_html=True)
    
    # Initialize analytics
    analytics = initialize_analytics()
    
    # Sidebar controls
    st.sidebar.header("Dashboard Controls")
    
    # Time range selector
    csv_path = "../phase_1_streaming_infrastructure/data/processed/air_quality_clean.csv"
    range_key = st.sidebar.selectbox(
        "Time range",
        options=["Today", "Last 7 days", "Last 30 days", "Last 365 days", "All data"],
        index=2
    )

    # Auto-refresh toggle
    auto_refresh = st.sidebar.checkbox("Auto-refresh (every 5 seconds)", value=True)
    
    # Refresh interval
    refresh_interval = st.sidebar.slider("Refresh interval (seconds)", 1, 30, 5)
    
    # Manual refresh button
    if st.sidebar.button("🔄 Refresh Now"):
        st.session_state.last_refresh = time.time()
        st.rerun()
    
    # Process new data for summary
    current_stats = analytics.process_new_data()
    summary_stats = analytics.get_summary_stats()
    
    # Load filtered DataFrame for visualizations
    df_filtered = load_filtered_data(csv_path, range_key)
    
    # Status indicators
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            label="📊 Total Records",
            value=f"{summary_stats['total_records']:,}",
            delta=None
        )
    
    with col2:
        st.metric(
            label="⏰ Last Update",
            value=summary_stats['last_update'][:19] if summary_stats['last_update'] else "Never",
            delta=None
        )
    
    with col3:
        st.metric(
            label="🚨 Recent Anomalies",
            value=summary_stats['recent_anomalies'],
            delta=None
        )
    
    with col4:
        file_status = "✅ Connected" if summary_stats['file_exists'] else "❌ Disconnected"
        st.metric(
            label="📁 Data Source",
            value=file_status,
            delta=None
        )
    
    # Main content tabs
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["📈 Time Series", "🔗 Correlations", "🚨 Anomalies", "📊 Patterns", "🔍 Outliers"])
    
    with tab1:
        st.header("Real-Time Pollutant Levels")
        
        # Stacked, full-width time series plots for selected range
        if df_filtered.empty:
            st.info("No data available for the selected range. Make sure Phase 1 consumer is running.")
        else:
            st.caption(f"Showing: {range_key} | Records: {len(df_filtered):,}")
            create_stacked_timeseries(df_filtered)
    
    with tab2:
        st.header("Pollutant Correlations")
        
        # Correlation heatmap for selected range
        corr_fig = create_correlation_heatmap_from_df(df_filtered)
        if corr_fig:
            st.plotly_chart(corr_fig, use_container_width=True)
        else:
            st.info("Insufficient data for correlation analysis in the selected range.")
    
    with tab3:
        st.header("Anomaly Detection")
        
        # Anomaly plot
        anomaly_fig = create_anomaly_plot(analytics)
        if anomaly_fig:
            st.plotly_chart(anomaly_fig, use_container_width=True)
        else:
            st.success("No anomalies detected in recent data.")
        
        # Anomaly details
        anomalies = analytics.current_stats.get('anomalies', [])
        if anomalies:
            st.subheader("Anomaly Details")
            anomaly_df = pd.DataFrame(anomalies)
            st.dataframe(anomaly_df, use_container_width=True)
    
    with tab4:
        st.header("Temporal Patterns")
        
        # Temporal patterns
        patterns_fig = create_temporal_patterns(analytics)
        if patterns_fig:
            st.plotly_chart(patterns_fig, use_container_width=True)
        else:
            st.info("Insufficient data for temporal pattern analysis.")
    
    with tab5:
        st.header("Outlier Detection")
        
        if df_filtered.empty:
            st.info("No data available for outlier analysis in the selected range.")
        else:
            st.caption(f"Analyzing outliers in: {range_key} | Records: {len(df_filtered):,}")
            
            # Outlier detection configuration
            st.info("**How outliers are calculated:** Each method analyzes pollutant values (CO, NOx, NO2, Benzene) to identify unusual readings that deviate significantly from normal patterns.")
            
            # Initialize session state
            if 'detection_method' not in st.session_state:
                st.session_state.detection_method = "Z-Score"
            if 'calculation_mode' not in st.session_state:
                st.session_state.calculation_mode = "Per Pollutant"
            if 'threshold' not in st.session_state:
                st.session_state.threshold = 3.0
            if 'contamination' not in st.session_state:
                st.session_state.contamination = 0.1
            
            # Use form to prevent reruns
            with st.form("outlier_detection_form"):
                col1, col2, col3 = st.columns([1, 1, 1])
                
                with col1:
                    detection_method = st.selectbox(
                        "Detection Method",
                        ["Z-Score", "IQR", "Isolation Forest"],
                        index=["Z-Score", "IQR", "Isolation Forest"].index(st.session_state.detection_method),
                        help="Z-Score: Statistical outliers (>3σ), IQR: Values outside 1.5×IQR, Isolation Forest: ML-based anomaly detection"
                    )
                
                with col2:
                    if detection_method == "Z-Score":
                        threshold = st.slider("Z-Score Threshold", 2.0, 5.0, st.session_state.threshold, 0.1)
                    elif detection_method == "Isolation Forest":
                        contamination = st.slider("Contamination Rate", 0.01, 0.3, st.session_state.contamination, 0.01)
                
                with col3:
                    calculation_mode = st.radio(
                        "Calculation Mode",
                        ["Per Pollutant", "Multivariate"],
                        index=["Per Pollutant", "Multivariate"].index(st.session_state.calculation_mode),
                        help="Per Pollutant: Analyze each pollutant separately. Multivariate: Analyze all pollutants together (Isolation Forest only)."
                    )
                
                # Submit button
                submitted = st.form_submit_button("Update Outlier Detection")
                
                # Update session state when form is submitted
                if submitted:
                    st.session_state.detection_method = detection_method
                    st.session_state.calculation_mode = calculation_mode
                    if detection_method == "Z-Score":
                        st.session_state.threshold = threshold
                    elif detection_method == "Isolation Forest":
                        st.session_state.contamination = contamination
                    st.rerun()
            
            # Use session state values for detection
            detection_method = st.session_state.detection_method
            calculation_mode = st.session_state.calculation_mode
            threshold = st.session_state.threshold
            contamination = st.session_state.contamination
            
            # Detect outliers
            pollutant_cols = ['co_gt', 'nox_gt', 'no2_gt', 'c6h6_gt']
            available_cols = [col for col in pollutant_cols if col in df_filtered.columns]
            
            if len(available_cols) >= 1:
                if calculation_mode == "Per Pollutant":
                    # Analyze each pollutant separately
                    if detection_method == "Z-Score":
                        outliers_df = detect_outliers_zscore(df_filtered, available_cols, threshold)
                    elif detection_method == "IQR":
                        outliers_df = detect_outliers_iqr(df_filtered, available_cols)
                    else:  # Isolation Forest
                        outliers_df = detect_outliers_isolation_forest(df_filtered, available_cols, contamination)
                else:  # Multivariate
                    if detection_method == "Isolation Forest":
                        outliers_df = detect_outliers_isolation_forest(df_filtered, available_cols, contamination)
                    else:
                        st.warning("Multivariate mode is only available for Isolation Forest method.")
                        outliers_df = pd.DataFrame()
                
                # Display results
                if not outliers_df.empty:
                    st.success(f"Found {len(outliers_df)} outliers using {detection_method}")
                    
                    # Show debug info
                    with st.expander("Debug Information"):
                        st.write(f"**Data Info:**")
                        st.write(f"- Total records: {len(df_filtered)}")
                        st.write(f"- Available columns: {available_cols}")
                        st.write(f"- Data range: {df_filtered['datetime'].min()} to {df_filtered['datetime'].max()}")
                        
                        for col in available_cols:
                            if col in df_filtered.columns:
                                col_data = pd.to_numeric(df_filtered[col], errors='coerce')
                                valid_count = col_data.notna().sum()
                                st.write(f"- {col}: {valid_count} valid values, range: {col_data.min():.2f} to {col_data.max():.2f}")
                        
                        st.write(f"**Outlier Detection Results:**")
                        st.write(f"- Method: {detection_method}")
                        st.write(f"- Total outliers found: {len(outliers_df)}")
                        
                        # Show sample outliers for verification
                        if not outliers_df.empty:
                            st.write("**Sample Outliers:**")
                            sample_outliers = outliers_df.head(5)
                            for _, row in sample_outliers.iterrows():
                                st.write(f"- {row['column']}: value={row['value']:.2f}, timestamp={row['timestamp']}")
                                if detection_method == "Z-Score":
                                    st.write(f"  Z-score: {row['z_score']:.2f}")
                                elif detection_method == "IQR":
                                    st.write(f"  IQR score: {row['iqr_score']:.2f}")
                    
                    # Show outlier visualization
                    outlier_fig = create_outlier_visualization(df_filtered, outliers_df, detection_method)
                    if outlier_fig:
                        st.plotly_chart(outlier_fig, use_container_width=True)
                    
                    # Show outlier details table
                    st.subheader("Outlier Details")
                    st.dataframe(outliers_df, use_container_width=True)
                    
                    # Download button
                    csv = outliers_df.to_csv(index=False)
                    st.download_button(
                        label="Download Outliers CSV",
                        data=csv,
                        file_name=f"outliers_{detection_method.lower()}_{range_key.lower().replace(' ', '_')}.csv",
                        mime="text/csv"
                    )
                else:
                    st.info(f"No outliers detected using {detection_method}")
                    
                    # Show debug info when no outliers found
                    with st.expander("Debug Information (No Outliers Found)"):
                        st.write(f"**Data Info:**")
                        st.write(f"- Total records: {len(df_filtered)}")
                        st.write(f"- Available columns: {available_cols}")
                        
                        for col in available_cols:
                            if col in df_filtered.columns:
                                col_data = pd.to_numeric(df_filtered[col], errors='coerce')
                                valid_count = col_data.notna().sum()
                                if valid_count > 0:
                                    mean_val = col_data.mean()
                                    std_val = col_data.std()
                                    st.write(f"- {col}: {valid_count} valid values, mean: {mean_val:.2f}, std: {std_val:.2f}")
                                    
                                    if detection_method == "Z-Score":
                                        max_z = np.abs((col_data - mean_val) / std_val).max()
                                        st.write(f"  Max Z-score: {max_z:.2f} (threshold: {threshold})")
                                    elif detection_method == "IQR":
                                        Q1 = col_data.quantile(0.25)
                                        Q3 = col_data.quantile(0.75)
                                        IQR = Q3 - Q1
                                        st.write(f"  IQR: {IQR:.2f}, bounds: [{Q1-1.5*IQR:.2f}, {Q3+1.5*IQR:.2f}]")
            else:
                st.warning("Insufficient pollutant data for outlier detection")
    
    # Footer
    st.markdown("---")
    st.markdown(
        "**Dashboard Status**: " + 
        ("🟢 Active" if summary_stats['file_exists'] else "🔴 Inactive") +
        f" | **Last Update**: {summary_stats['last_update'] or 'Never'}"
    )
    
    # Auto-refresh logic - only rerun if auto-refresh is enabled and enough time has passed
    if auto_refresh:
        current_time = time.time()
        if current_time - st.session_state.last_refresh >= refresh_interval:
            st.session_state.last_refresh = current_time
            st.rerun()
        else:
            # Use placeholder to prevent immediate rerun
            remaining_time = refresh_interval - (current_time - st.session_state.last_refresh)
            st.sidebar.caption(f"Next refresh in {remaining_time:.1f}s")

if __name__ == "__main__":
    main()
