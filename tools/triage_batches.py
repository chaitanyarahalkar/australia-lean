"""Write the candidates for review in batches, each with what a reader needs to judge it.

usage: python3 tools/triage_batches.py build OUTDIR PREFIX SIZE [--coll Act|LegislativeInstrument] [--skip data/verify/triage.jsonl]
"""
import json, os, re, sys

build, outdir, prefix, size = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
coll = sys.argv[sys.argv.index('--coll') + 1] if '--coll' in sys.argv else None
skip = set()
if '--skip' in sys.argv:
    p = sys.argv[sys.argv.index('--skip') + 1]
    if os.path.exists(p):
        skip = {json.loads(l)['id'] for l in open(p)}
titles = {}
for c in ('Constitution', 'Act', 'LegislativeInstrument'):
    for l in open(f'{build}/{c}.jsonl'):
        r = json.loads(l)
        r['byKey'] = {u['key']: u for u in r['units']}
        titles[r['id']] = r
rows = []
for l in open(f'{build}/candidates.jsonl'):
    c = json.loads(l)
    if c['id'] in skip:
        continue
    t = titles[c['site'][0]]
    if coll == 'Act' and not (c['site'][0].startswith('C')):
        continue
    if coll == 'LegislativeInstrument' and not c['site'][0].startswith('F'):
        continue
    item = {'id': c['id'], 'kind': c['kind'], 'claim': c['note'], 'citing': c['citation'], 'citing_unit_heading': c.get('unit_head', ''),
            'words': c['words'] if c['evidence'] != 'parens' else '', 'text': c.get('text', '')[:1500], 'context': c.get('ctx', '')[:600]}
    d = c.get('dst') or ['', '', '']
    tt = titles.get(d[0])
    if c['evidence'] == 'notAmong' and tt:
        num = d[1].split('/')[-1]
        lead = re.match(r'\d*', num).group(0)
        near = [k for k in tt['byKey'] if re.match(r'\d*', k.split('/')[-1]).group(0) == lead and k.split('/')[:-1] == d[1].split('/')[:-1]]
        item['target_title'] = tt['name']
        item['target_units_with_same_number_stem'] = [(k, tt['byKey'][k]['status'], tt['byKey'][k]['head'][:60]) for k in near][:30]
        item['target_history_mentions'] = [f'{k}: {v}' for k, v in tt['hist'].items() if re.search(r'\b' + re.escape(num) + r'\b', k)][:10]
    elif c['evidence'] == 'missing' and tt:
        u = tt['byKey'][d[1]]
        item['target_title'] = tt['name']
        item['target_unit'] = d[1] + ' ' + u['head'][:80]
        item['target_unit_subdivisions'] = u['subs'][:80]
    elif c['evidence'] == 'inactive' and tt:
        item['target_title'] = tt['name']
        item['target_status'] = tt['byKey'][d[1]]['status']
        num = d[1].split('/')[-1]
        item['target_history_mentions'] = [f'{k}: {v}' for k, v in tt['hist'].items() if re.search(r'\b' + re.escape(num) + r'\b', k)][:10]
    elif c['evidence'] == 'inactive_title':
        item['target_title'] = c.get('dst_name', '') + ' (recorded as repealed on the Federal Register of Legislation)'
    elif c['evidence'] == 'duplicate':
        u = t['byKey'][c['site'][1]]
        item['unit_words_in_order'] = [f'({p})  {w[:160]}' if p is not None else f'[{w}]' for p, w in u['text']][:120]
    rows.append(item)
os.makedirs(outdir, exist_ok=True)
for i in range(0, len(rows), size):
    with open(os.path.join(outdir, f'{prefix}{i // size:02d}.jsonl'), 'w') as f:
        for r in rows[i:i + size]:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
print(len(rows), 'in', (len(rows) + size - 1) // size, 'batches')
