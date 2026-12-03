"""Refresh the existing animation/controller/shader closure by current references."""
import argparse
from pathlib import Path
import json
import re
import subprocess

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import sha, encode
from refresh_current_first_promotion_playables import HISTORY, PREFIX, GUID, BUILTINS, same_unity_format

RECEIPT = 'assets/reference/battle-animation/current-first-promotion-typed-assets-source-manifest.json'
PREFABS = ('current-first-promotion-existing-playables', 'current-first-promotion-sprite-playables',
           'current-first-promotion-remaining-playables')


def refresh(work, install=False):
    assert work.resolve().is_relative_to((ROOT/'output/validation').resolve())
    assert not (ROOT/RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git','diff','HEAD','--name-only','-z']).decode().split('\0'))
    inputs = {}

    def read(path):
        path = Path(path)
        path = path.relative_to(ROOT).as_posix() if path.is_absolute() else path.as_posix()
        assert path not in dirty, ('Concurrent input edit',path)
        raw = (ROOT/path).read_bytes(); inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    previous = {r['path']:r['sha256'] for r in history['outputs']}
    selected = [p for p in previous if p.startswith(PREFIX) and
        (p.endswith(('.anim','.controller')) or p.endswith('/FallbackShader.asset'))]
    assert len(selected) == 8
    cache = source.prepared_path/'native-conversion'
    export = cache/'native-export'
    assets = export/'ExportedProject/Assets'
    conversion_path = cache/'native-export-source-manifest.json'
    conversion = json.loads(read(conversion_path))
    assert conversion['manifest'] == source.version
    assert conversion['input_manifest_sha256'] == sha(read(cache/'source-manifest.json'))
    for row in conversion['type_dependencies']:
        assert sha(read(cache/row['output'])) == row['sha256']
    verified = {r['path']:r['sha256'] for r in conversion['outputs']}

    def converted(path):
        raw = read(path)
        assert sha(raw) == verified[path.relative_to(export).as_posix()], path
        return raw

    target_guids = {GUID.search(read(p+'.meta').decode('utf-8-sig'))[1]:p for p in selected}
    witnesses = {}

    def bind(local, native, owner, field=''):
        if isinstance(local,dict) and isinstance(native,dict):
            if 'fileID' in local and 'fileID' in native:
                if local.get('guid') in target_guids:
                    assert native.get('guid'), (owner,field)
                    witnesses.setdefault(target_guids[local['guid']],[]).append(dict(
                        owner=owner,field=field,local=local,current=native))
                return
            for key in local.keys() & native.keys():
                bind(local[key],native[key],owner,field+'/'+str(key))
        elif isinstance(local,list) and isinstance(native,list):
            for i,(a,b) in enumerate(zip(local,native)):
                bind(a,b,owner,field+'/'+str(i))

    # Authenticate installed current owners before following their real PPtrs.
    for name in PREFABS:
        proof_path = 'assets/reference/battle-animation/'+name+'-source-manifest.json'
        proof = json.loads(read(proof_path))
        assert proof['manifest'] == source.version
        for row in proof['outputs']:
            local = read(row['path']); assert sha(local) == row['sha256']
            native = converted(ROOT/row['converted']['path'])
            assert sha(native) == row['converted']['sha256']
            bind(documents(local.decode('utf-8-sig')),documents(native.decode('utf-8-sig')),
                dict(path=row['path'],sha256=sha(local),converted=row['converted'],receipt=proof_path))

    def resolve(path):
        candidate = assets/path.removeprefix(PREFIX)
        meta_guid = GUID.search(converted(Path(str(candidate)+'.meta')).decode('utf-8-sig'))[1]
        references = witnesses.get(path,[])
        wanted = {r['current']['guid'] for r in references}
        assert len(wanted) <= 1, ('Ambiguous current typed binding',path,wanted)
        if wanted and meta_guid not in wanted:
            guid, = wanted
            scan = subprocess.run(['rg','--hidden','--no-ignore','--with-filename','--no-heading',
                '--color','never','--glob','*.meta','^guid: '+guid+'\r?$',str(candidate.parent)],
                capture_output=True,text=True,check=True)
            filename, = [line.rsplit(':guid: ',1)[0] for line in scan.stdout.splitlines()]
            candidate = Path(filename[:-5])
            assert GUID.search(converted(Path(filename)).decode('utf-8-sig'))[1] == guid
        return candidate

    sources = {}
    for path in selected:
        if not path.endswith('.controller'): continue
        current = resolve(path); sources[path] = current
        bind(documents(read(path).decode('utf-8-sig')),documents(converted(current).decode('utf-8-sig')),
            dict(path=path,sha256=sha(read(path)),converted=dict(path=current.relative_to(ROOT).as_posix(),sha256=sha(converted(current)))))
    for path in selected:
        sources.setdefault(path,resolve(path))
        if not path.endswith('/FallbackShader.asset'):
            assert witnesses.get(path), ('No current owner reference',path)

    replacements = {}
    for path,current in sources.items():
        native = GUID.search(converted(Path(str(current)+'.meta')).decode('utf-8-sig'))[1]
        local = GUID.search(read(path+'.meta').decode('utf-8-sig'))[1]
        replacements[native] = local
    outputs = []
    for path,current in sources.items():
        old,raw = read(path),converted(current)
        assert sha(old) == previous[path] or sha(old.replace(b'\r\n',b'\n')) == previous[path], path
        before = documents(old.decode('utf-8-sig'))
        text = raw.decode('utf-8-sig')
        unknown = set(GUID.findall(text))-replacements.keys()-BUILTINS
        assert not unknown, (path,unknown)
        text = GUID.sub(lambda m:'guid: '+replacements.get(m[1],m[1]),text)
        after = documents(text)
        assert before.keys() == after.keys(), path
        assert [list(v) for v in before.values()] == [list(v) for v in after.values()], path
        assert next(iter(before.values())).get('AnimationClip',{}).get('m_Name') == next(iter(after.values())).get('AnimationClip',{}).get('m_Name'), path
        if path.endswith('/FallbackShader.asset'):
            assert before[4800000]['Shader']['m_Name'] == after[4800000]['Shader']['m_Name']
            assert before[4800000]['Shader']['m_Name'] == 'Hidden/Core/FallbackError'
        # Identical payloads already prove identical formats. Some shader byte
        # arrays contain both a numeric zero and hexadecimal YAML strings.
        if before != after:
            same_unity_format(before,after)
        payload = old if before == after else text.replace('\r\n','\n').encode()
        if payload is not old and b'\r\n' in old:payload = payload.replace(b'\n',b'\r\n')
        staged = work/'staged'/path; staged.parent.mkdir(parents=True,exist_ok=True); staged.write_bytes(payload)
        outputs.append(dict(path=path,previous_sha256=sha(old),sha256=sha(payload),meta_sha256=sha(read(path+'.meta')),
            converted=dict(path=current.relative_to(ROOT).as_posix(),sha256=sha(raw)),
            converted_meta=dict(path=Path(str(current)+'.meta').relative_to(ROOT).as_posix(),sha256=sha(converted(Path(str(current)+'.meta')))),
            references=witnesses.get(path,[]),staged=staged.relative_to(ROOT).as_posix(),
            format='Existing complete Unity document IDs, classes, field layouts and serialization versions retained; source comes from current owner PPtrs. The pre-existing built-in fallback shader retains its explicit package path and native shader name.'))
        inputs.pop(path)
        print('Staged typed asset',Path(path).name,'from',current.name,'changed',sha(old)!=sha(payload),flush=True)
    read('scripts/refresh_current_first_promotion_typed_assets.py')
    read('scripts/refresh_current_first_promotion_playables.py')
    for path,digest in inputs.items():assert sha((ROOT/path).read_bytes())==digest,path
    plan = dict(format=1,manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,outputs=outputs,
        validation_required=False,operation='Only the eight historically installed typed assets. Follow current prefab/controller references; exporter collision suffixes are not identities. Keep local GUIDs and remap current controllers to their actual clips. Same format: no runtime verification per user instruction.')
    (work/'typed-assets-plan.json').write_bytes(encode(plan))
    if install:
        for row in outputs:assert sha((ROOT/row['path']).read_bytes())==row['previous_sha256']
        for row in outputs:(ROOT/row['path']).write_bytes((ROOT/row.pop('staged')).read_bytes())
        (ROOT/RECEIPT).write_bytes(encode(plan))
    print('Typed assets complete:',len(outputs),'installed:',install,flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--install',action='store_true')
    args = parser.parse_args()
    refresh(args.work.resolve(),args.install)
