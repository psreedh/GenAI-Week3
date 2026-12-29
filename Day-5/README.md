# Top 5 News Headlines Scraper

A lightweight Python script built for the **Week 3 Day 5** assignment that fetches a news webpage (`bbc.com/news` by default), parses the HTML, and prints the top 5 unique headlines to the terminal.

## Features

- **Custom User-Agent header** to avoid being blocked by basic bot filters.
- **Status code validation** using `raise_for_status()` before parsing any HTML.
- **Clean & deduplicated output**: strips extra whitespace and skips empty or duplicate headlines.
- **Graceful fallback handling**: reports if fewer than 5 headlines (or none) are found instead of crashing.

## Prerequisites

- Python 3.8+
- `requests`
- `beautifulsoup4`

## Setup & Installation

1. **Clone the repository** (or navigate to your project folder):
   ```bash
   git clone <your-repo-url>
   cd headlines
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv

   # macOS / Linux
   source venv/bin/activate

   # Windows (PowerShell)
   venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```bash
   pip install requests beautifulsoup4
   ```

## Usage

Run the script from your terminal:

```bash
python headlines.py
```

### Example Output

```text
1. <first headline>
2. <second headline>
3. <third headline>
4. <fourth headline>
5. <fifth headline>
```

## How It Works

1. Sends an HTTP `GET` request to the target URL (`https://www.bbc.com/news`) with a browser-like `User-Agent` header and a 10-second timeout.
2. Verifies the response status before parsing the HTML with `BeautifulSoup`.
3. Selects headline elements (using `h2[data-testid='card-headline']`, with a fallback to `h2`/`h3` tags if the site markup changes).
4. Cleans whitespace, deduplicates entries case-insensitively, and prints up to 5 numbered headlines.

> **Note:** News websites update their HTML structure regularly. If no headlines or unrelated text appear, inspect a headline in your browser's DevTools and update the CSS selector in `extract_headlines()` inside `headlines.py`.

## Project Structure

```text
headlines/
├── headlines.py
└── README.md
```

## Submission Checklist

- [x] `headlines.py` tested and working locally
- [ ] Screenshot of terminal output showing 5 headlines
- [ ] Code pushed to GitHub and link shared
- [ ] Screen-recorded video posted in the community