"""Compare historically installed 884 UI prefabs with current native graphs."""
import argparse, collections, hashlib, json, pathlib, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--work', required=True, type=pathlib.Path)
parser.add_argument('--selection', required=True, type=pathlib.Path)
args = parser.parse_args()
WORK = args.work.resolve()
assert WORK.parent == (ROOT / 'output/validation').resolve()
marker = json.loads((WORK / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))
assert marker['format'] == 1 and pathlib.Path(marker['repository']).resolve() == ROOT
sys.path.insert(0, str(ROOT / 'scripts'))
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from official_apk import Apk, UnityPy
from bind_current_unchanged_map14_prefab_graphs import graph


def sha(raw): return hashlib.sha256(raw).hexdigest()

selection_path = args.selection.resolve()
assert selection_path.is_relative_to((ROOT / 'output/validation').resolve())
selection = json.loads(selection_path.read_bytes())
assert selection['manifest'] == OfficialSource().version
dirty = set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
rows, histories, sources, seen = [], {}, {}, set()
for item in selection['remaining']:
    if not item['path'].endswith('.prefab') or item['path'] in dirty or item['path']+'.meta' in dirty: continue
    for h in item['historical']:
        if h['manifest'] != '884_156692' or h['sha256'] != item['sha256'] or h['receipt'] in dirty: continue
        history = histories.setdefault(h['receipt'], json.loads((ROOT / h['receipt']).read_bytes()))
        if history.get('manifest') != '884_156692': continue
        for prefab in history.get('native_recovery',{}).get('prefabs',[]):
            original = prefab.get('originalSource',{})
            if (not item['path'].endswith('/'+prefab['name']+'.prefab') or
                    original.get('manifest') != '884_156692' or item['path'] in seen): continue
            if sha((ROOT / item['path']).read_bytes()) != item['sha256']: continue
            seen.add(item['path']); rows.append(dict(path=item['path'], history=h['receipt'], prefab=prefab))
            identity = original['bundle_hash']
            if identity in sources: assert sources[identity].get('raw_sha256',sources[identity].get('bundle_sha256')) == original.get('raw_sha256',original.get('bundle_sha256'))
            sources[identity] = original

def download(item):
    identity, original = item
    path = WORK / (identity+'.bundle')
    url = original.get('url') or ('https://zhangjcsdl.leiting.com/patch/202610291150884/Android/DefaultPackage/'+identity+'.bundle')
    try:
        if path.exists():
            raw = path.read_bytes()
            assert sha(raw) == original.get('raw_sha256', original.get('bundle_sha256'))
            assert len(raw) == original.get('raw_size', original.get('bundle_size'))
            assert hashlib.md5(raw).hexdigest() == identity
            return identity, dict(path=str(path), sha256=sha(raw), url=url)
        response = requests.get(url, timeout=(15,60))
        response.raise_for_status()
        raw = response.content
        expected = original.get('raw_sha256', original.get('bundle_sha256'))
        size = original.get('raw_size', original.get('bundle_size'))
        if sha(raw) != expected or len(raw) != size or hashlib.md5(raw).hexdigest() != identity:
            return identity, dict(error='Historical official bundle hash or size mismatch', url=url)
        path.write_bytes(raw)
        return identity, dict(path=str(path), sha256=sha(raw), url=url)
    except Exception as exc:
        return identity, dict(error=str(exc), url=url)

with ThreadPoolExecutor(max_workers=6) as pool: downloaded = dict(pool.map(download, sources.items()))
print('Historical bundles obtained:', sum('path' in v for v in downloaded.values()), '/', len(downloaded), flush=True)
source = OfficialSource(); result = []; loaded = {}
with CurrentNativeApk(source.prepared_path/'native-conversion', source.version) as apk:
    for row in rows:
        prefab = row['prefab']; original = prefab['originalSource']; old = downloaded[original['bundle_hash']]
        if 'error' in old:
            result.append(dict(**row, status='historical unavailable', reason=old['error'])); continue
        try:
            path = old['path']
            if path not in loaded: loaded[path] = UnityPy.load(Apk.decode(pathlib.Path(path).read_bytes()))
            before = [o for o in loaded[path].objects if str(o.path_id) == original['path_id']]
            after = [o for o in apk.objects(original['bundle']) if str(o.path_id) == original['path_id']]
            if len(before) != 1 or len(after) != 1:
                result.append(dict(**row,status='missing or ambiguous object')); continue
            if before[0].assets_file.name.lower() != after[0].assets_file.name.lower():
                result.append(dict(**row,status='CAB changed')); continue
            same = graph(before[0]) == graph(after[0])
            result.append(dict(**row,status='same graph' if same else 'changed graph'))
        except Exception as exc:
            result.append(dict(**row,status='comparison error',reason=str(exc)))
        print(prefab['name'],result[-1]['status'],flush=True)
(WORK/'comparison.json').write_text(json.dumps(dict(downloads=downloaded, results=result),ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
print('RESULTS', dict(collections.Counter(x['status'] for x in result)),flush=True)
