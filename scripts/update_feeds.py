#!/usr/bin/env python3
"""Discover Nigerian education agency RSS headlines for EduAtlas.

Discovers ONLY. The UI labels all discovered entries unreviewed. No item here
becomes a verified policy, budget result, stakeholder, or learning outcome.
Run in a network-enabled environment (GitHub Actions); Python 3.11+ stdlib.
"""
from __future__ import annotations

import html
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urljoin
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'auto_updates.json'
STATUS = ROOT / 'data' / 'feed_status.json'
FEEDS = [
    ('FME', 'https://education.gov.ng/feed/', {'education.gov.ng'}),
    ('UBEC', 'https://ubec.gov.ng/', {'ubec.gov.ng'}),
    ('NUC', 'https://www.nuc.edu.ng/feed/', {'nuc.edu.ng'}),
]
USER_AGENT = 'EduAtlas Nigeria Research Discovery/0.1 (+human-review-required)'
TOPIC_TERMS = [
    ('Public finance', ('budget', 'funding', 'disbursement', 'appropriation', 'expenditure', 'procurement', 'matching grant', 'financial')),
    ('Education data', ('school census', 'emis', 'nedi', 'statistics', 'education data')),
    ('Teachers', ('teacher', 'teachers', 'teacher development', 'teaching workforce')),
    ('Curriculum', ('curriculum', 'syllabus', 'textbook', 'subjects')),
    ('Digital learning', ('digital learning', 'edtech', 'learning passport', 'e-learning', 'artificial intelligence')),
    ('Tertiary education', ('university', 'universities', 'vice chancellor', 'polytechnic', 'scholarship', 'fellowship', 'postgraduate', 'tertiary', 'academic research')),
    ('Technical and vocational education', ('vocational', 'apprenticeship', 'technical training', 'tvet')),
    ('Foundational learning', ('reading', 'literacy', 'numeracy', 'primary school', 'basic education', 'early childhood', 'foundational')),
]

def clean(raw: str, limit=360) -> str:
    x = html.unescape(re.sub('<[^>]+>', ' ', raw or ''))
    x = re.sub(r'\s+', ' ', x).strip()
    return x[:limit].rsplit(' ', 1)[0] + '…' if len(x) > limit else x

def classify(title: str, summary: str) -> str:
    text = ' ' + re.sub(r'[^a-z0-9]+', ' ', (title + ' ' + summary).lower()).strip() + ' '
    return next((topic for topic, terms in TOPIC_TERMS
                 if any(' ' + term + ' ' in text for term in terms)), 'Governance')

def valid_url(u: str, allowed: set[str]) -> bool:
    p = urlparse(u)
    host = (p.hostname or '').lower()
    return p.scheme == 'https' and any(host == x or host.endswith('.' + x) for x in allowed)

def get_text(el: ET.Element, q: str) -> str:
    x = el.find(q)
    return (x.text or '').strip() if x is not None else ''

def parse_date(text: str) -> str | None:
    if not text: return None
    try:
        x = parsedate_to_datetime(text)
        if x.tzinfo is None: x = x.replace(tzinfo=timezone.utc)
        return x.astimezone(timezone.utc).date().isoformat()
    except (ValueError, TypeError, IndexError):
        try: return datetime.fromisoformat(text.replace('Z', '+00:00')).date().isoformat()
        except ValueError: return None

def fetch(name: str, url: str, allowed: set[str]) -> list[dict]:
    req = Request(url, headers={'User-Agent': USER_AGENT, 'Accept': 'application/rss+xml,application/xml,text/xml'})
    with urlopen(req, timeout=25) as resp:
        content = resp.read(1_500_000)
    root = ET.fromstring(content)
    items = root.findall('./channel/item')
    if not items:
        ns = {'a': 'http://www.w3.org/2005/Atom'}
        items = root.findall('./a:entry', ns)
    out = []
    for it in items[:40]:
        title = clean(get_text(it, 'title') or get_text(it, '{http://www.w3.org/2005/Atom}title'), 170)
        link = get_text(it, 'link')
        if not link:
            a = it.find('{http://www.w3.org/2005/Atom}link')
            if a is not None: link = a.get('href', '')
        date = parse_date(get_text(it, 'pubDate') or get_text(it, '{http://www.w3.org/2005/Atom}updated') or get_text(it,'{http://www.w3.org/2005/Atom}published'))
        summary = clean(get_text(it, 'description') or get_text(it, '{http://www.w3.org/2005/Atom}summary'), 300)
        if not title or not date or not valid_url(link, allowed):
            continue
        if date > (datetime.now(timezone.utc)+timedelta(days=1)).date().isoformat():
            continue
        out.append({'id': 'auto-'+re.sub('[^a-z0-9]', '', (name+date+title).lower())[:55],
                    'date': date,'topic': classify(title,summary),'agency': name,
                    'headline': title,'summary': summary or 'Automatically discovered agency headline. Read the original before citing it.',
                    'url': link,'status': 'Unreviewed discovery',
                    'impact': 'Open the source, check the claim and date, and seek separate implementation evidence.'})
    return out


class UBECPage(HTMLParser):
    """Minimal parser for public UBEC news links and article metadata; no JS execution."""
    def __init__(self):
        super().__init__()
        self.links = []
        self.meta = {}
        self.visible = []
        self.h1 = []
        self.in_h1 = False
        self.ignore = 0

    def handle_starttag(self, tag, attrs):
        att = dict(attrs)
        if tag in ('script', 'style'):
            self.ignore += 1
        if tag == 'a':
            u = att.get('href', '')
            if u.startswith('/news/') or u.startswith('https://ubec.gov.ng/news/') or u.startswith('https://www.ubec.gov.ng/news/'):
                self.links.append(u)
        if tag == 'h1':
            self.in_h1 = True
        if tag == 'meta':
            key = (att.get('property') or att.get('name') or '').lower()
            if key:
                self.meta[key] = att.get('content', '')
        if tag == 'time' and att.get('datetime'):
            self.meta.setdefault('time:datetime', att['datetime'])

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.ignore = max(0, self.ignore - 1)
        if tag == 'h1':
            self.in_h1 = False

    def handle_data(self, data):
        if self.ignore or not data.strip():
            return
        if self.in_h1:
            self.h1.append(data)
        if len(self.visible) < 4000:
            self.visible.append(data.strip())

def ubec_date(page: UBECPage) -> str | None:
    """Require an explicit publication date; never use the collection date."""
    for key in ('article:published_time', 'datepublished', 'time:datetime'):
        date = parse_date(page.meta.get(key, ''))
        if date:
            return date
    visible = ' '.join(page.visible[:400])
    match = re.search(r'\\b(\\d{1,2})(?:st|nd|rd|th)?\\s+([A-Za-z]{3,9})[,.]?\\s+(20\\d{2})\\b', visible)
    if match:
        for fmt in ('%d %b %Y', '%d %B %Y'):
            try:
                return datetime.strptime(f'{match.group(1)} {match.group(2)} {match.group(3)}', fmt).date().isoformat()
            except ValueError:
                continue
    return None

def fetch_ubec() -> list[dict]:
    """Read a small number of public /news/ pages when UBEC does not offer XML RSS."""
    allowed = {'ubec.gov.ng'}
    home = 'https://ubec.gov.ng/'
    req = Request(home, headers={'User-Agent': USER_AGENT, 'Accept': 'text/html'})
    with urlopen(req, timeout=25) as resp:
        raw = resp.read(1_200_000).decode('utf-8', 'replace')
    parser = UBECPage()
    parser.feed(raw)
    links = parser.links or re.findall(r'/news/[a-z0-9_\\-]+', raw, re.IGNORECASE)
    urls = []
    for href in links:
        u = urljoin(home, href.split('#', 1)[0])
        if valid_url(u, allowed) and u not in urls and len(urls) < 6:
            urls.append(u)
    if not urls:
        raise ValueError('UBEC news links are unavailable in the current homepage structure')
    entries = []
    for u in urls:
        try:
            req = Request(u, headers={'User-Agent': USER_AGENT, 'Accept': 'text/html'})
            with urlopen(req, timeout=20) as resp:
                article = resp.read(1_000_000).decode('utf-8', 'replace')
            doc = UBECPage()
            doc.feed(article)
            title = clean(' '.join(doc.h1) or doc.meta.get('og:title', ''), 170)
            date = ubec_date(doc)
            description = clean(doc.meta.get('description', '') or doc.meta.get('og:description', ''), 300)
            if not title or not date or date > (datetime.now(timezone.utc)+timedelta(days=1)).date().isoformat():
                continue
            entries.append({
                'id': 'auto-'+re.sub('[^a-z0-9]', '', ('UBEC'+date+title).lower())[:55],
                'date': date, 'topic': classify(title, description),
                'agency': 'UBEC', 'headline': title,
                'summary': description or 'Automatically discovered UBEC publication. Read the original before citing it.',
                'url': u, 'status': 'Unreviewed discovery',
                'impact': 'Verify the official publication date, claim and separate implementation evidence.'
            })
        except Exception as exc:
            print(f'UBEC article skipped: {u}: {str(exc)[:90]}', file=sys.stderr)
    if not entries:
        raise ValueError('UBEC public news pages yielded no reliably dated records')
    return entries

def main():
    prior = []
    if OUT.exists():
        try: prior=json.loads(OUT.read_text(encoding='utf-8'))
        except (ValueError,OSError): pass
    result = {x['url']: x for x in prior if isinstance(x,dict) and isinstance(x.get('url'),str)}
    successes=[]; failures=[]
    for name,url,allowed in FEEDS:
        try:
            items=fetch_ubec() if name == 'UBEC' else fetch(name,url,allowed)
            for x in items: result[x['url']]=x
            successes.append({'source':name,'entries':len(items),'method':'official_news_pages' if name == 'UBEC' else 'rss'})
        except Exception as exc:
            failures.append({'source':name,'error':str(exc)[:190]})
            print(f'Warning: {name}: {exc}', file=sys.stderr)
    cutoff=(datetime.now(timezone.utc)-timedelta(days=180)).date().isoformat()
    final=sorted((x for x in result.values() if x.get('date','')>=cutoff),key=lambda x:x['date'],reverse=True)[:90]
    OUT.write_text(json.dumps(final,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    STATUS.write_text(json.dumps({'last_attempt_utc':datetime.now(timezone.utc).isoformat(),'sources_ok':successes,'failures':failures,'number_of_discoveries':len(final)},indent=2)+'\n',encoding='utf-8')
    print(f'Discoveries: {len(final)} | feeds successful: {len(successes)} | failures: {len(failures)}')
    # Fail only if all feeds fail; previous data remains usable.
    return 1 if not successes else 0

if __name__ == '__main__': raise SystemExit(main())
