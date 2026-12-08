"""Read every cross-reference from the words of the parsed titles, and resolve it against the structure.

usage: python3 tools/frl_refs.py build src/frl/titles_all.jsonl

Reads build/{Constitution,Act,LegislativeInstrument}.jsonl (frl_parse.py) and writes build/refs.jsonl, one reference a
line:
  {src: [title, key, path], dst: [title, key, path] or [title, "", ""], words, level, res, why}
`res` is "ok" (the cited unit and subdivision exist and are in force), "missing_unit" (the title has no such unit, in
force or not), "missing_sub" (the unit exists, the subdivision does not), "inactive_unit" (the unit is recorded as
repealed, renumbered or moved in the title's amendment history), "inactive_title" (the title cited is repealed),
"level" (the level word does not fit the designation: "subsection 5(2)(a)").

A reference is read only where its target is certain: this law ("this Act", "this instrument" or no "of ..."), the
Constitution, a Schedule of this law, an Act named in full ("of the Crimes Act 1914"), the Criminal Code, or the Act an
instrument is made under where the instrument defines "Act". Words in quotation marks are not read (they quote other
words, as an amendment or a definition does). A reference in words that speak of the law as it stood ("as in force",
"before the commencement", "repealed", "former", ...) is resolved but marked `hist`, and is never a fault.
"""
import json, re, sys
from collections import defaultdict

NUM = r'\d+[A-Z]*(?:[-.]\d+[A-Z]*)*'
DES = r'\((?:\d+[A-Z]*|[a-z]{1,5}|[A-Z]{1,3})\)'
LEVELS = {
    'section': 0, 'sections': 0, 'regulation': 0, 'regulations': 0, 'rule': 0, 'rules': 0, 'clause': 0, 'clauses': 0,
    'subsection': 1, 'subsections': 1, 'subregulation': 1, 'subregulations': 1, 'subrule': 1, 'subrules': 1,
    'subclause': 1, 'subclauses': 1,
    'paragraph': 2, 'paragraphs': 2, 'subparagraph': 3, 'subparagraphs': 3,
    'sub-subparagraph': 4, 'sub-subparagraphs': 4,
}
LEVEL_RE = '|'.join(sorted(LEVELS, key=len, reverse=True))
# an absolute pinpoint: level word, unit number, designations
ABS = re.compile(r'\b(' + LEVEL_RE + r')\s+(' + NUM + r')((?:' + DES + r')*)(?![\w(])')
# a relative pinpoint: level word, designations only
REL = re.compile(r'\b(' + LEVEL_RE + r')\s+((?:' + DES + r')+)(?![\w(])')
# what follows a pinpoint and names its law
OF_RE = re.compile(r'^\s*(?:of|in|to)\s+(?:the\s+)?(.{0,200})', re.S)
HIST_WORDS = re.compile(r'\b(?:was|were|had been|has been) (?:continued|established|made|appointed|constituted|created|granted|given|issued|entered|paid|payable|imposed|registered|approved|declared|determined|lodged|served|done|in force)\b|as in force|as it (?:was|stood|existed)|before the commencement|immediately before|'
                        r'\brepeal|\bformer\b|\bold\b|\bprevious|\bas enacted|\bas originally|\btransitional|'
                        r'\bas made\b|\bcontinue[sd]? to apply|\bsaving|\bamendments? made by|\bamended by|'
                        r'\bas amended\b|\bas in effect|\bas then in force|\bpre-|\bprior to|\bat the time|\bafter the commencement|\bcommencement of (?:section|item|Part|Division|Schedule)|\bcontinuing\b|\bexisting\b', re.I)
# the rest of a list of pinpoints: ", 13 and 15", ", (b) or (c)", " to 15", " and 12(2)(a)"
LIST_TAIL = re.compile(r'^(?:\s*(?:,|and|or|to|and/or|,\s*and|,\s*or)\s*(?:(?:' + LEVEL_RE + r')\s+)?(?:' + NUM + r')?(?:' + DES + r')*)*')
# another law named in the same clause: a full Act name, "that Act", an abbreviation ("the VEA"), a Code, regulations
OTHER_LAW = re.compile(r"\b[A-Z][\w'’(),\- ]{2,120}? Act(?: \(No\. ?\d+\))? \d{4}\b|\bthat (?:Act|instrument|law|Code|Schedule|regulation|section)\b|"
                       r"\b(?:the|that) [A-Z][A-Za-z]*[A-Z]{1,}[A-Za-z]*\b|\bCriminal Code\b|\bConstitution\b|\b(?:the|those|these) [Rr]egulations\b|"
                       r"\bNational Law\b|\b(?:the|that) (?:old|new|amended|principal|repealed|former) (?:Act|law|regulations)\b|\bof the Act\b|"
                       r"\b[Pp]rincipal Act\b|\bby (?:omitting|inserting|adding|substituting|repealing|leaving out)\b|\b(?:[Ii]nsert|[Ss]ubstitute|[Oo]mit)\b|\bis amended\b|\bthe \d{4} Act\b|\b\d{4} (?:Act|Regulations|Rules)\b|\bState\b|\bTerritory law\b|\bConvention\b|\bAgreement\b|\bScheme\b|\bCode\b|\bSchedule\b|(?<!this )(?<!This )\bStandard\b|\bpublished by\b|\bAS(?:/NZS)? \d|\bISO\b|\bIEC\b|"
                       r"\bthe [A-Z][\w'’()\- ]{2,80}? Act\b(?! \d{4})|\b[A-Z][\w'’()\- ]{2,80}? (?:Regulations?|Rules?|Determination|Ordinance|Order) \d{4}\b|\bthe [A-Z]{2,}[A-Za-z]*\b")
CLAUSE_END = re.compile(r'[;:]|\.\s|—$')
QUOTE_RE = re.compile(r'[“"][^”"]*[”"]')


def desig_path(s):
    return '/'.join(re.findall(r'\(([^)]*)\)', s))


def desig_kind(d):
    """The level a designation's form shows: 1 subsection (digits), 2 paragraph (lower-case letters), 4 sub-subparagraph
    (capitals); None where the form does not tell (a roman numeral can be a paragraph or a subparagraph)."""
    if re.fullmatch(r'\d+[A-Z]*', d):
        return 1
    if re.fullmatch(r'[ivxl]+', d):
        return None
    if re.fullmatch(r'[a-z]+', d):
        return 2
    if re.fullmatch(r'[A-Z]+', d):
        return 4
    return None


def depth_of(path):
    return 0 if path == '' else path.count('/') + 1


def load(build):
    titles = {}
    for coll in ('Constitution', 'Act', 'LegislativeInstrument'):
        try:
            f = open(f'{build}/{coll}.jsonl')
        except FileNotFoundError:
            continue
        for line in f:
            r = json.loads(line)
            r['coll'] = coll
            r['byKey'] = {u['key']: u for u in r['units']}
            titles[r['id']] = r
    return titles


class Names:
    """Act names, longest first, to read "of the <name>" with the name in full."""

    def __init__(self, path, titles):
        self.by_name = {}
        for line in open(path):
            t = json.loads(line)
            n = norm_name(t['name'])
            prev = self.by_name.get(n)
            # one name, two titles: keep the one in force
            if prev is None or (t['status'] == 'InForce' and prev['status'] != 'InForce'):
                self.by_name[n] = t
        self.first = defaultdict(list)
        for n in self.by_name:
            self.first[n.split(' ')[0]].append(n)
        for k in self.first:
            self.first[k].sort(key=len, reverse=True)

    def match(self, s):
        """The Act whose name begins `s`, the longest such."""
        s = norm_name(s)
        w = s.split(' ')[0] if s else ''
        for n in self.first.get(w, []):
            if s.startswith(n) and (len(s) == len(n) or not s[len(n)].isalnum()):
                return self.by_name[n], n
        return None, None


def norm_name(s):
    s = s.replace('‑', '-').replace('\xa0', ' ').replace('’', "'")
    return re.sub(r'\s+', ' ', s).strip()


def enabling_act(title, names):
    """The Act an instrument (or Act) means by "the Act": its definition "Act means the X Act YYYY"."""
    for u in title['units']:
        for path, words in u['text']:
            if path and path.endswith('def:Act') or path == 'def:Act':
                t, _ = names.match(re.sub(r'^(?:means|has the meaning given by)\s+(?:the\s+)?', '', words))
                if t:
                    return t['id']
    # "Corporations Regulations 2001" is made under the Corporations Act 2001: the one Act in force whose name is the
    # instrument's name with "Act" for its kind of instrument
    m = re.match(r'^(.*?)\s+(?:Regulations|Rules|Regulation|By-laws|Ordinance)(?:\s+\(No\.\s*\d+\))?\s+\d{4}$', norm_name(title['name']))
    if m and title['coll'] == 'LegislativeInstrument':
        stem = m.group(1) + ' Act '
        hits = [t for n, t in names.by_name.items() if n.startswith(stem) and re.fullmatch(r'\d{4}', n[len(stem):])
                and t['status'] == 'InForce']
        if len(hits) == 1:
            return hits[0]['id']
    return None


def target_of(after, title, names, alias):
    """The law named after a pinpoint: (kind, title id, schedule key or None, words consumed)."""
    a = after.lstrip()
    if not re.match(r'^(of|in|to)\b', a):
        return ('this', title['id'], None, '')
    m = OF_RE.match(after)
    if not m:
        return None
    rest = m.group(1)
    if re.match(r'^(this|these)\s+(Act|instrument|Regulations?|Rules?|regulations|rules|Determination|Order|Code|Standard|By-laws|Ordinance)\b', rest):
        return ('this', title['id'], None, '')
    if re.match(r'^Constitution\b', rest):
        return ('const', 'C2004Q00685', None, 'the Constitution')
    if re.match(r'^Criminal Code\b(?! Act)', rest):
        return ('act', 'C2004A04868', 'sch', 'the Criminal Code')
    ms = re.match(r'^Schedule\s+(\d+[A-Z]*)\b(?:\s+(?:to|of)\s+(?:the\s+)?(.*))?', rest, re.S)
    if ms:
        sch = 'sch' + ms.group(1)
        if ms.group(2) is None or re.match(r'^(this|these)\b', ms.group(2)):
            return ('this', title['id'], sch, '')
        t, n = names.match(ms.group(2))
        if t:
            return ('act', t['id'], sch, n)
        if re.match(r'^Act\b', ms.group(2)) and alias:
            return ('act', alias, sch, 'the Act')
        return None
    if re.match(r'^Act\b(?!s)', rest):
        return ('act', alias, None, 'the Act') if alias else None
    t, n = names.match(rest)
    if t:
        return ('act', t['id'], None, n)
    return None


def resolve_unit(tt, key_num, sched, level_word, src_unit, in_sched_ctx):
    """The unit of title tt that a unit number names: in the Schedule named, or, for a clause or a reference from
    within a Schedule, that Schedule first, then the body."""
    cands = []
    if sched:
        cands.append(sched + '/' + key_num)
    else:
        if in_sched_ctx:
            cands.append(in_sched_ctx + '/' + key_num)
        cands.append(key_num)
    for k in cands:
        if k in tt['byKey']:
            return tt['byKey'][k]
    return None


def clause_of(w, start, end):
    """The clause of `w` around [start, end): from the last ';' or ':' before it to the next one after it."""
    a = max(w.rfind(';', 0, start), w.rfind(':', 0, start))
    b = len(w)
    m = CLAUSE_END.search(w, end)
    if m:
        b = m.start()
    return w[a + 1:start], w[end:b]


def ancestors(path):
    segs = path.split('/') if path else []
    return ['/'.join(segs[:i]) for i in range(len(segs))]


def sub_status(u, path):
    if path == '':
        return True
    return path in u['subs']


def main():
    build, names_path = sys.argv[1], sys.argv[2]
    titles = load(build)
    names = Names(names_path, titles)
    status_of = {}
    for line in open(names_path):
        t = json.loads(line)
        status_of[t['id']] = t['status']
    out = open(f'{build}/refs.jsonl', 'w')
    stats = defaultdict(int)
    for tid, title in titles.items():
        alias = enabling_act(title, names)
        # in the Constitution a bare number is always its own section: its words name "a State" and "this Constitution"
        # throughout, and name no other law by section
        other = (lambda _s: None) if title['coll'] == 'Constitution' else OTHER_LAW.search
        for u in title['units']:
            if u['status'] != 'inForce':
                continue
            sec_hist = bool(re.search(r'transitional|application|saving|repeal|validation|amendments? of', u['head'], re.I))
            texts = {}
            for path, words in u['text']:
                if path is not None:
                    texts.setdefault(path, words)
            # the words of the unit in other styles (lead-ins continued after a list, formulas, tables)
            marks = ' '.join(w.split('|', 1)[1] for p_, w in u['text']
                             if p_ is None and '|' in w and w.split('|', 1)[0] in ('#subsection2', '#BodyParagraph'))
            marks_other = bool(other(QUOTE_RE.sub(' ', marks))) if marks else False
            for path, words in u['text']:
                if path is None:
                    continue
                w = QUOTE_RE.sub(lambda m: ' ' * len(m.group(0)), words)
                lead = ' '.join(texts.get(a, '') for a in ancestors(path))
                lead_other = marks_other or bool(other(QUOTE_RE.sub(' ', lead)))
                hist = sec_hist or bool(HIST_WORDS.search(w)) or bool(HIST_WORDS.search(lead))
                for m in ABS.finditer(w):
                    lw, num, dess = m.group(1).lower(), m.group(2), m.group(3)
                    if LEVELS[lw] > 0 and not dess:
                        continue  # "paragraph 1": a numbered paragraph of a Schedule or a table, not read
                    tail_m = LIST_TAIL.match(w[m.end():])
                    tgt = target_of(w[m.end() + tail_m.end():], title, names, alias)
                    if tgt is None:
                        stats['skip_target'] += 1
                        continue
                    kind, ttid, sched, tname = tgt
                    if kind == 'this':
                        before, after_c = clause_of(w, m.start(), m.end())
                        if lead_other or other(before) or other(after_c):
                            stats['skip_other_law'] += 1
                            continue
                    words_q = (m.group(0) + (' of ' + tname if tname else '')).strip()
                    rec = {'src': [tid, u['key'], path], 'words': words_q, 'level': lw, 'hist': hist,
                           'ctx': w[max(0, m.start() - 100):m.end() + 140]}
                    tt = titles.get(ttid)
                    if tt is None:
                        if status_of.get(ttid) == 'Repealed':
                            rec.update(dst=[ttid, '', ''], res='inactive_title')
                            out.write(json.dumps(rec) + '\n')
                            stats['inactive_title'] += 1
                        else:
                            stats['skip_unparsed'] += 1
                        continue
                    if not tt['units']:
                        stats['skip_unparsed'] += 1
                        continue
                    if re.search(r'\([a-z]{1,4}\)\(\d', dess):
                        # a number under a letter ("(a)(7)"): numbering not of Australian drafting (a reprinted foreign
                        # list); not read
                        stats['skip_foreign_numbering'] += 1
                        continue
                    dpath = desig_path(dess)
                    lvl = LEVELS[lw]
                    # level word: a section-level word takes no designation; a subsection word ends with a subsection
                    # designation; a paragraph word does not end with one (only forms that tell are judged)
                    last = dpath.split('/')[-1] if dpath else ''
                    lk = desig_kind(last) if last else None
                    if lvl == 1 and lk is not None and lk != 1:
                        level_ok = False
                    elif lvl >= 2 and lk == 1:
                        level_ok = False
                    else:
                        level_ok = True
                    in_sched = u['sched'] if (kind == 'this' and u['sched'] and not sched) else None
                    tu = resolve_unit(tt, num, sched, lw, u, in_sched)
                    if tu is None and '.' in num and not dpath:
                        # "rule 9.04A.3": subrule 3 of rule 9.04A, in rules that number their subrules so
                        head_num, _, sub_num = num.rpartition('.')
                        tu2 = resolve_unit(tt, head_num, sched, lw, u, in_sched)
                        if tu2 is not None and re.fullmatch(r'\d+[A-Z]?', sub_num):
                            tu, dpath = tu2, sub_num
                    if kind == 'this' and title['coll'] == 'LegislativeInstrument' \
                            and lw.rstrip('s') not in ('regulation', 'subregulation', 'rule', 'subrule', 'clause', 'subclause') \
                            and not sched and (tu is None or tu['status'] != 'inForce' or not sub_status(tu, dpath)):
                        at = titles.get(alias) if alias else None
                        au = resolve_unit(at, num, None, lw, u, None) if at and at['units'] else None
                        if au is None:
                            stats['skip_instr_or_act'] += 1
                            continue
                        ttid, tt, tu, rec['words'] = alias, at, au, words_q + ' of the Act'
                    if tu is None:
                        rec.update(dst=[ttid, ((sched + '/') if sched else '') + num, dpath], res='missing_unit')
                    elif tu['status'] != 'inForce':
                        rec.update(dst=[ttid, tu['key'], ''], res='inactive_unit')
                    elif not sub_status(tu, dpath) and not tu['subs'] and any(
                            re.match(r'\s*(?:\(\w{1,6}\)|\d+[A-Z]?\.\d)', w.split('|', 1)[-1]) for _, w in tu['text']):
                        # the unit's words print designations but no subdivision was read from them: whether the one
                        # cited is there is not known
                        stats['skip_target_unparsed_subs'] += 1
                        continue
                    elif not sub_status(tu, dpath):
                        rec.update(dst=[ttid, tu['key'], dpath], res='missing_sub')
                    elif not level_ok:
                        rec.update(dst=[ttid, tu['key'], dpath], res='level')
                    else:
                        rec.update(dst=[ttid, tu['key'], dpath], res='ok')
                    stats[rec['res']] += 1
                    out.write(json.dumps(rec, ensure_ascii=False) + '\n')
                for m in REL.finditer(w):
                    lw, dess = m.group(1).lower(), m.group(2)
                    after = w[m.end() + LIST_TAIL.match(w[m.end():]).end():]
                    before, after_c = clause_of(w, m.start(), m.end())
                    if (lead_other or other(before)
                            or re.search(r'\b(?:of|from|in|to) (?:the|that|section|subsection|regulation|subregulation|rule|subrule|clause|subclause|Schedule|item|paragraph)\b', after_c)
                            or ABS.search(before[-60:])):
                        # the pinpoint may be relative to another unit named nearby ("paragraph 41GS(2)(b) or subparagraph (2A)(b)(ii)")
                        stats['skip_rel_ctx'] += 1
                        continue
                    if re.match(r'^\s*(of|in|to)\b', after) and not re.match(r'^\s*of\s+this\s+(section|regulation|rule|clause|subsection|subregulation|subrule|subclause)\b', after):
                        stats['skip_rel_of'] += 1
                        continue
                    if re.search(r'\([a-z]{1,4}\)\(\d', dess):
                        # a number under a letter ("(a)(7)"): numbering not of Australian drafting (a reprinted foreign
                        # list); not read
                        stats['skip_foreign_numbering'] += 1
                        continue
                    dpath = desig_path(dess)
                    lvl = LEVELS[lw]
                    if lvl == 0:
                        continue
                    segs = dpath.split('/')
                    cur = [] if path == '' else [s for s in path.split('/')]
                    cur = [s for s in cur if not s.startswith('def:')] if not any(s.startswith('def:') for s in segs) else cur
                    # the designations a relative pinpoint gives are the last of the path at its level
                    cands = []
                    if lvl == 1 or re.fullmatch(r'\d+[A-Z]*', segs[0]):
                        cands = [dpath]
                    else:
                        base = path.split('/') if path else []
                        # keep the levels above the pinpoint's own
                        for keep in range(len(base), -1, -1):
                            prefix = base[:keep]
                            cands.append('/'.join(prefix + segs))
                    found = next((c for c in cands if c in u['subs']), None)
                    if found is None and lvl >= 2:
                        # anywhere in the unit, at any depth, ending with these designations
                        tail = '/' + dpath
                        hits = [s for s in u['subs'] if s == dpath or s.endswith(tail)]
                        found = hits[0] if len(hits) == 1 else (hits[0] if hits else None)
                        if hits and len(hits) > 1:
                            stats['rel_ambiguous'] += 1
                    rec = {'src': [tid, u['key'], path], 'words': m.group(0), 'level': lw, 'hist': hist, 'rel': True,
                           'ctx': w[max(0, m.start() - 100):m.end() + 140]}
                    if found is None:
                        rec.update(dst=[tid, u['key'], cands[0] if cands else dpath], res='missing_sub')
                    else:
                        rec.update(dst=[tid, u['key'], found], res='ok')
                    stats['rel_' + rec['res']] += 1
                    out.write(json.dumps(rec, ensure_ascii=False) + '\n')
    print(dict(stats))


if __name__ == '__main__':
    main()
