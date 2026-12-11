#!/usr/bin/env python3
"""Affiliate SEO translations (2026 Affiliate SEO - Translation Request_translated.xlsx).

Builds IT / ES / FR / DE / KR copies of:
  partner/affiliate-resources/index.html  -> {lang}/partner/affiliate-resources/index.html   (tab: Partner Blog Section)
  old-design/affiliate-registration.html  -> old-design/{lang}/affiliate-registration.html  (tab: CPA Affiliate Program)
  old-design/pamm-trade.html              -> old-design/{lang}/pamm-trade.html              (tab: PAMM Trading)

Copy is taken verbatim from the sheet. Text not in the sheet is left as it is (English).
Usage: python3 scripts/build-affiliate-seo-langs.py [path/to/xlsx]
"""
import sys, re, json, html
from pathlib import Path
import openpyxl

ROOT = Path(__file__).resolve().parent.parent
XLSX = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / 'Downloads/2026 Affiliate SEO - Translation Request_translated.xlsx'

LANGS = [  # sheet column index (0-based), folder, html lang, og:locale
    (2, 'it', 'it', 'it_IT'), (3, 'es', 'es', 'es_ES'), (4, 'fr', 'fr', 'fr_FR'), (5, 'de', 'de', 'de_DE'), (6, 'kr', 'ko', 'ko_KR')]

PAGES = [
    dict(tab='Partner Blog Section (NEW PAGE)', src='partner/affiliate-resources/index.html',
         dst='{l}/partner/affiliate-resources/index.html', slug='partner/affiliate-resources', rel=('../../', '../../../')),
    dict(tab='CPA Affiliate Program', src='old-design/affiliate-registration.html',
         dst='old-design/{l}/affiliate-registration.html', slug='affiliate-registration', rel='wp'),
    dict(tab='PAMM Trading', src='old-design/pamm-trade.html',
         dst='old-design/{l}/pamm-trade.html', slug='pamm-trade', rel='wp'),
]

# Uppercase buttons in the page whose sheet row is in title case
UPPER = {'Join Affiliate Program', 'Explore Articles'}


def norm(s):
    s = html.unescape(s).replace('\xa0', ' ').replace(' ', ' ')
    s = s.replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"').replace('–', '-').replace('—', '-')
    return re.sub(r'\s+', ' ', s).strip().casefold()


def strip_tags(s):
    return re.sub(r'<[^>]+>', ' ', s)


def esc(s):
    return html.escape(s, quote=False)


def rows_for(ws):
    rows = []
    for r in ws.iter_rows(values_only=True):
        r = [None if c is None else str(c) for c in r[:7]]
        if r[0] and r[1]:
            rows.append(r)
    return rows


def replace_text(doc, en, tr, stats):
    """Replace every place whose visible text equals `en`. Returns new doc and count."""
    n_en, count = norm(en), 0
    head_end = doc.find('</head>')

    # 1) plain text nodes  >text<
    def tn(m):
        nonlocal count
        if norm(m.group(2)) == n_en:
            count += 1
            t = tr.upper() if (en in UPPER and m.group(2).strip().isupper()) else tr
            return m.group(1) + esc(t) + m.group(3)
        return m.group(0)
    body = doc[head_end:]
    body = re.sub(r'(>\s*)([^<>]+?)(\s*<)', tn, body)

    # 2) elements whose text (across inline tags) equals en: replace inner HTML
    if count == 0:
        def el(m):
            nonlocal count
            inner = m.group(3)
            if '<' in inner and norm(strip_tags(inner)) == n_en:
                count += 1
                return m.group(1) + esc(tr) + m.group(4)
            return m.group(0)
        for tag in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'li', 'a', 'button', 'span', 'label', 'td', 'th', 'strong', 'div']:
            body = re.sub(rf'(<({tag})\b[^>]*>)((?:(?!<{tag}\b).)*?)(</{tag}>)', el, body, flags=re.S)
            if count:
                break
    doc = doc[:head_end] + body

    # 3) JSON-LD strings (FAQ schema etc.)
    def ld(m):
        nonlocal count
        try:
            data = json.loads(m.group(2))
        except Exception:
            return m.group(0)
        hit = [0]
        def walk(o):
            if isinstance(o, dict):
                return {k: walk(v) for k, v in o.items()}
            if isinstance(o, list):
                return [walk(v) for v in o]
            if isinstance(o, str) and norm(strip_tags(o)) == n_en:
                hit[0] += 1
                return tr
            return o
        data = walk(data)
        if not hit[0]:
            return m.group(0)
        count += hit[0]
        return m.group(1) + json.dumps(data, ensure_ascii=False) + m.group(3)
    doc = re.sub(r'(<script[^>]*application/ld\+json[^>]*>)(.*?)(</script>)', ld, doc, flags=re.S)
    stats.append((count, en))
    return doc


def set_head(doc, title, desc, url, lang, locale):
    ea = lambda s: html.escape(s, quote=True)
    doc = re.sub(r'<title>.*?</title>', f'<title>{esc(title)}</title>', doc, count=1, flags=re.S)
    doc = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + ea(desc) + m.group(2), doc)
    for p in ['og:title', 'twitter:title']:
        doc = re.sub(rf'(<meta (?:property|name)="{p}" content=")[^"]*(")', lambda m: m.group(1) + ea(title) + m.group(2), doc)
    for p in ['og:description', 'twitter:description']:
        doc = re.sub(rf'(<meta (?:property|name)="{p}" content=")[^"]*(")', lambda m: m.group(1) + ea(desc) + m.group(2), doc)
    doc = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + url + m.group(2), doc)
    doc = re.sub(r'(<meta property="og:url" content=")[^"]*(")', lambda m: m.group(1) + url + m.group(2), doc)
    doc = re.sub(r'(<meta property="og:locale" content=")[^"]*(")', lambda m: m.group(1) + locale + m.group(2), doc)
    doc = re.sub(r'<html lang="[^"]*"', f'<html lang="{lang}"', doc, count=1)
    return doc


def fix_paths(doc, rel):
    if rel == 'wp':
        return re.sub(r'(["\'\s(,=])(wp-content|wp-includes)/', r'\1../\2/', doc)
    a, b = rel
    return re.sub(r'(["\'\s(,=])' + re.escape(a), lambda m: m.group(1) + b, doc)


def main():
    wb = openpyxl.load_workbook(XLSX)
    report = []
    for pg in PAGES:
        rows = rows_for(wb[pg['tab']])
        get = lambda key: next(r for r in rows if r[0].strip().lower() == key)
        content = [r for r in rows if r[0].startswith('Page Content')]
        content.sort(key=lambda r: -len(r[1]))  # longest first so short rows don't hit inside longer ones
        src = (ROOT / pg['src']).read_text()
        for col, folder, lang, locale in LANGS:
            doc = fix_paths(src, pg['rel'])
            url = get('page url')[col].strip()
            if not url.startswith(('http', '/')):  # e.g. "French Website"
                url = f'/{folder}/{pg["slug"]}/'
            if url.startswith('/'):
                url = 'https://www.startrader.com' + url
            doc = set_head(doc, get('title')[col].strip(), get('meta description')[col].strip(), url, lang, locale)
            stats = []
            for r in content:
                if r[col] and r[col].strip():
                    doc = replace_text(doc, r[1].strip(), r[col].strip(), stats)
            css = ''
            if pg['rel'] == 'wp':  # the theme title-cases headings; keep the sheet's own casing
                css += 'h1,h2,h3,a.green_btn.primary_button:not(header *){text-transform:none!important}'
            if lang == 'ko':  # Korean: break between words, not inside them
                css += 'body{word-break:keep-all;overflow-wrap:break-word}'
            if css:
                doc = doc.replace('</head>', f'<style id="i18n-fix">{css}</style>\n</head>', 1)
            out = ROOT / pg['dst'].format(l=folder)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(doc)
            miss = [en for c, en in stats if c == 0]
            report.append((pg['dst'].format(l=folder), len(stats) - len(miss), len(stats), miss))
    for dst, ok, tot, miss in report:
        print(f'{dst}: {ok}/{tot} rows placed')
        for m in miss:
            print('   MISSING:', m[:110].replace('\n', ' / '))


if __name__ == '__main__':
    main()
