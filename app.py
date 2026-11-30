# ---------- 1. IMPORTS ----------
from pathlib import Path              # builds file paths that work on any computer
import numpy as np                    # fast array maths (used to build engagement profiles)
import pandas as pd                   # handles the data table (a DataFrame)
import plotly.express as px           # interactive charts
import streamlit as st                # builds the web app (tabs, sliders, layout)

# ---------- 2. PAGE SETUP ----------
# Must be the FIRST Streamlit command. "wide" uses the full screen width.
st.set_page_config(page_title="Engagement & Retention Analytics", page_icon="🤝", layout="wide")
st.title("🤝 Customer Engagement & Product Utilization Analytics")
st.caption("Retention strategy through behaviour and relationship strength | France, Spain, Germany")

# ---------- 3. CONSTANTS ----------
REQUIRED_COLS = [
    "CustomerId", "CreditScore", "Geography", "Gender", "Age", "Tenure",
    "Balance", "NumOfProducts", "HasCrCard", "IsActiveMember",
    "EstimatedSalary", "Exited",
]

MULTI_PRODUCT_MIN = 2   # holding this many products or more = "multi-product"

# The four engagement profiles, in the order they are shown everywhere.
PROFILE_ORDER = ["Active engaged", "Active but low-product",
                 "Inactive disengaged", "Inactive high-balance"]
PROFILE_COLORS = {"Active engaged": "#2ca02c", "Active but low-product": "#ff7f0e",
                  "Inactive disengaged": "#d62728", "Inactive high-balance": "#7f1d1d"}
STATUS_COLORS = {"Churned": "#d62728", "Retained": "#1f77b4"}
TIER_ORDER = ["Weak", "Moderate", "Strong"]
TIER_COLORS = {"Weak": "#d62728", "Moderate": "#ff7f0e", "Strong": "#2ca02c"}

# Relationship Strength Index (RSI): a 0-100 score built from four parts.
#   Activity ........ 45 points if the customer is an active member
#   Product depth ... 35 points for 2 products, 15 for 1 product, 5 for 3-4 products
#   Credit card ..... 10 points if the customer holds the bank's card
#   Tenure .......... up to 10 points (10 years or more = full marks)
# 3-4 products score lowest because this dataset shows 83-100% churn there.
RSI_PARTS = pd.DataFrame({
    "Component": ["Activity", "Product depth", "Credit card", "Tenure"],
    "Max points": [45, 35, 10, 10],
    "How points are earned": [
        "45 if active member, else 0",
        "35 for 2 products, 15 for 1 product, 5 for 3-4 products",
        "10 if the customer holds a credit card",
        "Tenure / 10 years x 10 points (capped at 10)",
    ],
})

# ---------- 4. HELPER FUNCTIONS ----------

@st.cache_data   # remembers the result so the CSV isn't re-read on every click
def load_data(source):
    """Read the CSV file (or the uploaded file) into a DataFrame."""
    return pd.read_csv(source)


def run_validation(df):
    """Step 1: validate fields. Returns {check name: True/False}."""
    return {
        "No missing values in required columns": df[REQUIRED_COLS].isna().sum().sum() == 0,
        "Exited contains only 0 or 1": df["Exited"].isin([0, 1]).all(),
        "HasCrCard contains only 0 or 1": df["HasCrCard"].isin([0, 1]).all(),
        "IsActiveMember contains only 0 or 1": df["IsActiveMember"].isin([0, 1]).all(),
        "CustomerId is unique (no duplicates)": df["CustomerId"].is_unique,
        "NumOfProducts is at least 1": (df["NumOfProducts"] >= 1).all(),
        "Balance is not negative": (df["Balance"] >= 0).all(),
        "EstimatedSalary is not negative": (df["EstimatedSalary"] >= 0).all(),
        "Age is plausible (18-100)": df["Age"].between(18, 100).all(),
        "CreditScore is plausible (300-900)": df["CreditScore"].between(300, 900).all(),
    }


def prepare(df, balance_threshold):
    """Step 2: clean the data, then create engagement profiles and the RSI score."""
    df = df.drop(columns=["Surname", "RowNumber"], errors="ignore").copy()

    # Readable labels (easier on charts than 0/1)
    df["Customer Status"] = df["Exited"].map({1: "Churned", 0: "Retained"})
    df["Activity Status"] = df["IsActiveMember"].map({1: "Active", 0: "Inactive"})
    df["Card Ownership"] = df["HasCrCard"].map({1: "Has card", 0: "No card"})

    # Engagement profile: every customer lands in exactly ONE of four groups.
    # np.select checks the conditions in order and uses the first one that is True.
    is_active = df["IsActiveMember"] == 1
    is_multi = df["NumOfProducts"] >= MULTI_PRODUCT_MIN
    is_rich = df["Balance"] >= balance_threshold
    profile = np.select(
        [~is_active & is_rich, ~is_active, is_active & ~is_multi],
        ["Inactive high-balance", "Inactive disengaged", "Active but low-product"],
        default="Active engaged",
    )
    df["Engagement Profile"] = pd.Categorical(profile, categories=PROFILE_ORDER, ordered=True)

    # Relationship Strength Index (see RSI_PARTS above for the rules)
    product_points = np.where(df["NumOfProducts"] == 1, 15,
                              np.where(df["NumOfProducts"] == 2, 35, 5))
    df["RSI"] = (df["IsActiveMember"] * 45
                 + product_points
                 + df["HasCrCard"] * 10
                 + df["Tenure"].clip(0, 10) / 10 * 10).round(1)
    # Tiers: Weak = below 40, Moderate = 40-69, Strong = 70 and above
    df["RSI Tier"] = pd.cut(df["RSI"], bins=[0, 40, 70, 100.01], right=False, labels=TIER_ORDER)
    df["RSI Band"] = pd.cut(df["RSI"], bins=[0, 20, 40, 60, 80, 100.01], right=False,
                            labels=["0-19", "20-39", "40-59", "60-79", "80-100"])
    return df


def churn_table(data, column):
    """Churn rate + size + contribution for each group in one column."""
    t = data.groupby(column, observed=True)["Exited"].agg(
        Customers="count", Churned="sum").reset_index()
    t[column] = t[column].astype(str)   # plain text labels for charts
    t["Churn Rate (%)"] = (t["Churned"] / t["Customers"] * 100).round(1)
    t["Share of Customers (%)"] = (t["Customers"] / t["Customers"].sum() * 100).round(1)
    total_churned = t["Churned"].sum()
    t["Share of Churners (%)"] = ((t["Churned"] / total_churned * 100).round(1)
                                  if total_churned > 0 else 0.0)
    return t


def churn_bar(data, column, title, overall_rate, colors=None):
    """Bar chart of churn rate per group, with a dashed overall-average line."""
    t = churn_table(data, column)
    fig = px.bar(t, x=column, y="Churn Rate (%)", text="Churn Rate (%)",
                 hover_data=["Customers", "Churned"], title=title,
                 color=column if colors else None, color_discrete_map=colors)
    fig.update_traces(texttemplate="%{text}%", textposition="outside")
    fig.add_hline(y=overall_rate * 100, line_dash="dash",
                  annotation_text="Overall average", annotation_position="top left")
    fig.update_layout(yaxis_range=[0, max(t["Churn Rate (%)"].max() * 1.35, 5)],
                      showlegend=False)
    return fig


def retention(data):
    """Share of customers who stayed (1 - churn rate). None if the group is empty."""
    return None if len(data) == 0 else 1 - data["Exited"].mean()


def safe_ratio(a, b):
    """a / b, or None if either is missing or b is zero (avoids divide-by-zero)."""
    return None if a is None or b in (None, 0) else a / b


def compute_kpis(d, balance_threshold):
    """The five KPIs. A KPI is None when the current filters leave nothing to compare."""
    active, inactive = d[d["IsActiveMember"] == 1], d[d["IsActiveMember"] == 0]
    single, multi = d[d["NumOfProducts"] == 1], d[d["NumOfProducts"] >= MULTI_PRODUCT_MIN]
    card, no_card = d[d["HasCrCard"] == 1], d[d["HasCrCard"] == 0]
    premium_off = d[(d["Balance"] >= balance_threshold) & (d["IsActiveMember"] == 0)]

    card_gap = None
    if retention(card) is not None and retention(no_card) is not None:
        card_gap = (retention(card) - retention(no_card)) * 100   # percentage points
    return {
        "err": safe_ratio(retention(active), retention(inactive)),
        "pdi": safe_ratio(retention(multi), retention(single)),
        "hbdr": None if len(premium_off) == 0 else premium_off["Exited"].mean() * 100,
        "card_gap": card_gap,
        "rsi": d["RSI"].mean(),
        "rsi_churned": d.loc[d["Exited"] == 1, "RSI"].mean(),
        "rsi_retained": d.loc[d["Exited"] == 0, "RSI"].mean(),
        "premium_off_n": len(premium_off),
    }


def fmt(value, template):
    """Format a KPI for display, or 'n/a' when it could not be calculated."""
    return "n/a" if value is None or pd.isna(value) else template.format(value)


def key_findings(data, overall_rate, balance_threshold, min_n=30):
    """Plain-English findings from the (filtered) data. Returns a list of text lines."""
    lines = [f"**{int(data['Exited'].sum()):,}** of **{len(data):,}** customers churned "
             f"(**{overall_rate * 100:.1f}%**)."]

    prof = churn_table(data, "Engagement Profile")
    prof = prof[prof["Customers"] >= min_n]
    if len(prof) >= 2:
        hi, lo = prof.loc[prof["Churn Rate (%)"].idxmax()], prof.loc[prof["Churn Rate (%)"].idxmin()]
        lines.append(f"**Engagement profile:** highest churn in **{hi['Engagement Profile']}** "
                     f"({hi['Churn Rate (%)']}%), lowest in **{lo['Engagement Profile']}** "
                     f"({lo['Churn Rate (%)']}%), a gap of "
                     f"{hi['Churn Rate (%)'] - lo['Churn Rate (%)']:.1f} points.")

    prod = churn_table(data, "NumOfProducts")
    prod = prod[prod["Customers"] >= min_n]
    if len(prod) >= 2:
        best = prod.loc[prod["Churn Rate (%)"].idxmin()]
        lines.append(f"**Product depth:** churn is lowest at **{best['NumOfProducts']} product(s)** "
                     f"({best['Churn Rate (%)']}%). More products is not always better: "
                     "check the 3-4 product groups, which are small and extreme.")

    off = data[(data["Balance"] >= balance_threshold) & (data["IsActiveMember"] == 0)]
    if len(off) > 0:
        lost = off.loc[off["Exited"] == 1, "Balance"].sum()
        lines.append(f"**Inactive high-balance customers** (balance ≥ €{balance_threshold:,.0f}): "
                     f"{len(off):,} customers, {off['Exited'].mean() * 100:.1f}% churned, "
                     f"taking **€{lost:,.0f}** in balances.")
    return lines


def findings_to_text(lines):
    """Turn the markdown-bold findings into a plain-text block for the TXT download."""
    return "\n".join("- " + line.replace("**", "") for line in lines)


# ---------- 5. SIDEBAR: LOAD DATA ----------
st.sidebar.header("📂 Data")
uploaded_file = st.sidebar.file_uploader("Upload churn CSV (optional)", type="csv")
# Look for the CSV in the same folder as this file, wherever the app is launched from.
source = uploaded_file if uploaded_file is not None else str(Path(__file__).parent / "European_Bank.csv")

try:
    raw_df = load_data(source)
except FileNotFoundError:
    st.error("European_Bank.csv not found. Put it in the same folder as app.py, or upload it in the sidebar.")
    st.stop()

missing = [c for c in REQUIRED_COLS if c not in raw_df.columns]
if missing:
    st.error(f"Dataset is missing these columns: {missing}")
    st.stop()

with st.sidebar.expander("✅ Data validation", expanded=False):
    for name, passed in run_validation(raw_df).items():
        st.write(("✅ " if passed else "❌ ") + name)

# ---------- 6. SIDEBAR: THRESHOLDS ----------
st.sidebar.header("💎 Thresholds")
balance_threshold = st.sidebar.slider("High-balance threshold (€)", 50_000, 250_000, 100_000, 10_000,
                                      help="Used for the 'Inactive high-balance' profile and the premium-customer detector.")
salary_threshold = st.sidebar.slider("Salary threshold (€)", 20_000, 180_000, 100_000, 10_000,
                                     help="Used to compare balance against salary in the detector tab.")

df = prepare(raw_df, balance_threshold)   # clean data + engagement profiles + RSI

# ---------- 7. SIDEBAR: ENGAGEMENT FILTERS ----------
st.sidebar.header("🎛️ Engagement filters")
sel_profile = st.sidebar.multiselect("Engagement profile", PROFILE_ORDER, default=PROFILE_ORDER)
sel_activity = st.sidebar.multiselect("Activity status", ["Active", "Inactive"], default=["Active", "Inactive"])
sel_card = st.sidebar.multiselect("Credit card", ["Has card", "No card"], default=["Has card", "No card"])
prod_min, prod_max = st.sidebar.slider("Number of products", 1, 4, (1, 4))

# Keep only rows that match ALL filters (& means AND)
filtered = df[
    df["Engagement Profile"].isin(sel_profile)
    & df["Activity Status"].isin(sel_activity)
    & df["Card Ownership"].isin(sel_card)
    & df["NumOfProducts"].between(prod_min, prod_max)
]

# Safety: if filters remove everyone, warn and stop (prevents "nan%" errors)
if filtered.empty:
    st.warning("No customers match the selected filters. Widen your selection.")
    st.stop()

# ---------- 8. KPI CALCULATIONS ----------
overall_rate = filtered["Exited"].mean()
kpi = compute_kpis(filtered, balance_threshold)
findings = key_findings(filtered, overall_rate, balance_threshold)

# ---------- 9. SIDEBAR: DOWNLOADS ----------
with st.sidebar.expander("⬇️ Downloads", expanded=False):
    st.download_button("Filtered data (CSV)", filtered.to_csv(index=False),
                       file_name="filtered_customers.csv")
    st.download_button("Key findings (TXT)", findings_to_text(findings),
                       file_name="key_findings.txt")

# ---------- 10. KPI CARDS ----------
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Engagement Retention Ratio", fmt(kpi["err"], "{:.2f}x"),
          help="Retention rate of active members ÷ retention rate of inactive members. "
               "Above 1.00 means active members are more likely to stay.")
c2.metric("Product Depth Index", fmt(kpi["pdi"], "{:.2f}x"),
          help=f"Retention rate of customers with {MULTI_PRODUCT_MIN}+ products ÷ retention rate of "
               "single-product customers. Above 1.00 means product depth builds loyalty.")
c3.metric("High-Balance Disengagement Rate", fmt(kpi["hbdr"], "{:.1f}%"),
          help="Churn rate among inactive customers whose balance is at or above the high-balance threshold.")
c4.metric("Credit Card Stickiness Score", fmt(kpi["card_gap"], "{:+.1f} pts"),
          help="Retention rate of card holders minus non-holders, in percentage points. "
               "Near 0 means owning a card does not make customers stay.")
c5.metric("Relationship Strength Index", fmt(kpi["rsi"], "{:.0f} / 100"),
          help="Average RSI of the filtered customers: activity, product depth, card and tenure combined. "
               "See the Retention Strength tab for the formula.")

# ---------- 11. TABS ----------
tab1, tab2, tab3, tab4 = st.tabs([
    "1 · Engagement vs Churn", "2 · Product Utilization",
    "3 · High-Value Disengaged Detector", "4 · Retention Strength",
])

# ===== TAB 1: ENGAGEMENT VS CHURN =====
with tab1:
    left, right = st.columns([3, 2])
    with left:
        st.plotly_chart(churn_bar(filtered, "Engagement Profile", "Churn rate by engagement profile",
                                  overall_rate, PROFILE_COLORS), width="stretch")
    with right:
        st.plotly_chart(churn_bar(filtered, "Activity Status", "Active vs inactive churn",
                                  overall_rate), width="stretch")

    st.subheader("Profile summary")
    st.dataframe(churn_table(filtered, "Engagement Profile"), hide_index=True, width="stretch")
    st.caption("Profiles: **Active engaged** = active with 2+ products. **Active but low-product** = active "
               "with 1 product. **Inactive disengaged** = inactive, below the balance threshold. "
               "**Inactive high-balance** = inactive, at or above the balance threshold. "
               "If 'Share of Churners' is above 'Share of Customers', the profile over-contributes to churn.")

    st.markdown("---")
    st.subheader("🔑 Key findings")
    for line in findings:
        st.markdown("- " + line)
    st.caption("Auto-generated from the current filters. These show patterns, not proven causes.")

# ===== TAB 2: PRODUCT UTILIZATION =====
with tab2:
    m1, m2, m3 = st.columns(3)
    single = filtered[filtered["NumOfProducts"] == 1]
    multi = filtered[filtered["NumOfProducts"] >= MULTI_PRODUCT_MIN]
    m1.metric("Single-product churn", fmt(None if single.empty else single["Exited"].mean() * 100, "{:.1f}%"),
              f"{len(single):,} customers", delta_color="off")
    m2.metric(f"{MULTI_PRODUCT_MIN}+ product churn", fmt(None if multi.empty else multi["Exited"].mean() * 100, "{:.1f}%"),
              f"{len(multi):,} customers", delta_color="off")
    m3.metric("Product Depth Index", fmt(kpi["pdi"], "{:.2f}x"))

    left, right = st.columns(2)
    with left:
        st.plotly_chart(churn_bar(filtered, "NumOfProducts", "Churn rate by number of products",
                                  overall_rate), width="stretch")
    with right:
        by_prod_act = filtered.groupby(["NumOfProducts", "Activity Status"]).agg(
            Customers=("Exited", "count"), Churned=("Exited", "sum")).reset_index()
        by_prod_act["Churn Rate (%)"] = (by_prod_act["Churned"] / by_prod_act["Customers"] * 100).round(1)
        by_prod_act["NumOfProducts"] = by_prod_act["NumOfProducts"].astype(str)
        fig = px.bar(by_prod_act, x="NumOfProducts", y="Churn Rate (%)", color="Activity Status",
                     barmode="group", text="Churn Rate (%)", hover_data=["Customers", "Churned"],
                     title="Churn by products and activity",
                     color_discrete_map={"Active": "#1f77b4", "Inactive": "#d62728"})
        fig.update_traces(texttemplate="%{text}%", textposition="outside")
        fig.update_layout(yaxis_range=[0, 120])
        st.plotly_chart(fig, width="stretch")

    # Product mix: products x credit card ownership
    mix = filtered.pivot_table(index="NumOfProducts", columns="Card Ownership", values="Exited",
                               aggfunc="mean", observed=True) * 100
    mix.index = mix.index.astype(str)
    st.plotly_chart(px.imshow(mix.round(1), text_auto=".1f", aspect="auto", color_continuous_scale="Reds",
                              title="Churn % — number of products × credit card ownership",
                              labels={"color": "Churn %", "y": "NumOfProducts"}), width="stretch")

    st.subheader("Numbers behind the charts")
    st.dataframe(churn_table(filtered, "NumOfProducts"), hide_index=True, width="stretch")
    st.warning("Customers with 3-4 products are few (266 and 60 in the full dataset) and churn at 83% and 100%. "
               "Check this against source data before building a campaign on it: it may be a process "
               "artefact such as products added just before an account closure.")

# ===== TAB 3: HIGH-VALUE DISENGAGED DETECTOR =====
with tab3:
    premium = filtered[filtered["Balance"] >= balance_threshold]
    prem_off = premium[premium["IsActiveMember"] == 0]
    st.write(f"Premium = balance of **€{balance_threshold:,.0f}** or more. "
             f"Salary threshold = **€{salary_threshold:,.0f}** (both set in the sidebar).")

    if premium.empty:
        st.info("No premium customers in the current selection. Lower the threshold or widen the filters.")
    else:
        at_risk = prem_off[prem_off["Exited"] == 0]      # still with the bank, but disengaged
        lost = prem_off[prem_off["Exited"] == 1]         # already gone
        d1, d2, d3, d4 = st.columns(4)
        d1.metric("Premium customers", f"{len(premium):,}")
        d2.metric("Premium & inactive", f"{len(prem_off):,}",
                  f"{len(prem_off) / len(premium) * 100:.1f}% of premium", delta_color="off")
        d3.metric("Balance at risk (still retained)", f"€{at_risk['Balance'].sum():,.0f}",
                  f"{len(at_risk):,} customers", delta_color="off")
        d4.metric("Balance already lost", f"€{lost['Balance'].sum():,.0f}",
                  f"{len(lost):,} churned", delta_color="off")

        left, right = st.columns(2)
        with left:
            fig = px.scatter(premium, x="EstimatedSalary", y="Balance", color="Engagement Profile",
                             color_discrete_map=PROFILE_COLORS, opacity=0.6,
                             symbol="Customer Status",
                             hover_data=["CustomerId", "Age", "Geography", "NumOfProducts"],
                             title="Premium customers: salary vs balance")
            fig.add_vline(x=salary_threshold, line_dash="dot")
            st.plotly_chart(fig, width="stretch")
        with right:
            # Salary-balance mismatch: balance tier x salary tier
            tiers = filtered.assign(
                **{"Balance tier": np.where(filtered["Balance"] >= balance_threshold, "High balance", "Below threshold"),
                   "Salary tier": np.where(filtered["EstimatedSalary"] >= salary_threshold, "High salary", "Below threshold")})
            grid = tiers.pivot_table(index="Balance tier", columns="Salary tier", values="Exited",
                                     aggfunc="mean") * 100
            st.plotly_chart(px.imshow(grid.round(1), text_auto=".1f", aspect="auto",
                                      color_continuous_scale="Reds",
                                      title="Churn % — balance tier × salary tier",
                                      labels={"color": "Churn %"}), width="stretch")
            st.caption("A balance that is large compared with salary ('mismatch') is a possible sign of "
                       "money held elsewhere. If the cells are similar, salary does not change churn risk.")

        st.subheader("Priority list: premium, inactive, still with the bank")
        target = at_risk[["CustomerId", "Geography", "Gender", "Age", "Balance", "EstimatedSalary",
                          "NumOfProducts", "Tenure", "RSI"]].sort_values("Balance", ascending=False)
        st.dataframe(target, hide_index=True, width="stretch")
        st.download_button("Download this list (CSV)", target.to_csv(index=False),
                           file_name="premium_disengaged_customers.csv")
        st.caption("These customers have not left yet. Start outreach at the top (largest balance).")

# ===== TAB 4: RETENTION STRENGTH =====
with tab4:
    st.subheader("Relationship Strength Index (RSI)")
    st.dataframe(RSI_PARTS, hide_index=True, width="stretch")
    st.caption("Tiers: Weak = below 40, Moderate = 40-69, Strong = 70 and above. "
               "Weights are a design choice, not a fitted model. Use the churn gradient below to judge them.")

    left, right = st.columns(2)
    with left:
        st.plotly_chart(churn_bar(filtered, "RSI Tier", "Churn rate by RSI tier",
                                  overall_rate, TIER_COLORS), width="stretch")
    with right:
        st.plotly_chart(churn_bar(filtered, "RSI Band", "Churn rate by RSI band",
                                  overall_rate), width="stretch")

    st.caption("The tiers fall steadily (Weak > Moderate > Strong). The bands are not perfectly smooth: "
               "inactive customers with 2 products score 40-59 yet churn less than active single-product "
               "customers who score 60-79. This shows product depth matters at least as much as activity.")

    # Churn stability: does the same pattern hold in every country?
    stab = filtered.groupby(["Geography", "RSI Tier"], observed=True).agg(
        Customers=("Exited", "count"), Churned=("Exited", "sum")).reset_index()
    stab["Churn Rate (%)"] = (stab["Churned"] / stab["Customers"] * 100).round(1)
    fig = px.bar(stab, x="Geography", y="Churn Rate (%)", color="RSI Tier", barmode="group",
                 text="Churn Rate (%)", hover_data=["Customers", "Churned"], color_discrete_map=TIER_COLORS,
                 category_orders={"RSI Tier": TIER_ORDER}, title="Churn stability: RSI tier within each country")
    fig.update_traces(texttemplate="%{text}%", textposition="outside")
    st.plotly_chart(fig, width="stretch")

    st.markdown("---")
    st.subheader("Engagement threshold finder")
    threshold = st.slider("RSI threshold", 10, 100, 70, 5,
                          help="Customers at or above this score are treated as 'sticky'.")
    sticky = filtered[filtered["RSI"] >= threshold]
    others = filtered[filtered["RSI"] < threshold]
    t1, t2, t3 = st.columns(3)
    t1.metric(f"Churn at RSI ≥ {threshold}", fmt(None if sticky.empty else sticky["Exited"].mean() * 100, "{:.1f}%"),
              f"{len(sticky):,} customers", delta_color="off")
    t2.metric(f"Churn at RSI < {threshold}", fmt(None if others.empty else others["Exited"].mean() * 100, "{:.1f}%"),
              f"{len(others):,} customers", delta_color="off")
    t3.metric("Churned vs retained avg RSI",
              f"{kpi['rsi_churned']:.0f} vs {kpi['rsi_retained']:.0f}" if not pd.isna(kpi["rsi_churned"])
              and not pd.isna(kpi["rsi_retained"]) else "n/a")

    if not sticky.empty and not others.empty:
        cols = ["Age", "CreditScore", "Balance", "EstimatedSalary", "Tenure", "NumOfProducts",
                "HasCrCard", "IsActiveMember"]
        profile = pd.DataFrame({f"Sticky (RSI ≥ {threshold})": sticky[cols].mean(),
                                f"Others (RSI < {threshold})": others[cols].mean()}).round(2)
        profile = profile.rename(index={"HasCrCard": "Share with credit card",
                                        "IsActiveMember": "Share active"})
        st.markdown("**Who the sticky customers are (averages):**")
        st.dataframe(profile, width="stretch")

    st.markdown("---")
    st.subheader("Credit card stickiness")
    card_tbl = filtered.groupby(["Card Ownership", "Activity Status"]).agg(
        Customers=("Exited", "count"), Churned=("Exited", "sum")).reset_index()
    card_tbl["Churn Rate (%)"] = (card_tbl["Churned"] / card_tbl["Customers"] * 100).round(1)
    st.dataframe(card_tbl, hide_index=True, width="stretch")
    st.caption("Compare card holders with non-holders inside the same activity status. "
               "If the rates are close, activity matters far more than card ownership.")
