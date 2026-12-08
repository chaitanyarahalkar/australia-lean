"""The rules each subdivision of the Constitution states, as `Norm`s, and the faults found in reading it.

usage: python3 tools/gen_rules.py build . data/readings/const.jsonl

The reading (data/readings/const.jsonl: one unit a line, {unit, items: [{path, rules}], faults}) is an input, as the
readings of the US model are. Each rule quotes its subdivision's words; a quote not found word for word in the
compilation is dropped (the rule is kept, with an empty quote), and so is a reference to a provision that does not
exist. Writes AuLaw/Rules/Const.lean (a `Coverage` per unit, with its theorems) and build/const_reading_faults.jsonl
(the faults found in reading, as candidates for the second reading).
"""
import hashlib, json, os, sys

sys.path.insert(0, os.path.dirname(__file__))
from gen_lean import lstr, ident  # noqa: E402

KINDS = {'duty', 'prohibition', 'permission', 'power', 'right', 'exemption', 'definition', 'penalty', 'effect',
         'establishment', 'appropriation', 'procedure', 'purpose', 'other'}
FKINDS = {'expired', 'staleName', 'contradiction', 'gap', 'impossibleRule', 'circular', 'conflictingDefinition',
          'invertedRule', 'wrongWord', 'missingWord', 'extraWord', 'punctuation', 'figureSlip'}


def unit_words(u):
    """The words of each subdivision of a unit, with the words that close a list (style subsection2 or BodyParagraph, or no style,
    such as "the High Court shall have original jurisdiction." after the paragraphs of section 75) given to the
    subdivision that opened the list."""
    words, last = {}, None
    for p, w in u['text']:
        if p is not None:
            words.setdefault(p, []).append(w)
            last = p
        elif last is not None and w.split('|', 1)[0] in ('#', '#subsection2', '#BodyParagraph'):
            words.setdefault(last.rpartition('/')[0] if '/' in last else '', []).append(w.split('|', 1)[1])
    return words


def main():
    build, root, readp = sys.argv[1], sys.argv[2], sys.argv[3]
    con = json.loads(open(f'{build}/Constitution.jsonl').readline())
    units = {u['key']: u for u in con['units']}
    reading = [json.loads(l) for l in open(readp)]
    ns = 'AuLaw.Rules.Const'
    lines = ['import AuLaw.Kernel.Norm', 'import AuLaw.Const.Index', '', f'namespace {ns}', 'open AuLaw AuLaw.Const', '']
    covs = []
    stats = {'rules': 0, 'quotes_dropped': 0, 'refs_dropped': 0, 'items': 0}
    faults = []

    def loc(key, path):
        u = units[key]
        if path == '':
            return f'⟨{ident(key)}, "", none⟩'
        return f'⟨{ident(key)}, {lstr(path)}, some {u["subs"].index(path)}⟩'

    for r in reading:
        key = r['unit']
        u = units.get(key)
        if not u or u['status'] != 'inForce':
            continue
        words = unit_words(u)
        order = []
        for p, _ in u['text']:
            if p is not None and p not in order:
                order.append(p)
        given = {it['path']: it for it in r['items']}
        items = []
        for p in order:
            it = given.get(p, {'rules': []})
            norms = []
            for n in it['rules']:
                q = n.get('quote', '')
                if q and not any(q in w for w in words[p]):
                    q = ''
                    stats['quotes_dropped'] += 1
                refs = []
                for x in n.get('refs', []) or []:
                    k, pp = x.get('unit', ''), x.get('path', '')
                    if k in units and units[k]['status'] == 'inForce' and (pp == '' or pp in units[k]['subs']):
                        refs.append(loc(k, pp))
                    else:
                        stats['refs_dropped'] += 1
                kind = n.get('kind') if n.get('kind') in KINDS else 'other'
                lst = lambda xs: '[' + ', '.join(lstr(str(x)) for x in (xs or [])) + ']'
                norms.append(f'⟨.{kind}, {lstr(n.get("who", ""))}, {lstr(n.get("what", ""))}, {lst(n.get("cond"))}, {lst(n.get("exc"))}, '
                             f'{lstr(n.get("when", "") or "")}, {lstr(n.get("amt", "") or "")}, {lstr(n.get("scope", "") or "")}, [{", ".join(refs)}], {lstr(q)}⟩')
                stats['rules'] += 1
                stats.setdefault('by_kind', {}).setdefault(kind, 0)
                stats['by_kind'][kind] += 1
            items.append(f'    ⟨{loc(key, p)}, [{", ".join(norms)}], true⟩')
            stats['items'] += 1
        worded = ', '.join('none' if p == '' else f'some {u["subs"].index(p)}' for p in order)
        name = 'c_' + key.replace('/', '_')
        lines.append(f'noncomputable def {name} : Coverage :=\n  ⟨{ident(key)}, [\n' + ',\n'.join(items) + f'],\n    [{worded}]⟩')
        covs.append(name)
        for f in r.get('faults', []):
            p = f.get('path', '')
            if f.get('kind') not in FKINDS or p not in words or not any(f.get('words', '') in w for w in words[p]) or not f.get('words'):
                continue
            fid = 'R' + hashlib.sha1(f'{key}|{p}|{f["kind"]}|{f["words"]}'.encode()).hexdigest()[:11]
            faults.append({'id': fid, 'kind': f['kind'], 'site': ['C2004Q00685', key, p], 'words': f['words'], 'why': f['why'],
                           'evidence': 'reading', 'basis': 'reading', 'note': f['why'], 'dst': ['', '', ''],
                           'text': ' '.join(words[p])[:1500], 'unit_head': u['head']})
    lines += ['', f'noncomputable def all : List Coverage := [{", ".join(covs)}]',
              '/-- Every rule sits on a subdivision of its unit that exists, and every provision a rule relies on exists. -/',
              'theorem all_ok : all.all Coverage.ok = true := by decide +kernel',
              '/-- Every subdivision with words of its own has its item, in order. -/',
              'theorem all_complete : all.all Coverage.complete = true := by decide +kernel', '', f'end {ns}', '']
    os.makedirs(f'{root}/AuLaw/Rules', exist_ok=True)
    open(f'{root}/AuLaw/Rules/Const.lean', 'w').write('\n'.join(lines))
    with open(f'{build}/const_reading_faults.jsonl', 'w') as fh:
        for f in faults:
            fh.write(json.dumps(f, ensure_ascii=False) + '\n')
    stats['units'] = len(covs)
    stats['reading_faults'] = len(faults)
    json.dump(stats, open(f'{build}/rules_stats.json', 'w'), indent=1)
    print(stats)


if __name__ == '__main__':
    main()
