"""Bind the installed report split to the matching current native prefab hierarchy."""
import argparse, hashlib, json, re, subprocess
from pathlib import Path
from bind_current_unchanged_map14_prefab_graphs import graph
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource

HISTORY = 'assets/reference/battle-hud/all-player-report-window-source-manifest.json'
TARGET = 'unity/Assets/Game/Resources/Combat/BattleReport/FightEndReportSplit.prefab'
RECEIPT = 'assets/reference/battle-hud/current-result-report-split-source-manifest.json'

def sha(raw): return hashlib.sha256(raw).hexdigest()

def bind(work):
    work = work.resolve(); assert work.parent == (ROOT/'output/validation').resolve()
    marker = json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    assert not (ROOT/RECEIPT).exists()
    dirty = set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0')); inputs = {}
    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT/path).read_bytes(); inputs[path] = sha(raw); return raw
    history = json.loads(read(HISTORY)); original = history['split']['source']; assert original['manifest'] == '884_156692'
    payload, meta = read(TARGET), read(TARGET+'.meta')
    assert history['split']['native']['path'] == TARGET
    assert history['split']['native']['sha256'] in (sha(payload),sha(payload.replace(b'\r\n',b'\n')))
    guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})',meta)[1].decode()
    comparison = json.loads((work/'comparison-derived.json').read_bytes()); download = comparison['downloads'][original['bundle_hash']]
    old_file = Path(download['path']).resolve(); assert old_file.parent == work and old_file.name == original['bundle_hash']+'.bundle'
    raw = old_file.read_bytes(); assert len(raw) == original['bundle_size'] and sha(raw) == download['sha256'] == original['bundle_sha256'] and hashlib.md5(raw).hexdigest() == original['bundle_hash']
    env = UnityPy.load(Apk.decode(raw)); old_component, = [o for o in env.objects if str(o.path_id) == original['path_id']]
    assert old_component.type.name == 'MonoBehaviour' and sha(old_component.get_raw_data()) == history['split']['payload_sha256']
    old_root = old_component.read(check_read=False).m_GameObject.deref()
    assert old_root.path_id == history['split']['fields']['m_GameObject']['m_PathID'] and old_root.read().m_Name == 'FightEndReportSplit'
    source = OfficialSource(); cache = source.prepared_path/'native-conversion'
    with CurrentNativeApk(cache,source.version) as apk:
        union = apk.native_union_identity; assert sha(read(union['path'])) == union['sha256']
        current_component, = [o for o in apk.objects(original['bundle']) if str(o.path_id) == original['path_id']]
        current_root = current_component.read(check_read=False).m_GameObject.deref()
        assert current_root.path_id == old_root.path_id and old_root.assets_file.name.lower() == current_root.assets_file.name.lower()
        previous_graph, current_graph = graph(old_root), graph(current_root); assert previous_graph == current_graph
        previous_external = [x.path for x in old_root.assets_file.externals]; current_external = [x.path for x in current_root.assets_file.externals]
        assert previous_external == current_external
        current_source = apk.provenance(current_component)
    for path in ('scripts/bind_current_battle_report_split_prefab.py','scripts/bind_current_unchanged_map14_prefab_graphs.py','scripts/current_native_apk.py','scripts/official_apk.py'):
        read(path)
    for path,digest in inputs.items(): assert sha((ROOT/path).read_bytes()) == digest,path
    result = dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,historical_source=original,
                  outputs=[dict(path=TARGET,sha256=sha(payload),meta_sha256=sha(meta),guid=guid,source=current_source,
                                component_path_id=str(old_component.path_id),root_path_id=str(old_root.path_id),
                                native_objects=current_graph,external=current_external)],
                  operation='Follow the recorded official component to its GameObject, compare the complete native hierarchy and external references, and preserve the identical installed payload and metadata.')
    (ROOT/RECEIPT).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Bound unchanged native report split hierarchy.',flush=True)

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True);bind(parser.parse_args().work)
