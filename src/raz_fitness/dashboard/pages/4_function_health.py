"""Function Health biomarkers — values with reference range bounds."""

import plotly.graph_objects as go
import streamlit as st

from raz_fitness.dashboard.queries import get_biomarker_categories, get_biomarkers

st.header("Function Health")

biomarkers = get_biomarkers()

if biomarkers.empty:
    st.info(
        "No biomarker data yet. Import Function Health results via MCP server "
        "or place a JSON file at `data/function_health_latest.json`."
    )
else:
    # Summary
    total_markers = biomarkers["biomarker_name"].nunique()
    total_tests = biomarkers["test_date"].nunique()
    out_of_range = biomarkers[biomarkers["status"].isin(["out_of_range", "abnormal"])]
    out_count = out_of_range["biomarker_name"].nunique() if not out_of_range.empty else 0

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Biomarkers Tracked", total_markers)
    with col2:
        st.metric("Test Dates", total_tests)
    with col3:
        st.metric("Out of Range", out_count, delta_color="inverse")

    # Category filter
    categories = get_biomarker_categories()
    selected_category = st.selectbox(
        "Filter by category",
        ["All"] + categories,
    )

    filtered = biomarkers
    if selected_category != "All":
        filtered = biomarkers[biomarkers["category"] == selected_category]

    # Status filter
    show_only_flagged = st.checkbox("Show only out-of-range biomarkers")
    if show_only_flagged:
        filtered = filtered[filtered["status"].isin(["out_of_range", "abnormal"])]

    # Biomarker selector for trend chart
    marker_names = sorted(filtered["biomarker_name"].unique())
    if marker_names:
        selected_markers = st.multiselect(
            "Select biomarkers to chart",
            marker_names,
            default=marker_names[:3] if len(marker_names) >= 3 else marker_names,
        )

        if selected_markers:
            st.subheader("Biomarker Trends")
            for marker in selected_markers:
                mask = filtered["biomarker_name"] == marker
                marker_data = filtered[mask].sort_values("test_date")
                if marker_data.empty:
                    continue

                unit = marker_data["unit"].iloc[0] or ""
                ref_low = marker_data["reference_range_low"].iloc[0]
                ref_high = marker_data["reference_range_high"].iloc[0]

                fig = go.Figure()

                # Reference range band
                if ref_low is not None and ref_high is not None:
                    fig.add_hrect(
                        y0=ref_low, y1=ref_high,
                        fillcolor="#2ecc71", opacity=0.15,
                        line_width=0,
                        annotation_text="Normal Range",
                        annotation_position="top left",
                    )
                    fig.add_hline(y=ref_low, line_dash="dash", line_color="#2ecc71",
                                  opacity=0.5)
                    fig.add_hline(y=ref_high, line_dash="dash", line_color="#2ecc71",
                                  opacity=0.5)

                # Color points by status
                colors = marker_data["status"].apply(
                    lambda s: "#e74c3c" if s in ("out_of_range", "abnormal")
                    else "#2ecc71" if s in ("optimal", "normal")
                    else "#f39c12"
                )

                fig.add_trace(go.Scatter(
                    x=marker_data["test_date"],
                    y=marker_data["value"],
                    mode="lines+markers",
                    name=marker,
                    marker={"color": colors, "size": 10},
                    line={"color": "#3498db"},
                    hovertemplate=f"%{{y:.1f}} {unit}<extra></extra>",
                ))

                fig.update_layout(
                    title=f"{marker} ({unit})",
                    yaxis_title=unit,
                    showlegend=False,
                    height=300,
                )
                st.plotly_chart(fig, use_container_width=True)

    # Full data table
    st.subheader("All Biomarker Results")
    display = filtered[["test_date", "biomarker_name", "value", "unit",
                         "reference_range_low", "reference_range_high",
                         "status", "category"]].copy()
    display.columns = ["Test Date", "Biomarker", "Value", "Unit",
                        "Ref Low", "Ref High", "Status", "Category"]

    # Highlight out-of-range rows
    st.dataframe(display, use_container_width=True, hide_index=True)
