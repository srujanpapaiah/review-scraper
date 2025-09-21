#!/usr/bin/env python3
from __future__ import annotations

import json
import re
from dataclasses import dataclass, asdict
from datetime import date
from typing import Any, Dict, List, Optional

import click
import requests
from bs4 import BeautifulSoup
from dateutil import parser as dateparser


@dataclass
class Review:
    title: str
    review: str
    date: date
    reviewer_name: Optional[str]
    rating: Optional[float]
    source: str
    product_url: str

    def to_json(self) -> Dict[str, Any]:
        d = asdict(self)
        d["date"] = self.date.isoformat()
        return d


def parse_date(value: str) -> Optional[date]:
    if not value:
        return None
    try:
        dt = dateparser.parse(value, dayfirst=False, yearfirst=True, fuzzy=True)
        return dt.date() if dt else None
    except Exception:
        return None


def normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def extract_jsonld_reviews(soup: BeautifulSoup) -> List[Dict[str, Any]]:
    reviews: List[Dict[str, Any]] = []
    for tag in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            content = tag.string or tag.text or ""
            if not content.strip():
                continue
            data = json.loads(content)
        except Exception:
            continue
        
        nodes = data if isinstance(data, list) else [data]
        for node in nodes:
            if not isinstance(node, dict):
                continue
            if node.get("@type") == "Review":
                reviews.append(node)
            elif node.get("@type") == "Product":
                sub = node.get("review") or node.get("reviews") or []
                if isinstance(sub, list):
                    for r in sub:
                        if isinstance(r, dict) and r.get("@type") == "Review":
                            reviews.append(r)
                elif isinstance(sub, dict) and sub.get("@type") == "Review":
                    reviews.append(sub)
    return reviews


def jsonld_to_reviews(jsonld: List[Dict[str, Any]], source: str, product_url: str) -> List[Review]:
    out: List[Review] = []
    for r in jsonld:
        title = r.get("name") or r.get("headline") or ""
        body = r.get("reviewBody") or r.get("description") or ""
        d = parse_date(r.get("datePublished") or "")
        if not d:
            continue
        
        rating_val = None
        rv = r.get("reviewRating")
        if isinstance(rv, dict):
            try:
                rating_val = float(rv.get("ratingValue")) if rv.get("ratingValue") is not None else None
            except Exception:
                rating_val = None
        
        author = None
        a = r.get("author")
        if isinstance(a, dict):
            author = a.get("name")
        elif isinstance(a, str):
            author = a
        
        out.append(Review(
            title=normalize_ws(title),
            review=normalize_ws(body),
            date=d,
            reviewer_name=normalize_ws(author or "") or None,
            rating=rating_val,
            source=source,
            product_url=product_url,
        ))
    return out


def fetch_html(url: str) -> str:
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_6) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.6 Safari/605.1.15",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Connection": "keep-alive",
    }
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    resp.encoding = resp.encoding or "utf-8"
    return resp.text


def parse_reviews_generic(soup: BeautifulSoup, source: str, product_url: str, debug: bool = False) -> List[Review]:
    results: List[Review] = []
    
    # JSON-LD first
    jsonld = extract_jsonld_reviews(soup)
    if debug:
        click.echo(f"Found {len(jsonld)} JSON-LD review objects")
    results.extend(jsonld_to_reviews(jsonld, source, product_url))
    if results:
        return results

    selectors = [
        '[itemtype="https://schema.org/Review"]',
        'article.review',
        '.review-card',
        '.review',
        '.tr-review',
        '[data-testid="review-card"]',
        '.review-item',
        '.user-review',
        '[class*="review"]',
        '[data-cy*="review"]',
        '[data-service-review-card-paper]',
        '.styles_reviewCard__hcAvl',
        '[data-testid="review-card-paper"]'
    ]
    
    cards = []
    for selector in selectors:
        found = soup.select(selector)
        cards.extend(found)
        if debug and found:
            click.echo(f"Found {len(found)} elements with selector: {selector}")
    
    cards = list({id(card): card for card in cards}.values())
    if debug:
        click.echo(f"Total unique review cards found: {len(cards)}")
    
    for i, card in enumerate(cards):
        if debug:
            click.echo(f"Processing card {i+1}")
        
        title_selectors = [
            "[itemprop=\"name\"]",
            "h3", "h4", "h5",
            ".review-title",
            ".review-card__title",
            ".review-heading",
            "[class*=\"title\"]",
            "[class*=\"heading\"]",
            '[data-service-review-title]',
            '.typography_heading-xs__jSwUz'
        ]
        title = ""
        for sel in title_selectors:
            elem = card.select_one(sel)
            if elem:
                title = normalize_ws(elem.get_text(" "))
                break
        
        body_selectors = [
            "[itemprop=\"reviewBody\"]",
            ".review-body",
            ".review-text p",
            ".review-content p",
            ".review-description",
            "p",
            "[class*=\"content\"]",
            "[class*=\"body\"]",
            '[data-service-review-text]',
            '.typography_body-l__KUYFJ',
            '.styles_reviewContent__0Q2Tg p'
        ]
        body = ""
        for sel in body_selectors:
            elem = card.select_one(sel)
            if elem:
                body = normalize_ws(elem.get_text(" "))
                break
        
        date_selectors = [
            "[itemprop=\"datePublished\"]",
            "time",
            ".review-date",
            ".date",
            "[class*=\"date\"]",
            '[data-service-review-date-time-ago]',
            '.typography_body-m__xgxZ_'
        ]
        date_text = None
        for sel in date_selectors:
            elem = card.select_one(sel)
            if elem:
                date_text = normalize_ws(elem.get("datetime") or elem.get_text(" "))
                break
        
        d = parse_date(date_text or "")
        if not d:
            if debug:
                click.echo(f"  Skipping card {i+1}: no valid date found (date_text: {date_text})")
            continue
        
        rating_selectors = [
            "[itemprop=\"ratingValue\"]",
            ".star-rating",
            ".rating",
            ".score",
            ".stars",
            "[class*=\"rating\"]",
            "[class*=\"star\"]",
            '[data-service-review-rating]',
            '.star-rating_starRating__4rrcf',
            '.styles_reviewHeader__iU9Px [data-testid*="star"]'
        ]
        rating_val: Optional[float] = None
        for sel in rating_selectors:
            elem = card.select_one(sel)
            if elem:
                txt = normalize_ws(elem.get("content") or elem.get("aria-label") or elem.get_text(" "))
                m = re.search(r"(\d+(?:\.\d+)?)", txt)
                if m:
                    try:
                        rating_val = float(m.group(1))
                        break
                    except Exception:
                        continue
        
        if not rating_val and source == "trustpilot":
            star_imgs = card.select('img[alt*="star"]')
            if star_imgs:
                filled_stars = len([img for img in star_imgs if "star" in img.get("alt", "").lower() and "empty" not in img.get("alt", "").lower()])
                if filled_stars > 0:
                    rating_val = float(filled_stars)
        
        author_selectors = [
            "[itemprop=\"author\"]",
            ".reviewer",
            ".user",
            ".user-name",
            ".author",
            "[class*=\"author\"]",
            "[class*=\"user\"]",
            '[data-consumer-name-typography]',
            '.typography_heading-xxs__QKBS8'
        ]
        author = None
        for sel in author_selectors:
            elem = card.select_one(sel)
            if elem:
                author = normalize_ws(elem.get_text(" "))
                break
        
        if debug:
            click.echo(f"  Card {i+1}: title='{title[:50]}...', body='{body[:50]}...', date={d}, rating={rating_val}, author='{author}'")
        
        results.append(Review(
            title=title,
            review=body,
            date=d,
            reviewer_name=author or None,
            rating=rating_val,
            source=source,
            product_url=product_url,
        ))
    
    return results


@click.command()
@click.option("-u", "--url", "url", required=True, help="Direct reviews URL (G2/Capterra/TrustRadius)")
@click.option("-s", "--start-date", "start_date_str", required=True, help="Start date (YYYY-MM-DD)")
@click.option("-e", "--end-date", "end_date_str", required=True, help="End date (YYYY-MM-DD)")
@click.option("-o", "--output", "output_path", default="reviews.json", show_default=True, help="Output JSON file path")
@click.option("--debug", is_flag=True, help="Enable debug output")
def main(url: str, start_date_str: str, end_date_str: str, output_path: str, debug: bool) -> None:
    start = parse_date(start_date_str)
    end = parse_date(end_date_str)
    if not start or not end or start > end:
        raise click.UsageError("Invalid dates. Use YYYY-MM-DD and ensure start <= end.")

    source = (
        "g2" if "g2.com" in url else 
        "capterra" if "capterra.com" in url else 
        "trustradius" if "trustradius.com" in url else 
        "trustpilot" if "trustpilot.com" in url else
        "unknown"
    )

    if debug:
        click.echo(f"Fetching URL: {url}")
        click.echo(f"Source detected: {source}")
        click.echo(f"Date range: {start} to {end}")

    try:
        html = fetch_html(url)
        if debug:
            click.echo(f"HTML length: {len(html)} characters")
        
        soup = BeautifulSoup(html, "lxml")
        reviews = parse_reviews_generic(soup, source=source, product_url=url, debug=debug)
        
        if debug:
            click.echo(f"Found {len(reviews)} total reviews before date filtering")
        
        reviews = [r for r in reviews if start <= r.date <= end]
        
        if debug:
            click.echo(f"Found {len(reviews)} reviews after date filtering")

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump([r.to_json() for r in reviews], f, ensure_ascii=False, indent=2)

        click.echo(f"Wrote {len(reviews)} reviews to {output_path}")
        
    except Exception as e:
        click.echo(f"Error: {e}")
        raise


if __name__ == "__main__":
    main()