"""The words of chosen units of the tax Acts, from the official HTML, for the reading that looks for loopholes.

usage: python3 tools/loophole_shards.py src/frl OUTDIR

Writes OUTDIR/<shard>.txt (the units of each shard, in order: the heading line "=== <Act> s <key>: <heading>", then each
paragraph on its own line as printed, designations included; a table row as its cells joined by " | ") and
OUTDIR/units.jsonl (one line a unit: act, key, heading, text), against which the quotes of the reading are checked.
Notes, examples and the endnotes are kept out of the text the reading sees only where they are notes to the reader
(class notetext and similar); a note is not law, but it is shown, marked "Note:", because it tells the reading what
the drafter meant.
"""
import gzip, glob, html, json, os, re, sys

ACTS = {'C2004A05138': 'ITAA 1997', 'C1936A00027': 'ITAA 1936', 'C2004A00446': 'GST Act', 'C2004A03280': 'FBTAA'}

# the shards: (name, act, test on the unit key)
SHARDS = [
    ('s1_partiva_div7a', 'C1936A00027', lambda k: re.match(r'^(177[A-R]+|109[A-Z]{1,2})$', k)),
    ('s2_trusts', 'C1936A00027', lambda k: re.match(r'^(9[5-9]|10[0-2])[A-Z]*$', k)),
    ('s3_small_business_psi', 'C2004A05138', lambda k: k.split('-')[0] in {'152', '328', '84', '85', '86', '87', '35'} and '-' in k),
    ('s4_cgt', 'C2004A05138', lambda k: k.split('-')[0] in {'104', '118'} and '-' in k),
    ('s5_super', 'C2004A05138', lambda k: k.split('-')[0] in {'290', '291', '292', '293', '294', '295'} and '-' in k),
    ('s6_hybrid_gst_fbt', None, None),  # three Acts: see below
    ('s7_thin_cap', 'C2004A05138', lambda k: k.split('-')[0] == '820' and '-' in k),
]
S6 = [('C2004A05138', lambda k: k.split('-')[0] == '832' and '-' in k),
      ('C2004A00446', lambda k: k.split('-')[0] in {'38', '40', '165'} and '-' in k),
      ('C2004A03280', lambda k: re.match(r'^58[A-Z]+$', k))]

ENDNOTES = re.compile(r'class="(?:ENotesHeading1|ENoteTTi|ENotesHeading2)"')
UNIT_HEAD = re.compile(r'^(\d+(?:-\d+)?[A-Z]*)\s+(.*)$')


def flat(fragment):
    s = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', fragment))).strip()
    return re.sub(r'(\d) ?[-\u2011] ?(\d)', r'\1-\2', s.replace('\u2011', '-'))


def table_rows(m):
    rows = []
    for tr in re.findall(r'<tr\b.*?</tr>', m.group(0), re.S):
        cells = [flat(c) for c in re.findall(r'<t[dh]\b.*?</t[dh]>', tr, re.S)]
        if any(cells):
            rows.append(' | '.join(cells))
    return '<p>' + '</p><p>'.join(html.escape(r) for r in rows) + '</p>'


def text_of(fragment):
    fragment = re.sub(r'<table\b.*?</table>', table_rows, fragment, flags=re.S)
    s = re.sub(r'<(?:br|/p|/tr|/h\d)[^>]*>', '\n', fragment)
    s = re.sub(r'</t[dh]>', ' | ', s)
    s = html.unescape(re.sub(r'<[^>]+>', '', s)).replace('‑', '-').replace('\xa0', ' ')
    lines = [re.sub(r'[ \t]+', ' ', x).strip(' |') for x in s.split('\n')]
    lines = [re.sub(r'(\d) - (\d)', r'\1-\2', x) for x in lines]
    return [x for x in lines if x.strip()]


def units_of(src, tid):
    raw = ''
    for f in sorted(glob.glob(f'{src}/Act/{tid}/document_*.html.gz'), key=lambda p: int(re.search(r'_(\d+)\.html', p).group(1))):
        raw += gzip.open(f, 'rt').read()
    m = ENDNOTES.search(raw)
    if m:
        raw = raw[:m.start()]
    # each unit starts at a section heading (ActHead5, or h5 in older compilations); it ends at the next heading of any
    # level (a Division, Subdivision or Part heading starts a new run of text)
    heads = list(re.finditer(r'<(p|h\d)\b[^>]*class="ActHead5"[^>]*>|<h5\b[^>]*>', raw))
    stops = [m.start() for m in re.finditer(r'<(p|h\d)\b[^>]*class="ActHead[1-5]"[^>]*>|<h[1-5]\b[^>]*>', raw)]
    out = []
    for i, h in enumerate(heads):
        end = next((s for s in stops if s > h.start()), len(raw))
        lines = text_of(raw[h.start():end])
        if not lines:
            continue
        mm = UNIT_HEAD.match(lines[0])
        if not mm:
            continue
        out.append({'act': tid, 'key': mm.group(1), 'heading': mm.group(2), 'text': lines[1:]})
    return out


def main():
    src, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    cache = {tid: units_of(src, tid) for tid in ACTS}
    allu = open(f'{outdir}/units.jsonl', 'w')
    written = set()
    for name, tid, test in SHARDS:
        parts = S6 if name.startswith('s6') else [(tid, test)]
        lines, n, w = [], 0, 0
        for t, f in parts:
            for u in cache[t]:
                if f(u['key']):
                    lines.append(f'=== {ACTS[t]} s {u["key"]}: {u["heading"]}')
                    lines += u['text']
                    lines.append('')
                    n += 1
                    w += sum(len(x.split()) for x in u['text'])
                    if (t, u['key']) not in written:
                        written.add((t, u['key']))
                        allu.write(json.dumps(u, ensure_ascii=False) + '\n')
        open(f'{outdir}/{name}.txt', 'w').write('\n'.join(lines))
        print(name, n, 'units', w, 'words')


if __name__ == '__main__':
    main()
