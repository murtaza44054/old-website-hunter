import streamlit as st
import pandas as pd
from hunter.sources import find_businesses
from hunter.audit import audit_website
from hunter.export import to_csv_bytes
from hunter.review import filter_leads


@st.cache_data(ttl=60 * 60, show_spinner=False)
def _cached_find_businesses(country, city, category, limit):
    return find_businesses(country, city, category, limit)


@st.cache_data(ttl=24 * 60 * 60, show_spinner=False)
def _cached_audit_website(url):
    return audit_website(url)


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
    st.caption("Discovery results are cached for 1 hour; website audits for 24 hours.")

if "leads" not in st.session_state:
    st.session_state.leads = pd.DataFrame()

col1, col2, col3 = st.columns([1, 1, 3])
with col1:
    run = st.button("Find businesses", type="primary", use_container_width=True)
with col2:
    refresh = st.button("Refresh sources", use_container_width=True,
                        help="Clear cached discovery and audit results, then search again.")
with col3:
    st.info("Tip: search one city and one niche at a time. Then review the website age evidence before contacting anyone.")

if run or refresh:
    if refresh:
        _cached_find_businesses.clear()
        _cached_audit_website.clear()
    with st.spinner("Searching OpenStreetMap and checking listed websites..."):
        try:
            found = _cached_find_businesses(country, city, category, limit)
            rows = []
            progress = st.progress(0)
            for i, business in enumerate(found):
                website = business.get("website", "")
                audit = _cached_audit_website(website) if website else audit_website("")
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

    st.subheader("Filter leads")
    website_filter, https_filter, viewport_filter, archive_filter = st.columns(4)
    website_presence = website_filter.selectbox("Website listing", ["Any", "Listed", "Not listed"])
    https_status = https_filter.selectbox("HTTPS connection", ["Any", "HTTPS", "HTTP", "Unavailable", "Not checked"])
    mobile_viewport = viewport_filter.selectbox("Mobile viewport meta", ["Any", "Present", "Missing", "Not checked"])
    archive_history = archive_filter.selectbox("Wayback history", ["Any", "Found", "No data"])
    filtered_df = filter_leads(
        df,
        website_presence=website_presence,
        https_status=https_status,
        mobile_viewport=mobile_viewport,
        archive_history=archive_history,
    )
    st.caption(f"Showing {len(filtered_df)} of {len(df)} businesses. Review signals describe observed page evidence; they are not a quality or age score.")

    show_cols = [c for c in [
        "business_name", "city", "category", "website", "homepage_check_status", "https_status",
        "mobile_viewport_status", "page_title_status", "emails",
        "domain_created", "rdap_status", "first_archive_year", "latest_archive_year", "wayback_status",
        "archive_snapshot_count", "age_signal", "evidence_notes", "phone", "address"
    ] if c in df.columns]
    if filtered_df.empty:
        st.info("No businesses match these filters. Try changing one or more options.")
    else:
        st.dataframe(filtered_df[show_cols], use_container_width=True, hide_index=True)
        st.download_button("Download filtered leads as CSV", data=to_csv_bytes(filtered_df),
                           file_name="old_website_leads.csv", mime="text/csv")
        st.subheader("Review a lead")
        selected_index = st.selectbox(
            "Choose a business",
            range(len(filtered_df)),
            format_func=lambda i: (
                f"{filtered_df.iloc[i].get('business_name', 'Business')} — "
                f"{filtered_df.iloc[i].get('website') or 'No website'}"
            ),
        )
        lead = filtered_df.iloc[selected_index].to_dict()
        st.markdown(f"**Website:** {lead.get('website') or 'Not listed'}")
        st.markdown(f"**Email(s):** {lead.get('emails') or 'Not found'}")
        st.markdown(f"**Archive age signal:** {lead.get('age_signal', 'Not checked')}")
        if lead.get("wayback_url"):
            st.link_button("Open Wayback history", lead["wayback_url"])
        if lead.get("website"):
            st.link_button("Open business website", lead["website"])

        st.markdown("#### Website review signals")
        homepage_check_status = lead.get("homepage_check_status", "Not checked")
        first_archive = lead.get("first_archive_year")
        latest_archive = lead.get("latest_archive_year")
        archive_span = (
            f"{first_archive}–{latest_archive}"
            if pd.notna(first_archive)
            else lead.get("wayback_status", "No data")
        )
        review_rows = [
            {"Check": "HTTP response", "Result": homepage_check_status,
             "Meaning": "Response code returned by the homepage request."},
            {"Check": "HTTPS connection", "Result": lead.get("https_status", "Not checked"),
             "Meaning": "Whether the final homepage request used HTTPS."},
            {"Check": "Mobile viewport meta", "Result": lead.get("mobile_viewport_status", "Not checked"),
             "Meaning": "Presence of a viewport meta tag; this does not prove the page is mobile-friendly."},
            {"Check": "Page title", "Result": lead.get("page_title_status", "Not checked"),
             "Meaning": "Whether a non-empty title was found in the homepage HTML."},
            {"Check": "Wayback archive years", "Result": archive_span,
             "Meaning": "Archive snapshots are clues about site history, not proof of when the current design was created."},
            {"Check": "Domain registration date", "Result": lead.get("domain_created") or lead.get("rdap_status", "Not reported"),
             "Meaning": "RDAP domain data is not the age of the website."},
        ]
        st.dataframe(pd.DataFrame(review_rows), use_container_width=True, hide_index=True)
        st.caption(lead.get("evidence_notes", "No additional evidence"))
else:
    st.subheader("How it works")
    st.markdown("""
    1. Choose a country, city and business type.
    2. Click **Find businesses** to search public OpenStreetMap listings.
    3. The app checks listed websites for public email addresses, domain registration data and Wayback Machine snapshots.
    4. Review the evidence and export your shortlist to CSV.

    **Important:** review signals are observations, not a quality score. A missing viewport tag does not prove a site is unusable, and old domain or archive dates do not prove that the current site is old. Inspect the current site and archived pages manually.
    """)

st.divider()
st.caption("Use contact details responsibly. Follow applicable UK GDPR / PECR, US CAN-SPAM, and local marketing rules. Do not send bulk unsolicited messages.")
