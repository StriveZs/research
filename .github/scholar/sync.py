"""Refresh the static academic page from a single public Google Scholar profile."""
import argparse
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit
import subprocess

PROFILE = '_Xo9oooAAAAJ'
URL = 'https://scholar.google.com/citations?hl=en&user=' + PROFILE
BEIJING = timezone(timedelta(hours=8))


def due(today, last):
    """One month-end snapshot, with catch-up on the next two days."""
    if today.day <= 2:
        target = today.replace(day=1) - timedelta(days=1)
    elif (today + timedelta(days=1)).day == 1:
        target = today
    else:
        return False
    return last < target


def number(value):
    value = value.strip()
    if not re.fullmatch(r'[0-9]{1,10}|[0-9]{1,3}(?:,[0-9]{3}){1,3}', value):
        raise ValueError('Invalid Scholar counter')
    return int(value.replace(',', ''))


class Profile(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = {k: [] for k in ('name','gsc_rsb_std','gsc_g_t','gsc_g_al')}
        self.field = None
        self.rows = {}
        self.row = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get('class') or '').split()
        if tag == 'tr' and 'gsc_a_tr' in classes:
            self.row = {}
        field = 'name' if a.get('id') == 'gsc_prf_in' else next((k for k in classes if k in self.values), None)
        if self.row is not None and tag == 'a':
            query = parse_qs(urlsplit(a.get('href','')).query)
            if 'gsc_a_at' in classes:
                owner, pid = query['citation_for_view'][0].split(':')
                if owner != PROFILE or not re.fullmatch(r'[A-Za-z0-9_-]+', pid):
                    raise ValueError('Unexpected Scholar paper ID')
                self.row['id'] = pid
            if 'gsc_a_ac' in classes:
                field = 'count'
                self.row['cites'] = query.get('cites', [''])[0]
        if field:
            self.field, self.tag, self.text = field, tag, ''

    def handle_data(self, data):
        if self.field:
            self.text += data

    def handle_endtag(self, tag):
        if self.field and self.tag == tag:
            if self.field == 'count':
                self.row['count'] = number(self.text)
            else:
                self.values[self.field].append(self.text.strip())
            self.field = None
        if tag == 'tr' and self.row is not None:
            pid = self.row.pop('id')
            if pid in self.rows:
                raise ValueError('Duplicate Scholar paper')
            self.rows[pid] = self.row
            self.row = None


def parse(html, previous, today):
    profile = Profile()
    profile.feed(html)
    profile.close()
    values = profile.values
    counters = values['gsc_rsb_std']
    if values['name'] != ['Song Zhang'] or len(counters) != 6:
        raise ValueError('Missing profile or incomplete metrics')
    total, h, i10 = map(number, counters[::2])
    years, bars = values['gsc_g_t'], values['gsc_g_al']
    if (not years or len(years) != len(bars) or years != sorted(set(years))
            or not all(re.fullmatch('20[0-9]{2}', y) for y in years)
            or int(years[-1]) < int(max(previous['years']))):
        raise ValueError('Incomplete annual history')
    annual = dict(zip(years, map(number, bars)))
    papers = {}
    for pid in previous['papers']:
        row = profile.rows.get(pid, {})
        if 'count' not in row or not re.fullmatch(r'[0-9]{1,22}(?:,[0-9]{1,22})*', row.get('cites','')):
            raise ValueError('Missing or incomplete paper ' + pid)
        papers[pid] = dict(count=row['count'], cites=row['cites'])
    # Scholar's annual graph and all-time count can differ. Never synthesize either.
    if (not papers or not max(annual.values()) or total < previous['citations'] * .8
            or not 0 < h <= total or not 0 < i10 <= total // 10
            or any(r['count'] > total for r in papers.values())
            or date.fromisoformat(previous['date']) > today):
        raise ValueError('Suspicious or stale snapshot, keeping previous version')
    return dict(date=today.isoformat(), citations=total, h=h, i10=i10, years=annual, papers=papers)


def once(html, pattern, replacement):
    result, n = re.subn(pattern, lambda m: m[1] + replacement + m[2], html)
    if n != 1:
        raise ValueError('Unexpected page layout: ' + pattern[:60])
    return result


def render(html, stats):
    for key, label in [('citations','Citations'), ('h','h-index'), ('i10','i10-index')]:
        html = once(html, f'(<dt>{label}</dt><dd>)[0-9]+(</dd>)', str(stats[key]))
    peak = max(stats['years'].values())
    bars = ''.join(f'<div><b>{n}</b><i style="height:{max(2, round(62*n/peak))}px"></i>{year}</div>'
                   for year,n in stats['years'].items())
    html = once(html, r'(<div class="bars" [^>]+>).*?(</div>\n    <small>As of )', bars)
    stamp = date.fromisoformat(stats['date'])
    html = once(html, r'(<small>As of <time )[^<]+(</time>)', f'datetime="{stamp}">{stamp:%d %b %Y}')
    found = set()

    def article(match):
        pid = match[1]
        if pid in found:
            raise ValueError('Duplicate paper on website')
        found.add(pid)
        row = stats['papers'][pid]
        section = once(match[0], r'(https://scholar\.google\.com/scholar\?hl=en&amp;cites=)[0-9,]+(")', row['cites'])
        return once(section, r'(>Cited by )[0-9]+(<span)', str(row['count']))

    html = re.sub(r'<article id="p-([\w-]+)".*?</article>', article, html, flags=re.S)
    if found != set(stats['papers']):
        raise ValueError('Website and snapshot do not match')
    return html


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--scheduled', action='store_true')
    cli.add_argument('--file', type=Path, help='Read a local Scholar HTML export instead of fetching')
    cli.add_argument('--check', action='store_true', help='Validate the current static site offline')
    args = cli.parse_args()
    path = Path(__file__).resolve().parent / 'scholar.json'
    page = Path('index.html')
    previous = json.loads(path.read_text(encoding='utf-8'))
    html = page.read_text(encoding='utf-8')
    if render(html, previous) != html:
        raise ValueError('The site does not match the previous snapshot')
    today = datetime.now(BEIJING).date()
    if args.check or (args.scheduled and not due(today, date.fromisoformat(previous['date']))):
        print('Snapshot validated. No request needed.')
        return
    if args.file:
        body = args.file.read_text(encoding='utf-8')
    else:
        body = subprocess.check_output([
            'curl', '-qfsSL', '--max-time', '35', '--max-filesize', '2000000',
            '--proto', '=https', URL
        ]).decode('utf-8')
    fresh = parse(body, previous, today)
    updated = render(html, fresh)
    page.write_text(updated, encoding='utf-8')
    path.write_text(json.dumps(fresh, indent=2) + '\n', encoding='utf-8')
    print(f"{today} · {fresh['citations']} citations · h={fresh['h']} · i10={fresh['i10']} · {len(fresh['papers'])} papers")


if __name__ == '__main__':
    main()
