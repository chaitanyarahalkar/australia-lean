"""Fetch the latest compilation of each title in force from the Federal Register of Legislation.

usage: python3 tools/frl_fetch.py src/frl/titles_inforce.jsonl src/frl COLLECTION [WORKERS]

For each principal title of COLLECTION (Constitution, Act, LegislativeInstrument) it reads the title's text page
(https://www.legislation.gov.au/<id>/latest/text), takes the links to the documents of the compilation (one per volume)
and stores each, gzipped, as src/frl/<collection>/<id>/document_<n>.html.gz, with meta.json (the version's URL).
A title already fetched is skipped.
"""
import gzip, json, os, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {'User-Agent': 'lean-au-law fetcher (research; low rate)'}

def get(url, tries=5):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except Exception as e:
            if k == tries - 1:
                raise
            time.sleep(2 * (k + 1))

def fetch(t, root):
    d = os.path.join(root, t['collection'], t['id'])
    if os.path.exists(os.path.join(d, 'meta.json')):
        return 'skip'
    page = get(f"https://www.legislation.gov.au/{t['id']}/latest/text").decode('utf-8', 'replace')
    links = sorted(set(re.findall(r'https://www\.legislation\.gov\.au/[^"#]*?/epub/OEBPS/document_(\d+)/document_\1\.html', page)), key=int)
    m = re.search(r'https://www\.legislation\.gov\.au/([^"#]*?/text/[^/"#]+)/epub/OEBPS/document_\d+/', page)
    if not m:
        os.makedirs(d, exist_ok=True)
        json.dump({'id': t['id'], 'name': t['name'], 'base': None, 'docs': []}, open(os.path.join(d, 'meta.json'), 'w'))
        return 'nodoc'
    base = 'https://www.legislation.gov.au/' + m.group(1)
    os.makedirs(d, exist_ok=True)
    for n in links:
        html = get(f"{base}/epub/OEBPS/document_{n}/document_{n}.html")
        with gzip.open(os.path.join(d, f'document_{n}.html.gz'), 'wb') as f:
            f.write(html)
    json.dump({'id': t['id'], 'name': t['name'], 'base': base, 'docs': [int(n) for n in links]},
              open(os.path.join(d, 'meta.json'), 'w'))
    return 'ok'

def main():
    titles = [json.loads(l) for l in open(sys.argv[1])]
    root, coll = sys.argv[2], sys.argv[3]
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    todo = [t for t in titles if t['collection'] == coll and t['isPrincipal']]
    if os.environ.get('FRL_REVERSE'):
        todo.reverse()
    done = 0
    def run(t):
        try:
            return fetch(t, root)
        except Exception as e:
            return f"error {t['id']} {e}"
    with ThreadPoolExecutor(workers) as ex:
        for r in ex.map(run, todo):
            done += 1
            if r.startswith('error') or r == 'nodoc':
                print(r, flush=True)
            if done % 200 == 0:
                print(f'{done}/{len(todo)}', flush=True)
    print('done', done)

if __name__ == '__main__':
    main()
