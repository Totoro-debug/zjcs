"""Bind existing battle PCM samples and event/media identities to current inputs."""
from official_source import current_version
import argparse
import json
from pathlib import Path

from map14_audio_source import AudioSource, sha
from official_apk import ROOT
from prepare_character_creation_opening_audio import read_field
from prepare_unity_map14_audio import fields
from prepare_unity_map14_playable_audio import action_contract


def bind(work):
    work = work.resolve()
    if not work.is_relative_to(ROOT / 'output/validation') or work == ROOT / 'output/validation':
        raise ValueError('Use an isolated validation directory')
    modules, outputs, pending, prior = [], {}, {}, {}
    with AudioSource(expected_version=current_version(), work_directory=work) as source:
        for name, config_name in (('movement-sounds', 'Audio/movement'), ('cast-assets', 'cast-audio')):
            receipt = ROOT / f'assets/reference/battle-animation/{name}-source-manifest.json'
            raw = receipt.read_bytes()
            historical = json.loads(raw)
            expected = {row['path']: row['sha256'] for row in historical['outputs']}
            config = ROOT / f'unity/Assets/Game/Resources/Combat/{config_name}.json'
            config_path = config.relative_to(ROOT).as_posix()
            config_raw = config.read_bytes()
            prior[config] = sha(config_raw)
            old = ('"manifest": "' + historical['manifest'] + '"').encode()
            new = ('"manifest": "' + source.selected.version + '"').encode()
            restored = config_raw.replace(new, old).replace(b'\r\n', b'\n')
            if sha(restored) != expected[config_path] or restored.count(old) != 1:
                raise ValueError('Battle audio configuration changed: ' + config_path)
            current_config = restored.replace(old, new)
            pending[config] = current_config
            outputs[config_path] = dict(path=config_path, sha256=sha(current_config))
            media_rows = historical.get('decoded', [dict(historical.get('audio', {}),
                media_id=historical.get('audio', {}).get('event', {}).get('media_id'),
                clip_resource=historical.get('audio', {}).get('event', {}).get('clip_resource'))])
            bindings = []
            for event in json.loads(config_raw)['events']:
                event_id, _ = source.load_event(event['name'])
                action_ids = [value for name, value, _ in fields(source.by_id[event_id][0]) if name == 'ulActionID']
                if event_id != event['id'] or action_ids != [event['action_id']]:
                    raise ValueError('Changed current battle sound event: ' + event['name'])
                contract = action_contract(source.by_id[action_ids[0]][0])
                if contract['actionType'] != 1027 or contract['delayMs'] != 0 or contract['target'] != event['sound_id']:
                    raise ValueError('Changed current battle sound action: ' + event['name'])
                sound = source.by_id[contract['target']][0]
                if read_field(sound, 'sourceID') != event['media_id']:
                    raise ValueError('Changed current battle sound media: ' + event['name'])
            for media_row in media_rows:
                for origin in media_row['sources']:
                    source.package(origin['package'])
                media, origins = source.media(media_row['media_id'])
                if sha(media) != media_row['wem_sha256']:
                    raise ValueError('Changed current WEM requires conversion: ' + str(media_row['media_id']))
                matches = [path for path in expected if path.endswith('/' + str(media_row['media_id']) + '.wav')]
                target_name, = matches
                for path_name in (target_name, target_name + '.meta'):
                    target = ROOT / path_name
                    content = target.read_bytes()
                    if sha(content) != expected[path_name] and not (
                            target.suffix == '.meta' and sha(content.replace(b'\r\n', b'\n')) == expected[path_name]):
                        raise ValueError('Installed battle audio changed: ' + path_name)
                    prior[target] = sha(content)
                    outputs[path_name] = dict(path=path_name, sha256=sha(content))
                bindings.append(dict(media_id=media_row['media_id'], wem_sha256=sha(media),
                    sources=origins, output=target_name))
            modules.append(dict(conversion=dict(path=receipt.relative_to(ROOT).as_posix(), sha256=sha(raw)),
                event_bindings=json.loads(config_raw)['events'], media=bindings, config=config_path))
        used = set(source.bank_sources)
        used.update(row['package'] for module in modules for binding in module['media'] for row in binding['sources'])
        proof = dict(manifest=source.selected.version, apk_sha256=source.selected.apk_sha256,
            generator=dict(path=Path(__file__).resolve().relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
            packages={name: source.receipts()[name] for name in sorted(used)}, modules=modules,
            outputs=list(outputs.values()),
            format_comparison=dict(complete_original_media_byte_identical=True, pcm_and_importers_preserved=True),
            operation='Current event/action/sound/media identities cover the existing battle samples. '
                'Identical complete WEM bytes reuse historical unnormalized PCM conversions. '
                'Only audio configuration manifest values change; gameplay graph and mixer rules retain separate provenance.')
    for module in modules:
        row = module['conversion']
        if sha((ROOT / row['path']).read_bytes()) != row['sha256']:
            raise ValueError('Battle conversion receipt changed during binding')
    for path, expected_sha in prior.items():
        if sha(path.read_bytes()) != expected_sha:
            raise ValueError('Battle audio changed during binding')
    for path, content in pending.items():
        if path.read_bytes() != content:
            path.write_bytes(content)
    target = ROOT / 'assets/reference/battle-animation/current-existing-battle-audio-source-manifest.json'
    target.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound', sum(Path(name).suffix == '.wav' for name in outputs), 'existing battle clips.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
