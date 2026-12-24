# Old Website Hunter

A free, local web application for discovering businesses in the UK and USA from OpenStreetMap, auditing their listed websites, checking Wayback Machine archive history, looking up domain registration dates via RDAP, extracting publicly visible email addresses, and exporting leads to CSV.

## What it can and cannot establish

- **Wayback first archive year** means the earliest matching archived snapshot returned by the Internet Archive CDX API. It does not prove the website was unchanged since that year.
- **RDAP registration date** is the domain registration date when the registry provides it. Domain age is not website age.
- **Last updated date** cannot reliably be inferred from a copyright footer, domain age, or archive history. Inspect old and current snapshots manually.
- **Email extraction** only checks the homepage and a few common contact/about paths. It is not guaranteed to find the owner or a deliverable mailbox.
- OpenStreetMap coverage varies by location and category. A business missing from results may still exist.

## Website review signals

The results include the homepage response code, whether the final request used HTTPS, whether a viewport meta tag and non-empty page title were found, archive years, and the reported domain registration date. These are review clues, not a website quality score: a viewport tag does not prove a responsive design, and archive/domain dates do not establish when the current website was built. Result filters can narrow the list by website listing, HTTPS, viewport-tag presence, and Wayback history; CSV export follows the active filters.

Discovery results are cached for one hour and website audits for 24 hours to reduce repeated requests to public services. Use **Refresh sources** to clear those cached results and run the search again. RDAP and Wayback results distinguish unavailable services from responses that contain no data.

## Windows setup

1. Install Python 3.11 or 3.12 from https://www.python.org/downloads/windows/ and enable **Add Python to PATH**.
2. Extract this ZIP to a folder such as `C:\OldWebsiteHunter`.
3. Double-click `run_windows.bat`.
4. The first run creates `.venv`, installs dependencies, and starts Streamlit.
5. Open the local URL shown in the terminal, usually http://localhost:8501.

Manual setup in PowerShell:

```powershell
cd C:\OldWebsiteHunter
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m streamlit run app.py
```

If PowerShell blocks activation, use the batch file, or run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## How to use

1. Select United Kingdom or United States.
2. Enter a city or area, for example London, Manchester, Birmingham, New York, Houston, or Chicago.
3. Select one business category and a result limit.
4. Click **Find businesses**.
5. Review the website, email, domain registration date, Wayback years, and evidence notes.
6. Open the Wayback history link to compare snapshots manually.
7. Export the results to CSV.

## Data services used (no API key)

- OpenStreetMap Nominatim: geocoding
- OpenStreetMap Overpass API: business discovery
- Internet Archive CDX API: archive history
- RDAP public endpoint: domain registration events

These are public services, not guaranteed uptime or unlimited bulk data sources. Keep searches modest, avoid rapid repeated requests, and respect each service's usage policy.

## Responsible outreach

Use public business contact details responsibly. UK marketing is subject to UK GDPR and PECR; US commercial email is subject to CAN-SPAM. Identify yourself, use accurate subject lines, provide a valid opt-out method, honour opt-outs, and check applicable rules before outreach. This app does not send email.
