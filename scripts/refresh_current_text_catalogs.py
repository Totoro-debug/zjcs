"""Refresh selected existing key/text JSON catalogs from the pinned Chinese inputs."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from npc_travel_language import language
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_battle_bgm_assets import sha, encode


def entries(value):
    if isinstance(value, dict):
        assert all(isinstance(k, str) and isinstance(v, str) for k, v in value.items())
        return list(value.items())
    assert isinstance(value, list)
    assert all(isinstance(r, dict) and set(r) in ({'key', 'text'}, {'key', 'value'}) and isinstance(r['key'], str)
        and isinstance(r['text' if 'text' in r else 'value'], str) for r in value)
    assert len({frozenset(r) for r in value}) <= 1
    assert len({r['key'] for r in value}) == len(value)
    return [(r['key'], r['text' if 'text' in r else 'value']) for r in value]


def current_missing_key_fallback(source):
    from prepare_mainline_minimap_marker_catalog import method

    root = source.prepared_path / 'official-code'
    names = ('framework-firstpass-source/Framework/LocalizationTextService.cs',
        'framework-firstpass-source/Framework/LocalizationBinaryTextService.cs',
        'launch-source/LaunchLanguageBinaryTextDataProvider.cs', 'launch-source/GameLanguageBinaryTextDataProvider.cs',
        'launch-source/LaunchContainerInstaller.cs', 'client-source/GameInitializer.cs', 'launch-source/Common/ConfigConst.cs')
    paths = [root / name for name in names]
    inputs = source.verify_code_files(paths)
    code = {name: path.read_text(encoding='utf-8-sig') for name, path in zip(names, paths)}
    compact = lambda value: re.sub(r'\s+', '', value)
    service = code[names[1]]
    assert compact(method(code[names[0]], 'public static string GetMissingKeyText(')) == '{returnkey;}'
    lookup = compact(method(service, 'public bool TryGetOriginalText('))
    assert 'mLocalizationBinaryFileReader.TryGetTextByKey(key,outresult)' in lookup
    assert lookup.endswith('result=key;returnfalse;}')
    get = compact(method(service, 'public string GetText('))
    assert 'if(!TryGetOriginalText(key,language,outvarresult)){returnLocalizationTextService.GetMissingKeyText(result,mLanguageTypeService.IsShowMissingKeyText);}' in get
    assert 'new List<string> { "Config/Binary/Language/{0}/text.g.bytes" }' in code[names[2]]
    assert 'new List<string> { "Binary/Language/{0}/text.g.bytes" }' in code[names[3]]
    assert 'new LaunchLanguageBinaryTextDataProvider("Assets/Launch/")' in code[names[4]]
    assert 'service.AddDataProvider(new GameLanguageBinaryTextDataProvider(ConfigConst.CONFIG_PATH))' in code[names[5]]
    assert 'CONFIG_PATH = "Assets/Config/"' in code[names[6]]
    return inputs


def refresh(work, paths, receipt, literal_prefabs=(), retain_offline_texts=False, missing_key_fallback=False):
    work = work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve())
    target = (ROOT / receipt).resolve()
    assert target.is_relative_to((ROOT / 'assets/reference').resolve()) and not target.exists()
    work.mkdir(parents=True, exist_ok=True)
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z']).decode().split('\0'))
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    source = OfficialSource()
    inputs, before, catalogs = {}, {}, {}
    assert paths and len(paths) == len(set(paths))
    for path in paths:
        assert path.startswith('unity/Assets/') and path.endswith('.json') and path in tracked
        assert path not in dirty and path + '.meta' not in dirty, ('Concurrent text edit', path)
        raw = (ROOT / path).read_bytes()
        old = json.loads(raw)
        if retain_offline_texts:
            assert set(old) == {'manifest', 'texts', 'offlineTexts'}
            offline = entries(old['offlineTexts'])
            assert all(key in dict(entries(old['texts'])) for key, _ in offline)
        else:
            assert set(old) in ({'manifest', 'texts'}, {'texts'})
        assert old.get('manifest') != source.version
        entries(old['texts'])
        before[path], catalogs[path] = raw, old
    keys = {key for value in catalogs.values() for key, _ in entries(value['texts'])}
    current, origins = language(keys, source)
    missing = keys - current.keys()
    if missing and missing_key_fallback:
        inputs.update(current_missing_key_fallback(source))
        for value in catalogs.values():
            for key, text in entries(value['texts']):
                if key in missing:
                    assert text == key, ('Review a removed translated text instead of treating it as an existing fallback', key)
        for key in missing:
            current[key] = key
            origins['missing-key:' + key] = dict(manifest=source.version,
                kind='Current LocalizationBinaryTextService.GetText missing-key branch', key=key,
                result=key, formatting=False)
        missing = set()
    if missing and literal_prefabs:
        from home_native_cache_verification import code_receipt_matches
        from prepare_current_partner_native import documents
        cache = source.prepared_path / 'native-conversion'
        checkpoint_path = cache / 'native-export-source-manifest.json'
        checkpoint = json.loads(checkpoint_path.read_bytes())
        inventory_path = cache / 'source-manifest.json'
        inventory = json.loads(inventory_path.read_bytes())
        assert checkpoint['manifest'] == inventory['manifest'] == source.version
        assert inventory['apk_sha256'] == source.apk_sha256
        assert checkpoint['input_manifest_sha256'] == sha(inventory_path.read_bytes())
        assert code_receipt_matches(source.prepared_path / 'code-manifest.json', checkpoint['code_manifest_sha256'], source.version)
        exported = {r['path']: r for r in checkpoint['outputs']}
        literals = {}
        for name in literal_prefabs:
            relative = Path(name)
            assert not relative.is_absolute() and '..' not in relative.parts and relative.suffix == '.prefab'
            exported_name = 'ExportedProject/Assets/' + relative.as_posix()
            native = cache / 'native-export' / exported_name
            raw = native.read_bytes()
            assert sha(raw) == exported[exported_name]['sha256']
            inputs[native.relative_to(ROOT).as_posix()] = sha(raw)
            docs = documents(raw.decode('utf-8-sig'))
            for local_id, doc in docs.items():
                body = doc.get('MonoBehaviour', {})
                key = body.get('myKey')
                if not isinstance(key, str) or key not in missing or not re.fullmatch(r'\{\d+\}', key):
                    continue
                text_ids = [identifier for identifier, candidate in docs.items()
                    if candidate.get('MonoBehaviour', {}).get('m_text') == key
                    and body.get('m_GameObject', {}).get('fileID')
                    and candidate['MonoBehaviour'].get('m_GameObject') == body['m_GameObject']]
                if text_ids:
                    literals[key] = dict(manifest=source.version, kind='Native literal format placeholder',
                        prefab=native.relative_to(ROOT).as_posix(), local_id=local_id, text_local_ids=text_ids,
                        game_object=body['m_GameObject']['fileID'], key=key)
        for value in catalogs.values():
            for key, text in entries(value['texts']):
                if key in missing:assert key in literals and text == key, ('Unproven literal', key)
        for key, proof in literals.items():
            current[key] = key
            origins['literal:' + key] = proof
        for path in (checkpoint_path, inventory_path):inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    assert keys == set(current), ('Review removed official text keys', keys - current.keys())
    assert all(r['manifest'] == source.version for r in origins.values())
    outputs, payloads = [], {}
    for path, old in catalogs.items():
        rows = entries(old['texts'])
        texts = {key: current[key] for key, _ in rows} if isinstance(old['texts'], dict) else [
            dict(row, **{'text' if 'text' in row else 'value': current[row['key']]}) for row in old['texts']]
        new = dict(old, texts=texts)
        if retain_offline_texts:
            assert new['offlineTexts'] == old['offlineTexts']
        if 'manifest' in old:
            new['manifest'] = source.version
        payload = (json.dumps(new, ensure_ascii=False, indent=2) + '\n').encode()
        if b'\r\n' in before[path]:
            payload = payload.replace(b'\n', b'\r\n')
        meta = (ROOT / (path + '.meta')).read_bytes()
        outputs.append(dict(path=path, previous_sha256=sha(before[path]), sha256=sha(payload), meta_sha256=sha(meta),
            keys=[key for key, _ in rows], changed_texts=[key for key, text in rows if text != current[key]],
            layout='map' if isinstance(old['texts'], dict) else 'rows',
            retained_offline_texts=old.get('offlineTexts') if retain_offline_texts else None,
            format='Existing texts JSON with optional manifest and ordered string key/text or key/value rows or dictionary; original resource GUID retained'))
        payloads[path] = payload
        inputs[path + '.meta'] = sha(meta)
    for path in ('official-source.json', 'scripts/refresh_current_text_catalogs.py', 'scripts/npc_travel_language.py',
            'scripts/official_bundle_reader.py', 'scripts/official_source.py'):
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    backup = work / 'preimages'
    for row in outputs:
        path = row['path']
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        snapshot = backup / path
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        snapshot.write_bytes(before[path])
        assert sha(snapshot.read_bytes()) == row['previous_sha256']
    (backup / 'completed.json').write_bytes(encode(dict(outputs=outputs)))
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, language_inputs=origins,
        operation='Replace only selected installed historical text catalogs with their exact current official Chinese entries. Explicit literal format placeholders require identical myKey and m_text fields on the same GameObject in individually authenticated current native prefabs and unchanged existing literal values. Preserve existing keys, order, JSON schema, line endings, paths and Unity metadata; update the existing source marker when present. No new text keys or unused language exports. Same format: no runtime validation.')
    if retain_offline_texts:
        result['operation'] += ' Preserve the explicitly selected existing offlineTexts adaptation verbatim; the current official source marker applies to the official text projection, not to those user-confirmed offline messages.'
    if missing_key_fallback:
        result['operation'] += ' Missing entries are permitted only when the existing value already equals the key and the current authenticated binary lookup, missing-key return method and both registered binary language providers prove that exact fallback. Preserve the key verbatim without formatting or invented translations.'
    (work / 'current-text-catalogs-plan.json').write_bytes(encode(result))
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        (ROOT / row['path']).write_bytes(payloads[row['path']])
    target.write_bytes(encode(result))
    print('Refreshed existing text catalogs:', len(outputs), 'keys:', len(keys), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--path', action='append', required=True)
    parser.add_argument('--receipt', required=True)
    parser.add_argument('--literal-prefab', action='append', default=[])
    parser.add_argument('--retain-offline-texts', action='store_true')
    parser.add_argument('--missing-key-fallback', action='store_true')
    args = parser.parse_args()
    refresh(args.work, args.path, args.receipt, args.literal_prefab, args.retain_offline_texts, args.missing_key_fallback)
