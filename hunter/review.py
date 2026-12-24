import pandas as pd


def filter_leads(
    leads,
    website_presence="Any",
    https_status="Any",
    mobile_viewport="Any",
    archive_history="Any",
):
    filtered = leads.copy()

    if website_presence != "Any":
        websites = filtered.get("website", pd.Series("", index=filtered.index))
        has_website = websites.fillna("").astype(str).str.strip().ne("")
        if website_presence == "Listed":
            filtered = filtered.loc[has_website]
        elif website_presence == "Not listed":
            filtered = filtered.loc[~has_website]

    for column, selected in (
        ("https_status", https_status),
        ("mobile_viewport_status", mobile_viewport),
    ):
        if selected != "Any":
            values = filtered.get(column, pd.Series("Not checked", index=filtered.index))
            filtered = filtered.loc[values.fillna("Not checked").eq(selected)]

    if archive_history != "Any":
        archive_years = filtered.get("first_archive_year", pd.Series(None, index=filtered.index))
        has_history = pd.to_numeric(archive_years, errors="coerce").notna()
        if archive_history == "Found":
            filtered = filtered.loc[has_history]
        elif archive_history == "No data":
            filtered = filtered.loc[~has_history]

    return filtered
