#!/usr/bin/env python3
"""보드의 '지금 할 일'과 주봉 레벨·전망을 바꾼다. plan.json과 index.html 안의 예비 사본(id="rev")을 함께 쓴다.

사용법: python3 tools/plan.py daily 입력.json    (매일 분석 뒤)
        python3 tools/plan.py weekly 입력.json   (월요일 주간 점검 뒤)
        python3 tools/plan.py check              (현재 파일만 검사)

daily  입력: {"date":"YYYY-MM-DD","verdict":"관망","note":"한두 문장",
              "levels":[[1600,"up","진입 재검토"],[1430.81,"down","비중 축소"]]}
              up = 이 가격 위에서 일봉 종가, down = 이 가격 아래에서 일봉 종가
weekly 입력: {"date":"YYYY-MM-DD","verdict":"분할 접근","note":"한두 문장",
              "levels":[[2081,"추세 전환 기준"], ...],   높은 가격부터, 첫 줄은 추세 전환 기준
              "views":[{"name":"1개월","until":"YYYY-MM-DD","rows":[["상승",27,"1,750 위"],["횡보",50,"1,350~1,750"],["하락",23,"1,350 아래"]]},
                       {"name":"3개월", ...}]}
공개 페이지이므로 자본, 투자 금액, 보유 수량은 넣지 않는다.
"""
import datetime as D, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLAN, PAGE = ROOT / 'plan.json', ROOT / 'index.html'
TAG = re.compile(r'(<script type="application/json" id="rev">)(.*?)(</script>)', re.S)
VERDICTS = ('관망', '분할 접근', '비중 축소', '판단 보류')


def need(ok, msg):
    if not ok:
        sys.exit('[PLAN] FAIL ' + msg)


def text(v, name, n):
    need(isinstance(v, str) and 0 < len(v) <= n, f'{name}: 1~{n}자 글이어야 함')
    need(not re.search(r'[<>]', v), f'{name}: 꺾쇠를 쓸 수 없음')
    need(not re.search(r'\d\s*만?\s*원|자본|보유 수량', v), f'{name}: 공개 페이지에 금액이나 자본을 쓸 수 없음')


def date(v, name):
    try:
        return D.date.fromisoformat(v)
    except (TypeError, ValueError):
        need(False, f'{name}: YYYY-MM-DD 날짜가 아님')


def price(v, name):
    need(type(v) in (int, float) and 100 <= v <= 50000, f'{name}: 가격이 아님 ({v})')


def check(p):
    for key in ('daily', 'weekly'):
        s = p[key]
        date(s['date'], key + '.date')
        need(s['verdict'] in VERDICTS, f'{key}.verdict: {VERDICTS} 중 하나여야 함')
        text(s['note'], key + '.note', 160)
    lv = p['daily']['levels']
    need(2 <= len(lv) <= 5, 'daily.levels: 2~5개')
    for k, side, act in lv:
        price(k, 'daily.levels')
        need(side in ('up', 'down'), 'daily.levels: up 또는 down')
        text(act, 'daily.levels', 24)
    need({x[1] for x in lv} == {'up', 'down'}, 'daily.levels: up과 down이 모두 있어야 함')
    date(p['levelsDate'], 'levelsDate')
    ks = [x[0] for x in p['levels']]
    need(3 <= len(ks) <= 8 and ks == sorted(set(ks), reverse=True), 'weekly.levels: 높은 가격부터 3~8개')
    need('전환' in p['levels'][0][1], 'weekly.levels: 첫 줄은 추세 전환 기준')
    for k, act in p['levels']:
        price(k, 'weekly.levels')
        text(act, 'weekly.levels', 24)
    need([v['name'] for v in p['views']] == ['1개월', '3개월'], 'views: 1개월, 3개월 순서')
    for v in p['views']:
        need(date(v['until'], 'until') > date(v['date'], 'views.date'), 'until이 작성일보다 뒤여야 함')
        need([r[0] for r in v['rows']] == ['상승', '횡보', '하락'], 'rows: 상승, 횡보, 하락 순서')
        need(sum(r[1] for r in v['rows']) == 100, f"{v['name']}: 확률 합계가 100이 아님")
        for r in v['rows']:
            text(r[2], 'rows', 24)


def main():
    need(len(sys.argv) > 1 and sys.argv[1] in ('daily', 'weekly', 'check'), 'daily, weekly, check 중 하나')
    mode, page = sys.argv[1], PAGE.read_text(encoding='utf-8')
    need(len(TAG.findall(page)) == 1, 'index.html에서 id="rev"를 찾지 못함')
    p = json.loads(PLAN.read_text(encoding='utf-8'))
    try:
        if mode != 'check':
            new = json.loads(pathlib.Path(sys.argv[2]).read_text(encoding='utf-8'))
            today = (D.datetime.now(D.timezone.utc) + D.timedelta(hours=9)).date()
            need(0 <= (today - date(new['date'], 'date')).days <= 1, f'date가 오늘({today}) 분석이 아님')
            need(new['date'] >= p[mode]['date'], '이미 더 새로운 분석이 있음')
            part = {k: new[k] for k in ('date', 'verdict', 'note')}
            if mode == 'daily':
                p['daily'] = {**part, 'levels': new['levels']}
            else:
                p['weekly'], p['levelsDate'], p['levels'] = part, new['date'], new['levels']
                p['views'] = [{'name': v['name'], 'date': new['date'], 'until': v['until'], 'rows': v['rows']} for v in new['views']]
        check(p)
    except (KeyError, IndexError, TypeError, ValueError, OSError) as e:
        need(False, f'입력 형식 오류: {type(e).__name__} {e}')
    if mode == 'check':
        need(json.loads(TAG.search(page)[2]) == p, 'index.html 사본이 plan.json과 다름')
    else:
        out = json.dumps(p, ensure_ascii=False, indent=1)
        PLAN.write_text(out + '\n', encoding='utf-8')
        PAGE.write_text(TAG.sub(lambda m: m[1] + out + m[3], page), encoding='utf-8')
    print(f"[PLAN] OK {mode} · 일봉 {p['daily']['date']} {p['daily']['verdict']} · 주봉 {p['weekly']['date']} {p['weekly']['verdict']}")


main()
