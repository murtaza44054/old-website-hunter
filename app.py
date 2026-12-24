import streamlit as st
import pandas as pd
from hunter.sources import find_businesses
from hunter.audit import audit_website
from hunter.export import to_csv_bytes

st.set_page_config(page_title="Old Website Hunter", page_icon="🔎", layout="wide")
st.title("🔎 Old Website Hunter")
st.caption("Find local businesses in the UK and USA, inspect website history, and collect publicly listed contact details.")

with st.sidebar:
    st.header("Search settings")
    country = st.selectbox("Country", ["United Kingdom", "United States"])
    city = st.text_input("City / area", "London" if country == "United Kingdom" else "New York")
    category = st.selectbox("Business category", [
        "Plumber", "Roofing contractor", "Electrician", "Builder / construction",
        "Landscaping", "Cleaning service", "Auto repair", "Restaurant",
        "Dentist", "Hair salon", "Hotel", "General local business"
    ])
    limit = st.slider("Maximum businesses", 10, 100, 30, 5)
    st.caption("Discovery uses OpenStreetMap's public Overpass service. Coverage varies by area.")

if "leads" not in st.session_state:
    st.session_state.leads = pd.DataFrame()

col1, col2 = st.columns([1, 3])
with col1:
    run = st.button("Find businesses", type="primary", use_container_width=True)
with col2:
    st.info("Tip: search one city and one niche at a time. Then review the website age evidence before contacting anyone.")

if run:
    with st.spinner("Searching OpenStreetMap and checking listed websites..."):
        try:
            found = find_businesses(country, city, category, limit)
            rows = []
            progress = st.progress(0)
            for i, business in enumerate(found):
                website = business.get("website", "")
                audit = audit_website(website) if website else {}
                rows.append({**business, **audit})
                progress.progress((i + 1) / max(len(found), 1))
            st.session_state.leads = pd.DataFrame(rows)
        except Exception as e:
            st.error(f"Search failed: {e}")
            st.caption("Try another city, reduce the result limit, or retry later if the public Overpass service is busy.")

df = st.session_state.leads
if not df.empty:
    st.subheader("Lead results")
    a, b, c, d = st.columns(4)
    a.metric("Businesses found", len(df))
    b.metric("Have website", int(df.get("website", pd.Series(dtype=str)).fillna("").astype(bool).sum()))
    c.metric("Public emails found", int(df.get("emails", pd.Series(dtype=str)).fillna("").astype(bool).sum()))
    d.metric("History evidence", int(df.get("first_archive_year", pd.Series(dtype=float)).notna().sum()))
    st.caption("Website age is not the same as last update. The archive year is the earliest snapshot found by the Wayback Machine, not proof that the site was unchanged since then.")
    show_cols = [c for c in [
        "business_name", "city", "category", "website", "emails",
        "domain_created", "first_archive_year", "latest_archive_year",
        "archive_snapshot_count", "age_signal", "evidence_notes", "phone", "address"
    ] if c in df.columns]
    st.dataframe(df[show_cols], use_container_width=True, hide_index=True)
    st.download_button("Download leads as CSV", data=to_csv_bytes(df),
                       file_name="old_website_leads.csv", mime="text/csv")
    st.subheader("Review a lead")
    options = df.apply(lambda r: f"{r.get('business_name','Business')} — {r.get('website','No website')}", axis=1).tolist()
    selected = st.selectbox("Choose a business", options)
    idx = options.index(selected)
    lead = df.iloc[idx].to_dict()
    st.markdown(f"**Website:** {lead.get('website') or 'Not listed'}")
    st.markdown(f"**Email(s):** {lead.get('emails') or 'Not found'}")
    st.markdown(f"**Age signal:** {lead.get('age_signal', 'Not checked')}")
    st.markdown(f"**Evidence:** {lead.get('evidence_notes', 'No additional evidence')}")
    if lead.get("wayback_url"):
        st.link_button("Open Wayback history", lead["wayback_url"])
    if lead.get("website"):
        st.link_button("Open business website", lead["website"])
else:
    st.subheader("How it works")
    st.markdown("""
    1. Choose a country, city and business type.
    2. Click **Find businesses** to search public OpenStreetMap listings.
    3. The app checks listed websites for public email addresses, domain registration data and Wayback Machine snapshots.
    4. Review the evidence and export your shortlist to CSV.

    **Important:** this tool does not claim that a website has not been updated merely because its domain is old or an archive snapshot exists. Always inspect the archived pages and current site manually.
    """)

st.divider()
st.caption("Use contact details responsibly. Follow applicable UK GDPR / PECR, US CAN-SPAM, and local marketing rules. Do not send bulk unsolicited messages.")
