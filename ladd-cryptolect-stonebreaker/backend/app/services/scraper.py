"""
FL blog scraper for Ladd cryptolect posts.
Fetches posts from the Blogger label feed.
"""

import re
import httpx
from bs4 import BeautifulSoup
from datetime import datetime
from typing import Optional


LABEL_URL = "https://forgottenlanguages-full.forgottenlanguages.org/search/label/Ladd%20cryptolect"
FEED_URL = "https://forgottenlanguages-full.forgottenlanguages.org/feeds/posts/default/-/Ladd%20cryptolect"


async def fetch_post_urls_from_label(max_pages: int = 20) -> list[dict]:
    """
    Scrape post URLs from the label page.
    Blogger paginates label pages, so we follow pagination links.

    Returns list of {url, title} dicts.
    """
    posts = []
    url = LABEL_URL

    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        for _ in range(max_pages):
            try:
                resp = await client.get(url)
                resp.raise_for_status()
            except httpx.HTTPError as e:
                print(f"Error fetching {url}: {e}")
                break

            soup = BeautifulSoup(resp.text, "html.parser")

            # Find post links — Blogger uses h3.post-title > a
            for title_el in soup.select("h3.post-title a, h3.entry-title a"):
                href = title_el.get("href", "")
                title = title_el.get_text(strip=True)
                if href and href not in {p["url"] for p in posts}:
                    posts.append({"url": href, "title": title})

            # Also try .post-title a pattern
            for link in soup.select(".post-title a"):
                href = link.get("href", "")
                title = link.get_text(strip=True)
                if href and href not in {p["url"] for p in posts}:
                    posts.append({"url": href, "title": title})

            # Find next page link
            next_link = soup.select_one("a.blog-pager-older-link")
            if next_link and next_link.get("href"):
                url = next_link["href"]
            else:
                break

    return posts


async def fetch_post_urls_from_feed(max_results: int = 500) -> list[dict]:
    """
    Fetch post URLs from the Atom feed (more reliable than scraping).
    Blogger Atom feeds support ?max-results= and ?start-index= params.

    Returns list of {url, title, date, author, labels} dicts.
    """
    posts = []
    start = 1
    batch_size = 25  # Blogger default

    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        while len(posts) < max_results:
            feed_url = f"{FEED_URL}?alt=rss&max-results={batch_size}&start-index={start}"
            try:
                resp = await client.get(feed_url)
                resp.raise_for_status()
            except httpx.HTTPError as e:
                print(f"Error fetching feed: {e}")
                break

            soup = BeautifulSoup(resp.text, "xml")
            items = soup.find_all("item")

            if not items:
                break

            for item in items:
                link = item.find("link")
                title = item.find("title")
                pub_date = item.find("pubDate")

                if link:
                    url = link.get_text(strip=True)
                    if url not in {p["url"] for p in posts}:
                        post = {
                            "url": url,
                            "title": title.get_text(strip=True) if title else None,
                            "date": None,
                            "author": None,
                        }
                        if pub_date:
                            try:
                                post["date"] = datetime.strptime(
                                    pub_date.get_text(strip=True)[:25],
                                    "%a, %d %b %Y %H:%M:%S"
                                ).date()
                            except ValueError:
                                pass
                        posts.append(post)

            start += batch_size
            if len(items) < batch_size:
                break

    return posts


async def fetch_post_html(url: str) -> Optional[str]:
    """Fetch full HTML of a single post."""
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        try:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.text
        except httpx.HTTPError as e:
            print(f"Error fetching post {url}: {e}")
            return None


def extract_post_metadata(html: str) -> dict:
    """Extract metadata from a post's HTML."""
    soup = BeautifulSoup(html, "html.parser")

    title = None
    title_el = soup.select_one("h3.post-title, h1.post-title, .entry-title")
    if title_el:
        title = title_el.get_text(strip=True)

    date = None
    date_el = soup.select_one(".date-header, .published, time")
    if date_el:
        date_text = date_el.get("datetime", "") or date_el.get_text(strip=True)
        for fmt in ["%Y-%m-%dT%H:%M:%S", "%B %d, %Y", "%Y-%m-%d"]:
            try:
                date = datetime.strptime(date_text[:19], fmt).date()
                break
            except ValueError:
                continue

    author = None
    author_el = soup.select_one(".post-author .fn, .author .fn")
    if author_el:
        author = author_el.get_text(strip=True)

    labels = []
    for label_el in soup.select(".post-labels a, .label-name"):
        labels.append(label_el.get_text(strip=True))

    return {
        "title": title,
        "date": date,
        "author": author,
        "labels": labels,
    }
