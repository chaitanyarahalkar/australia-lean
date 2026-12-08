"""Parse the compilations fetched by frl_fetch.py into the structure of each title.

usage: python3 tools/frl_parse.py src/frl build [COLLECTION ...]

The compilations of the Federal Register of Legislation carry the Office of Parliamentary Counsel's Word styles as HTML
classes: `ActHead5` begins a section (regulation, rule, clause: a "unit" here), `subsection`, `paragraph`,
`paragraphsub`, `paragraphsub-sub` its subdivisions, `Definition` a defined term, `ActHead1` a Chapter or a Schedule.
The structure stops at the endnotes (`ENotesHeading1`); from the endnotes' amendment history ("Provision affected" /
"How affected") it takes the provisions whose last entry repeals them, which the compiled text no longer prints.

Output: build/<collection>.jsonl, one title a line:
  {id, name, coll, units: [{key, num, sched, head, status, subs: [[path, status]], text: [[path, words]]}],
   hist: {provision label: last action}}
A unit's key is its number ("51", "12-5"), or "sch<N>/<num>" in a Schedule. A subdivision path joins designations with
"/" ("2/a/i"); a defined term is "def:<term>" under the subdivision that defines it.
"""
import gzip, html, json, os, re, sys

P_RE = re.compile(r'<(p|tr|h[1-9])\b([^>]*)>(.*?)</\1>', re.S)
CLASS_RE = re.compile(r'class="([^"]*)"')
TAG_RE = re.compile(r'<[^>]+>')
ORD = {'first': '1', 'second': '2', 'third': '3', 'fourth': '4', 'fifth': '5', 'sixth': '6', 'seventh': '7',
       'eighth': '8', 'ninth': '9', 'tenth': '10', 'eleventh': '11', 'twelfth': '12'}

def clean(s):
    s = html.unescape(TAG_RE.sub('', s))
    return s.replace('‑', '-').replace('\xa0', ' ').replace('​', '')

def norm_ws(s):
    return re.sub(r'\s+', ' ', s).strip()

def bold_italic_term(raw):
    m = re.search(r'<span style="[^"]*font-weight:bold[^"]*font-style:italic[^"]*">(.*?)</span>', raw, re.S)
    return norm_ws(clean(m.group(1))) if m else None

KNOWN_CLS = {'subsection', 'Subsection', 'R1', 'R2', 'paragraph', 'P1', 'Pa', 'paragraphsub', 'P2', 'paragraphsub-sub', 'P3',
             'Definition', 'definition', 'subsection2', 'BodyParagraph'}
DES_SUB = re.compile(r'^\((\d+[A-Z]*)\.?\)\s*')
DES_PARA = re.compile(r'^\(([a-z]{1,4})\.?\)\s*')
DES_SUBPARA = re.compile(r'^\(([ivxlc]+[a-z]{0,2})\.?\)\s*')
DES_SSP = re.compile(r'^\(([A-Z]{1,3})\.?\)\s*')
DES_ANY = re.compile(r'^\(([0-9A-Za-z]{1,8})\.?\)\s*')

def sched_key(t):
    t = norm_ws(t)
    m = re.match(r'^Schedule\s+(\d+[A-Z]*)', t)
    if m:
        return 'sch' + m.group(1)
    m = re.match(r'^(First|Second|Third|Fourth|Fifth|Sixth|Seventh|Eighth|Ninth|Tenth|Eleventh|Twelfth)\s+Schedule', t, re.I)
    if m:
        return 'sch' + ORD[m.group(1).lower()]
    if re.match(r'^(The\s+)?Schedule\b', t, re.I):
        return 'sch'
    return None

NOTES_START = {'ENotesHeading1', 'ENoteNo', 'NotesSection', 'TableOfActsHead', 'ENotesHeading2', 'ENotesText',
               'EndNotes', 'TableENotesHeading', 'TableOfStatRules', 'TableOfAmendHead', 'CharENotesHeading'}

def container_key(t):
    k = sched_key(t)
    if k:
        return k
    t = norm_ws(t)
    if re.match(r'^(Chapter|CHAPTER)\b', t) or not t:
        return None
    if re.match(r'^Dictionary\b', t, re.I):
        return 'dict'
    w = re.findall(r'[A-Za-z0-9]+', t.split('—')[0])
    return 'x-' + '-'.join(w[:4]).lower() if w else None

UNIT_NUM = re.compile(r'^\s*(\d+[A-Z]*(?:[-.]\d+[A-Z]*)*)\b')

def parse_title(d):
    meta = json.load(open(os.path.join(d, 'meta.json')))
    units, hist = [], {}
    cur = None
    sched = 'cc' if meta['id'] == 'C2004Q00685' else None  # the covering clauses precede Chapter I
    in_notes = False
    in_hist = False
    amend = False
    hist_rows = []
    for n in meta['docs']:
        x = gzip.open(os.path.join(d, f'document_{n}.html.gz')).read().decode('utf-8', 'replace')
        # strip the table of contents: it precedes the first heading with navPoint
        for m in P_RE.finditer(x):
            tag, attrs, raw = m.groups()
            cm = CLASS_RE.search(attrs)
            cls = cm.group(1) if cm else ''
            if tag[0] == 'h' and not cls:
                cls = 'ActHead' + tag[1]  # older compilations: the heading levels as HTML headings
            if tag == 'tr':
                cells = [norm_ws(clean(c)) for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', raw, re.S)]
                if cells and cells[0].startswith('Provision affected'):
                    in_hist = True
                    hist_rows.append(None)
                elif in_hist:
                    hist_rows.append(cells)
                continue
            if cls in NOTES_START:
                in_notes = True
                cur = None
                continue
            if in_notes:
                continue
            if cls.startswith('TOC'):
                continue
            text = clean(raw)
            if cls in ('ActHead6', 'ActHead9', 'ItemHead'):
                # a Schedule of amendments of other laws: its items and the words they insert are not this law's units
                amend = True
                cur = None
                continue
            if cls in ('Scheduletitle', 'SchedHead', 'ScheduleHeading') or cls == 'ActHead1' or cls == 'ActHead2' and sched_key(text):
                sched = container_key(text)  # a Chapter ends any Schedule
                amend = False
                cur = None
                continue
            if amend:
                continue
            if cls in ('ActHead2', 'ActHead3', 'ActHead4'):
                cur = None
                continue
            if cls in ('HR', 'ActHead5') or (cls not in ('TOC5', 'TOC6') and 'class="CharSectno"' in raw and '_Toc' in raw):
                head = norm_ws(text)
                mm = UNIT_NUM.match(head)
                if not mm or cls != 'HR' and 'id="navPoint' not in attrs and '_Toc' not in raw:
                    cur = None
                    continue
                num = mm.group(1)
                key = (sched + '/' if sched else '') + num
                cur = {'key': key, 'num': num, 'sched': sched or '', 'head': head[len(num):].strip(), 'status': 'inForce',
                       'subs': [], 'text': [], 'st': {'sub': '', 'para': None, 'sp': None, 'def': None}}
                units.append(cur)
                continue
            if cur is None:
                continue
            st = cur['st']
            t = norm_ws(text)
            if not t:
                continue
            path = None
            new = True  # the words print a designation (or a defined term) of their own
            # subrules numbered inline after their rule ("9.04A.1 A requirement ...", the High Court Rules): subsection 1
            mi = re.match(re.escape(cur['num']) + r'\.(\d+[A-Z]?)\s+(?=\S)', t)
            if mi and not cls.startswith(('TOC', 'Table', 'note', 'Note')):
                cls, t = 'subsection', '(' + mi.group(1) + ') ' + t[mi.end():]
            # a subsection in a style of its own ("Sshssh0": "(2) For subsection (1), ...")
            elif (DES_SUB.match(t) and cls not in KNOWN_CLS and not cls.startswith(('TOC', 'Table', 'note', 'Note', 'Formula'))
                    and cls not in ('Penalty', 'SubsectionHead', 'notetext', 'subsection2', 'BodyParagraph')):
                cls = 'subsection'
            if cls in ('subsection', 'Subsection', 'R1', 'R2'):
                m2 = DES_SUB.match(t)
                if m2:
                    st.update(sub=m2.group(1), para=None, sp=None, defn=None)
                    st['def'] = None
                    path = m2.group(1)
                    t = t[m2.end():]
                else:
                    st['def'] = None
                    st['para'] = None
                    st['sp'] = None
                    path = st['sub']
                    new = False
            elif cls in ('paragraph', 'P1', 'Pa') and DES_SUB.match(t):
                # a subsection set in the paragraph style
                m2 = DES_SUB.match(t)
                st.update(sub=m2.group(1), para=None, sp=None, defn=None)
                st['def'] = None
                path = m2.group(1)
                t = t[m2.end():]
            elif cls in ('paragraph', 'P1', 'Pa'):
                m2 = DES_PARA.match(t) or DES_ANY.match(t)
                if not m2:
                    continue
                dz = m2.group(1)
                prev = st['para'].rsplit('/', 1)[-1] if st['para'] else None
                if (st['para'] and re.fullmatch(r'[ivx]+', dz) and not re.fullmatch(r'[ivx]+', prev)
                        and not (len(dz) == 1 and len(prev) == 1 and ord(dz) == ord(prev) + 1)
                        and not (dz in ('i', 'ia') and prev.startswith('h'))  # (i) after (h) or (ha): the next paragraph
                        and (dz == 'i' or st['sp'])):
                    # a roman numeral in the paragraph style, after a lettered paragraph it does not follow: a subparagraph
                    path = st['para'] + '/' + dz
                    st['sp'] = path
                    cur['subs'].append(path)
                    cur['text'].append([path, t[m2.end():]])
                    continue
                base = st['def'] or st['sub']
                path = (base + '/' if base else '') + m2.group(1)
                st['para'] = path
                st['sp'] = None
                t = t[m2.end():]
            elif cls in ('paragraphsub', 'P2'):
                m2 = DES_SUBPARA.match(t) or DES_ANY.match(t)
                if not m2:
                    continue
                if not st['para']:
                    # the subparagraph style with no paragraph above it (as the roman paragraphs of older Acts are
                    # set): a paragraph of the subsection
                    base = st['def'] or st['sub']
                    path = (base + '/' if base else '') + m2.group(1)
                    st['para'] = path
                    st['sp'] = None
                else:
                    path = st['para'] + '/' + m2.group(1)
                    st['sp'] = path
                t = t[m2.end():]
            elif cls in ('paragraphsub-sub', 'P3'):
                m2 = DES_SSP.match(t) or DES_ANY.match(t)
                if not m2:
                    continue
                parent = st['sp'] or st['para']
                if not parent:
                    continue
                path = parent + '/' + m2.group(1)
                t = t[m2.end():]
            elif cls in ('subsection2', 'BodyParagraph'):
                cur['text'].append([None, '#' + cls + '|' + t])
                st['para'] = None
                st['sp'] = None
                continue
            elif cls in ('Definition', 'definition'):
                term = bold_italic_term(raw)
                if not term:
                    continue
                term = term.replace('/', '∕')
                path = (st['sub'] + '/' if st['sub'] else '') + 'def:' + term
                st['def'] = path
                st['para'] = None
                st['sp'] = None
            else:
                # words of another style (a penalty, a formula, a note, a table): a mark in the sequence, so that a
                # designation used again after it is not read as the same list
                if not cls.startswith('TOC'):
                    cur['text'].append([None, '#' + cls + '|' + t[:400]])
                    st['para'] = None
                    st['sp'] = None
                    if cls == 'Penalty':
                        st['def'] = None
                continue
            if path != '' and new:
                cur['subs'].append(path)
            cur['text'].append([path, t])
    for u in units:
        u.pop('st', None)
    # amendment history: provision label -> last action; unit key -> last action
    label = None
    hsched = None
    hunits = {}
    for cells in hist_rows:
        if cells is None:
            label = None
            hsched = None
            continue
        if len(cells) < 2:
            continue
        a, b = cells[0], cells[1]
        a = re.sub(r'\.{2,}.*$', '', a).strip()
        if a:
            label = a
            m = re.match(r'^(Schedule|Sch\.?|The Schedule)\s*(\d+[A-Z]*)?$', a)
            if m:
                hsched = 'sch' + (m.group(2) or '')
        if label and b:
            acts = re.findall(r'\b(ad|am|rs|rep|renum|exp|reloc|ed|mod)\b', b)
            if acts:
                hist[label] = acts[-1]
                m = re.match(r'^(s|S|ss|r|reg|regs|rule|c|cl|Cl|art)\.?\s+(\d+[A-Z]*(?:[-.]\d+[A-Z]*)*)$', label.replace('\u2011', '-'))
                if m:
                    hunits[(hsched + '/' if hsched else '') + m.group(2)] = acts[-1]
    keys = {}
    for u in units:
        if u['key'] in keys:
            keys[u['key']] += 1
            u['dup_of'] = u['key']
            u['key'] = u['key'] + '~' + str(keys[u['key']])
        else:
            keys[u['key']] = 1
    for k, a in hunits.items():
        if k not in keys and a in ('rep', 'renum', 'reloc', 'exp'):
            num = k.split('/')[-1]
            units.append({'key': k, 'num': num, 'sched': k[:-len(num) - 1] if '/' in k else '', 'head': '',
                          'status': {'rep': 'repealed', 'renum': 'renumbered', 'reloc': 'transferred', 'exp': 'repealed'}[a],
                          'subs': [], 'text': [], 'from_hist': True})
    return {'id': meta['id'], 'name': meta['name'], 'base': meta['base'], 'units': units, 'hist': hist}

def main():
    src, out = sys.argv[1], sys.argv[2]
    colls = sys.argv[3:] or ['Constitution', 'Act', 'LegislativeInstrument']
    os.makedirs(out, exist_ok=True)
    for coll in colls:
        root = os.path.join(src, coll)
        if not os.path.isdir(root):
            continue
        n = 0
        with open(os.path.join(out, coll + '.jsonl'), 'w') as f:
            for tid in sorted(os.listdir(root)):
                d = os.path.join(root, tid)
                if not os.path.exists(os.path.join(d, 'meta.json')):
                    continue
                r = parse_title(d)
                r['coll'] = coll
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
                n += 1
        print(coll, n)

if __name__ == '__main__':
    main()
