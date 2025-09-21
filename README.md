
A Python command-line tool that helps you gather customer reviews from popular SaaS review platforms.

## What it does

This scraper can extract reviews from four major platforms:
- **Trustpilot** (most reliable)
- **G2** (facing blocking)
- **Capterra** (facing blocking)
- **TrustRadius** (may face blocking)

Simply provide a direct URL to a product's review page, specify a date range, and get structured JSON output with all the review details.

## Getting Started

2. **Set up a virtual environment** (recommended)
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

### Basic Usage

```bash
python3 scraper.py --url "https://www.trustpilot.com/review/notion.so" --start-date 2024-01-01 --end-date 2024-12-31 --output notion_reviews.json
```

### Command Options

| Option | Short | Required | Description |
|--------|-------|----------|-------------|
| `--url` | `-u` | Yes | Direct URL to the product's review page |
| `--start-date` | `-s` | Yes | Start date for filtering (YYYY-MM-DD format) |
| `--end-date` | `-e` | Yes | End date for filtering (YYYY-MM-DD format) |
| `--output` | `-o` | No | Output file name (default: `reviews.json`) |
| `--debug` | | No | Show detailed processing information |

### Real Examples

**Scraping Notion reviews from Trustpilot:**
```bash
python3 scraper.py -u "https://www.trustpilot.com/review/www.monday.com" -s 2015-10-10 -e 2025-09-20 -o notion_trustpilot_2024.json
```

**Getting Slack reviews from G2 (if not blocked):**
```bash
python3 scraper.py -u "https://www.g2.com/products/slack/reviews" -s 2024-06-01 -e 2024-12-31 -o slack_g2_reviews.json
```

## Understanding the Output

The scraper creates a JSON file with an array of review objects. Each review contains:

```json
{
  "title": "Great project management tool",
  "review": "We've been using this tool for 6 months now and it has completely transformed how we manage our projects...",
  "date": "2024-06-15",
  "reviewer_name": "Sarah M.",
  "rating": 4.5,
  "source": "trustpilot",
  "product_url": "https://www.trustpilot.com/review/notion.so"
}
```

## Limitations

### What works best
- **Trustpilot** is the most reliable and rarely blocks requests
- Use specific date ranges to get manageable datasets

### G2 and Capterra blockage
- **G2** and capterra platforms are blocking automated requests
