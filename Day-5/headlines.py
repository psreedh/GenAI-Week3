import sys
import requests
from bs4 import BeautifulSoup

URL = "https://www.bbc.com/news"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}
MAX_HEADLINES = 5


def fetch_html(url: str, headers: dict[str, str], timeout: int = 10) -> str:
    response = requests.get(url, headers=headers, timeout=timeout)
    response.raise_for_status()
    return response.text


def extract_headlines(html: str, limit: int = MAX_HEADLINES) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")

    # Primary selector: adjust after inspecting the live page in DevTools.
    candidates = soup.select("h2[data-testid='card-headline']")

    # Fallback selector in case the site's markup differs or changes.
    if not candidates:
        candidates = soup.find_all(["h2", "h3"])

    headlines: list[str] = []
    seen: set[str] = set()

    for tag in candidates:
        text = " ".join(tag.get_text(" ", strip=True).split())
        if not text:
            continue
        key = text.casefold()
        if key in seen:
            continue
        seen.add(key)
        headlines.append(text)
        if len(headlines) == limit:
            break

    return headlines


def main() -> None:
    try:
        html = fetch_html(URL, HEADERS, timeout=10)
    except requests.RequestException as exc:
        print(f"Error fetching {URL}: {exc}", file=sys.stderr)
        sys.exit(1)

    headlines = extract_headlines(html, limit=MAX_HEADLINES)

    if not headlines:
        print("No headlines found.")
        return

    if len(headlines) < MAX_HEADLINES:
        print(f"Note: Only {len(headlines)} headlines found.")

    for idx, headline in enumerate(headlines, start=1):
        print(f"{idx}. {headline}")


if __name__ == "__main__":
    main()
