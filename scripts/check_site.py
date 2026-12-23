#!/usr/bin/env python3
"""Lightweight, read-only checks for this static academic website."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ERRORS = []

def check(condition, message):
    if not condition:
        ERRORS.append(message)

for rel, expected in [
    ("index.html", "https://ruichucai.github.io/"),
    ("en/index.html", "https://ruichucai.github.io/en/"),
]:
    text = (ROOT / rel).read_text(encoding="utf-8")
    canonicals = re.findall(r'<link\b[^>]*rel=["\']canonical["\'][^>]*href=["\']([^"\']+)', text, re.I)
    check(canonicals == [expected], f"{rel}: expected exactly one canonical URL {expected}")
    check(not re.search(r"20206/\d{1,2}/\d{1,2}", text), f"{rel}: malformed year like 20206/MM/DD")
    check(not re.search(r'<meta\s+name=["\']robots["\']\s+content=["\']noindex', text, re.I),
          f"{rel}: noindex directive conflicts with indexing policy")
    blocks = re.findall(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script\s*>', text, re.I | re.S)
    check(len(blocks) == 1, f"{rel}: expected exactly one JSON-LD block")
    if len(blocks) == 1:
        try:
            data = json.loads(blocks[0])
            check(data.get("@type") == "Person", f"{rel}: JSON-LD @type should be Person")
            check(data.get("url") == "https://ruichucai.github.io/",
                  f"{rel}: JSON-LD url should be https://ruichucai.github.io/")
            check("蔡瑞初" in str(data.get("alternateName", "")) or "Ruichu Cai" in str(data.get("alternateName", "")),
                  f"{rel}: JSON-LD alternateName should include the name in the other language")
            talent = "国家级领军人才" if rel == "index.html" else "National Leading Talent"
            check(talent in str(data.get("jobTitle", "")),
                  f"{rel}: JSON-LD jobTitle should include {talent}")
            check(data.get("@id") == "https://ruichucai.github.io/#person",
                  f"{rel}: JSON-LD @id should be https://ruichucai.github.io/#person")
            check("https://orcid.org/0000-0001-8972-167X" in data.get("sameAs", []),
                  f"{rel}: JSON-LD sameAs should include ORCID")
        except json.JSONDecodeError as exc:
            ERRORS.append(f"{rel}: invalid JSON-LD: {exc}")
    check(text.count('name="google-site-verification"') >= 2,
          f"{rel}: missing Google Search Console verification meta tags")
    check(bool(re.search(r"<html[^>]*lang=", text, re.I)), f"{rel}: missing <html lang> declaration")
    for og_prop in ("og:type", "og:title", "og:description", "og:url", "og:image", "og:locale"):
        check(f'property="{og_prop}"' in text, f"{rel}: missing Open Graph tag {og_prop}")
    check(f'<meta property="og:url" content="{expected}" />' in text,
          f"{rel}: og:url should match canonical {expected}")
    check('name="twitter:card"' in text, f"{rel}: missing Twitter Card tag")

llms_txt = (ROOT / "llms.txt").read_text(encoding="utf-8")
check("https://ruichucai.github.io/" in llms_txt and "https://ruichucai.github.io/en/" in llms_txt,
      "llms.txt: missing homepage URLs")
check("https://orcid.org/0000-0001-8972-167X" in llms_txt,
      "llms.txt: missing ORCID link")

expected_hreflang = {
    "en": "https://ruichucai.github.io/en/",
    "zh-CN": "https://ruichucai.github.io/",
    "x-default": "https://ruichucai.github.io/",
}
actual_hreflang = dict(re.findall(
    r'<link\b[^>]*hreflang=["\']([^"\']+)["\'][^>]*href=["\']([^"\']+)["\']', text, re.I))
check(actual_hreflang == expected_hreflang, f"{rel}: hreflang mismatch: {actual_hreflang}")

robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
check("Allow: /" in robots and "Sitemap: https://ruichucai.github.io/sitemap.xml" in robots,
      "robots.txt: expected site-wide crawl allowance and sitemap declaration")
for url in ("https://ruichucai.github.io/", "https://ruichucai.github.io/en/"):
    check(f"<loc>{url}</loc>" in sitemap, f"sitemap.xml: missing {url}")
check("/zh-cn/" not in sitemap, "sitemap.xml: noindex redirect page must not be listed")

if ERRORS:
    print("Site checks failed:")
    for error in ERRORS:
        print(f" - {error}")
    sys.exit(1)
print("Site checks passed.")


# Publication-list audit: report-only so legacy bibliography inconsistencies do not
# block unrelated content updates. These checks never rewrite academic records.
def audit_publications(rel, text):
    from html import unescape
    match = re.search(
        r"<h2\b[^>]*>\s*(?:Selected Publications|主要论文).*?</h2>(.*?)(?=<h2\b|$)",
        text, re.I | re.S,
    )
    if not match:
        print(f"WARNING: {rel}: publication section not found; audit skipped")
        return

    section = match.group(1)
    items = re.findall(r"<li\b[^>]*>(.*?)</li\s*>", section, re.I | re.S)
    normalized = []
    linked_records = 0
    for item in items:
        if re.search(r"<a\b[^>]*href=[\"']https?://", item, re.I):
            linked_records += 1
        visible = re.sub(r"<[^>]+>", " ", item)
        visible = unescape(visible)
        visible = re.sub(r"\s+", " ", visible).strip().lower()
        # Ignore empty/list-layout artifacts; preserve the full citation for duplicate checks.
        if visible:
            normalized.append(visible)

    missing_links = len(normalized) - linked_records
    print(f"Publication links: {rel}: {linked_records}/{len(normalized)} records have an external HTTP(S) link")
    if normalized and missing_links:
        print(f"INFO: {rel}: {missing_links} record(s) have no external HTTP(S) link; review link coverage when convenient")

    duplicates = sorted({entry for entry in normalized if normalized.count(entry) > 1})
    if duplicates:
        print(f"WARNING: {rel}: {len(duplicates)} exact duplicate publication record(s) detected")
        for entry in duplicates:
            print(f"  - duplicate: {entry[:180]}")
    else:
        print(f"Publication audit: {rel}: {len(normalized)} records; no exact duplicates detected")

    checks = [
        (r",\s*,", "repeated comma"),
        (r",(?=[A-Za-z])", "comma immediately followed by a name/word"),
        (r"</li\s*>\s*</li\s*>", "consecutive closing list-item tags"),
        (r"</i>\s*</b>", "potentially mismatched italic/bold closing tags"),
    ]
    for pattern, label in checks:
        count = len(re.findall(pattern, section, re.I))
        if count:
            print(f"WARNING: {rel}: {count} possible formatting issue(s): {label}")

# Run advisory publication checks on both language versions. Warnings are
# intentionally non-fatal until records are reviewed by a human.
for rel in ("index.html", "en/index.html"):
    audit_publications(rel, (ROOT / rel).read_text(encoding="utf-8"))
