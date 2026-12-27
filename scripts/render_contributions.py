#!/usr/bin/env python3
"""Render the public GitHub contribution calendar into a compact animated SVG.

No credentials or API keys. On fetch/parse failure the existing SVG is retained.
"""
from pathlib import Path
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from datetime import date
import argparse, calendar, re, sys
from xml.sax.saxutils import escape

class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.tips = {}
        self.cur = None
        self.buf = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'td' and a.get('data-date') and 'data-level' in a:
            self.days[a['id']] = a
        elif tag == 'tool-tip' and a.get('for','').startswith('contribution-day-component-'):
            self.cur = a['for']; self.buf = []
    def handle_data(self, t):
        if self.cur is not None: self.buf.append(t)
    def handle_endtag(self, tag):
        if tag == 'tool-tip' and self.cur is not None:
            self.tips[self.cur] = ''.join(self.buf).strip()
            self.cur = None

def parse(html):
    p = Calendar(); p.feed(html)
    result = []
    for cid, a in p.days.items():
        m = re.fullmatch(r'contribution-day-component-(\d+)-(\d+)', cid)
        if not m: raise ValueError('unknown cell format')
        tip = p.tips.get(cid, '')
        count = re.search(r'([\d,]+) contributions? on',tip)
        if tip.startswith('No contributions'): n = 0
        elif count: n = int(count[1].replace(',',''))
        else: raise ValueError('missing public count for a calendar cell')
        row, col = map(int, m.groups())
        level = int(a['data-level']); day = date.fromisoformat(a['data-date'])
        if not 0 <= row < 7 or not 0 <= col < 54 or not 0 <= level <= 4 or bool(level) != bool(n):
            raise ValueError('invalid cell')
        result.append((day,row,col,level,n))
    assert 360 <= len(result) <= 371
    assert len({d[0] for d in result}) == len(result) and len({(d[1],d[2]) for d in result}) == len(result)
    return sorted(result)

def render(days):
    colors = ['#101b12','#225b32','#2c9146','#55cf6c','#a1ffac']
    strokes = ['#1b2e20','#307b44','#48b963','#77ec8b','#c1ffd0']
    latest = days[-1][0]; total=sum(v for _,_,_,_,v in days); active=sum(v>0 for _,_,_,_,v in days)
    w,h = 1200,292; startx,starty=92,86; step=20; size=16
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">',
         '<title id="title">LightRed contribution signal</title>',
         f'<desc id="desc">Public GitHub calendar: {total} contributions across {active} active days through {latest.isoformat()}.</desc>',
         '<defs><clipPath id="frame"><rect width="1200" height="292" rx="15"/></clipPath><clipPath id="grid"><rect x="91" y="84" width="1080" height="142"/></clipPath><linearGradient id="scan"><stop stop-color="#74ff8a" stop-opacity="0"/><stop offset=".5" stop-color="#74ff8a" stop-opacity=".11"/><stop offset="1" stop-color="#74ff8a" stop-opacity="0"/></linearGradient></defs>',
         '<g clip-path="url(#frame)" font-family="ui-monospace, SFMono-Regular, Consolas, monospace">',
         '<rect width="1200" height="292" fill="#060b08"/><path d="M0 65H1200M0 237H1200" stroke="#1a3221" stroke-width="1"/>',
         '<circle cx="32" cy="30" r="5" fill="#7aff97"><animate attributeName="opacity" values="1;.4;1" dur="2.2s" repeatCount="indefinite"/></circle>',
         '<text x="48" y="35" font-size="20" font-weight="bold" letter-spacing="2" fill="#b0ffc0">CONTRIBUTION SIGNAL</text>',
         '<text x="48" y="53" font-size="10.5" letter-spacing="1.4" fill="#6f9278">PUBLIC ACTIVITY / ROLLING 365 DAYS</text>',
         f'<text x="760" y="30" font-size="20" font-weight="bold" fill="#b0ffc0">{total}</text><text x="760" y="48" font-size="11" fill="#809e88">CONTRIBUTIONS</text>',
         f'<text x="930" y="30" font-size="20" font-weight="bold" fill="#b0ffc0">{active}</text><text x="930" y="48" font-size="11" fill="#809e88">ACTIVE DAYS</text>',
         f'<text x="1088" y="30" font-size="20" font-weight="bold" fill="#b0ffc0">{max(x[4] for x in days)}</text><text x="1088" y="48" font-size="11" fill="#809e88">PEAK DAY</text>']
    seen=set()
    for day,row,col,level,n in days:
        if day.day<=7 and day.month not in seen:
            seen.add(day.month);out.append(f'<text x="{startx+step*col}" y="78" font-size="10.5" fill="#779681">{calendar.month_abbr[day.month]}</text>')
    for row,label in [(1,'MON'),(3,'WED'),(5,'FRI')]:
        out.append(f'<text x="43" y="{starty+row*step+12}" font-size="11" fill="#6f9278">{label}</text>')
    for day,row,col,level,n in days:
        x=startx+step*col;y=starty+row*step
        out.append(f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="3" fill="{colors[level]}" stroke="{strokes[level]}" stroke-width=".6"><title>{day.isoformat()}: {n} contribution{"s" if n!=1 else ""}</title>')
        if level:
            phase=(row*0.33+col*0.13)%3.8
            out.append(f'<animate attributeName="fill-opacity" values="1;.72;1" dur="3.8s" begin="-{phase:.2f}s" repeatCount="indefinite"/>')
        out.append('</rect>')
    out += ['<g clip-path="url(#grid)"><rect x="-60" y="84" width="60" height="142" fill="url(#scan)"><animate attributeName="x" from="-60" to="1175" dur="11s" repeatCount="indefinite"/></rect></g>',
            f'<text x="43" y="262" font-size="11" letter-spacing="1" fill="#82a68a">SOURCE: GITHUB PUBLIC CALENDAR   /   AS OF {latest.isoformat()}</text>',
            '<text x="912" y="263" font-size="11" fill="#82a68a">LESS</text>']
    for i,c in enumerate(colors):
        out.append(f'<rect x="{958+i*24}" y="251" width="17" height="17" rx="3" fill="{c}" stroke="{strokes[i]}" stroke-width=".6"/>')
    out += ['<text x="1085" y="263" font-size="11" fill="#82a68a">MORE</text>','</g></svg>']
    return '\n'.join(out)+'\n'

def main():
    a=argparse.ArgumentParser();a.add_argument('--user',default='wh1tlightred-hash');a.add_argument('--input');a.add_argument('--output',default='assets/contribution-signal.svg');args=a.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9-]+',args.user):raise ValueError('invalid user')
    if args.input: html=Path(args.input).read_text()
    else:
        request=Request(f'https://github.com/users/{args.user}/contributions',headers={'User-Agent':'LightRed-public-calendar-renderer/1.0','Accept-Language':'en-US,en;q=0.9'})
        with urlopen(request,timeout=30) as res: html=res.read(2_000_000).decode('utf-8')
    days=parse(html)
    output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
    temp=output.with_suffix('.svg.tmp');temp.write_text(render(days),encoding='utf-8');temp.replace(output)
    print(f'validated {len(days)} calendar cells, {sum(d[4] for d in days)} contributions')
if __name__=='__main__':
    main()
