"""이더리움 관련 새 뉴스 제목을 모아 news.json으로 저장한다. (GitHub Actions가 30분마다 실행)"""
import html, json, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
G = 'https://news.google.com/rss/search?hl=ko&gl=KR&ceid=KR:ko&q='
Q = lambda s: G + urllib.request.quote(s + ' when:3d')
FEEDS = [('', Q('이더리움')), ('', Q('이더리움 ETF')), ('', Q('가상자산 법안')), ('', Q('연준 금리 비트코인')),
         ('블록미디어', 'https://www.blockmedia.co.kr/feed'), ('토큰포스트', 'https://www.tokenpost.kr/rss')]
CAT = [('법안·규제', r'법안|규제|과세|세금|SEC|CFTC|클래리티|CLARITY|국회|상원|하원|기본법'), ('ETF·자금', r'ETF|순유입|순유출|기관|비트마인'),
       ('금리·경제', r'연준|금리|FOMC|물가|CPI|고용'), ('기술·보안', r'업그레이드|양자|해킹|스테이킹|글램스터담|하드포크|레이어'),
       ('시세', r'급등|급락|상승|하락|돌파|반등|도미넌스|시세')]
NEED = re.compile(r'이더리움|이더|ETH|가상자산|암호화폐|비트코인|코인|디지털자산|스테이블')
now, out, seen, ok = time.time(), [], set(), 0
for wait in (0, 45, 90): # 구글 뉴스가 잠깐 503을 주는 때가 있어, 한 건도 못 받으면 쉬었다가 다시 받는다
    time.sleep(wait)
    for name, url in FEEDS:
        try:
            raw = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 eth-board'}), timeout=20).read(3_000_000)
            if b'<!ENTITY' in raw: raise ValueError('entity')
            n = 0
            for it in ET.fromstring(raw).iter('item'):
                t = html.unescape(it.findtext('title') or '').strip(); link = (it.findtext('link') or '').strip()
                src = name or (it.findtext('source') or '').strip()
                if src and t.endswith(' - ' + src): t = t[:-len(src) - 3]
                try: at = parsedate_to_datetime(it.findtext('pubDate')).timestamp()
                except Exception: continue
                key = re.sub(r'\W', '', t)[:18]
                if not link.startswith('https://') or not t or key in seen or not NEED.search(t) or not 0 <= now + 600 - at < 3 * 86400: continue
                cat = next((c for c, r in CAT if re.search(r, t, re.I)), '기타'); eth = bool(re.search(r'이더|ETH', t))
                if not eth and cat not in ('법안·규제', '금리·경제'): continue
                seen.add(key); out.append({'t': t[:140], 'u': link, 's': src[:30], 'at': int(at * 1000), 'c': cat}); n += 1
            ok += 1; print(name or url[-40:], n)
        except Exception as e: print('실패', url[:60], repr(e)[:120])
    if out: break
if not ok or not out: sys.exit('새 뉴스를 받지 못해 이전 파일을 유지합니다')
out.sort(key=lambda x: -x['at']); pick, per = [], {}
for x in out:
    if per.get(x['c'], 0) < 5: pick.append(x); per[x['c']] = per.get(x['c'], 0) + 1
json.dump({'at': int(now * 1000), 'items': pick[:15]}, open('news.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)
print('저장', len(pick[:15]))
