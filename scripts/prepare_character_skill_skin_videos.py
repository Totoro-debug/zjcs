#!/usr/bin/env python3
"""Install official skill preview videos from the selected APK/resource source."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from official_apk import Apk, ROOT
from official_tables import Constructors
from prepare_battle_scene_appearance_runtime import meta
from UnityPy.helpers.ResourceReader import get_resource_data

OUTPUT_ROOT = ROOT / 'unity/Assets/StreamingAssets/Character/SkillSkinVideos'
RUNTIME_INDEX = ROOT / 'unity/Assets/StreamingAssets/Character/skill-skin-videos.json'
SOURCE_MANIFEST = ROOT / 'assets/reference/character-appearance/skill-skin-videos-source-manifest.json'


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(path):
    return dict(path=path.relative_to(ROOT).as_posix(), bytes=path.stat().st_size,
                sha256=sha256(path.read_bytes()))


def boxes(raw, start=0, end=None):
    end = len(raw) if end is None else end
    while start < end:
        if start + 8 > end:
            raise ValueError('Truncated MP4 box')
        size, kind = struct.unpack_from('>I4s', raw, start)
        header = 8
        if size == 1:
            size, = struct.unpack_from('>Q', raw, start + 8)
            header = 16
        elif size == 0:
            size = end - start
        if size < header or start + size > end:
            raise ValueError('Invalid MP4 box size')
        yield kind, start + header, start + size
        start += size


def media_format(raw):
    if b'ftyp' not in raw[:16]:
        raise ValueError('Original video is not an MP4 payload')
    codecs, profiles = [], []

    def walk(start, end):
        for kind, body, stop in boxes(raw, start, end):
            if kind in (b'moov', b'trak', b'mdia', b'minf', b'stbl'):
                walk(body, stop)
            elif kind == b'stsd':
                count, = struct.unpack_from('>I', raw, body + 4)
                entries = list(boxes(raw, body + 8, stop))
                if len(entries) != count:
                    raise ValueError('Original MP4 sample-description count differs')
                for codec, sample, sample_end in entries:
                    codecs.append(codec.decode('ascii'))
                    if codec in (b'avc1', b'avc3'):
                        configs = [raw[a:b] for tag, a, b in boxes(raw, sample + 78, sample_end)
                                   if tag == b'avcC']
                        if len(configs) != 1 or len(configs[0]) < 4:
                            raise ValueError('Original AVC decoder configuration is unbound')
                        profiles.append(list(configs[0][1:4]))
    walk(0, len(raw))
    if not codecs:
        raise ValueError('Original MP4 has no sample descriptions')
    return dict(container='MP4', sample_entries=sorted(codecs), avc_profiles=sorted(profiles))


def extract_video(apk, effect):
    names = [name for name in apk.index if name.endswith(f'skilldisplayvedio_{effect}.bundle')]
    if len(names) != 1:
        raise ValueError(f'Expected one current official video bundle: {effect}')
    objects = [obj for obj in apk.objects(names[0]) if obj.type.name == 'VideoClip']
    if len(objects) != 1:
        raise ValueError(f'Expected one original VideoClip: {effect}')
    obj, = objects
    clip = obj.read()
    expected = f'SkillDisplayVedio_{effect}'
    if clip.m_Name != expected or not clip.m_OriginalPath.endswith(expected + '.mp4'):
        raise ValueError(f'Original video identity differs: {effect}')
    resource = clip.m_ExternalResources
    payload = bytes(get_resource_data(resource.m_Source, obj.assets_file, resource.m_Offset, resource.m_Size))
    return payload, dict(source=apk.provenance(obj), object_sha256=sha256(obj.get_raw_data()),
        clip_name=clip.m_Name, width=int(clip.Width), height=int(clip.Height),
        frame_count=int(clip.m_FrameCount), frame_rate=float(clip.m_FrameRate),
        media_format=media_format(payload))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Compare installed files with current original inputs')
    args = parser.parse_args()
    previous = json.loads(RUNTIME_INDEX.read_bytes())
    prior_formats = {row['effect_skill_id']: media_format((ROOT / 'unity/Assets/StreamingAssets' / row['path']).read_bytes())
                     for row in previous['videos']}
    known_formats = list(prior_formats.values())
    for row in previous['videos']:
        if sha256((ROOT / 'unity/Assets/StreamingAssets' / row['path']).read_bytes()) != row['sha256']:
            raise ValueError('Preserve a modified installed video: ' + row['path'])
    with Apk.current() as apk:
        code = ROOT / '.tools/source-packages/current' / apk.version / 'official-code'
        source = apk.asset('config_luban', '/skill_skin.g.bytes')
        raw = source.read().m_Script.encode('utf-8', 'surrogateescape')
        rows = Constructors(code).table(raw, 'TbSkillSkinInfo')
        effects = sorted({int(row['EffectSkillId']) for row in rows})
        if not set(prior_formats) <= set(effects):
            raise ValueError('Resolve installed previews absent from the current official table')
        payloads = {effect: extract_video(apk, effect) for effect in effects}
        changes = [effect for effect, (_, proof) in payloads.items()
                   if proof['media_format'] != prior_formats.get(effect)
                   and (effect in prior_formats or proof['media_format'] not in known_formats)]
        runtime = dict(manifest=apk.version, videos=[dict(effect_skill_id=effect,
            path=f'Character/SkillSkinVideos/{effect}.mp4', sha256=sha256(payloads[effect][0])) for effect in effects])
        provenance = dict(format=2, manifest=apk.version,
            source_table=dict(source=apk.provenance(source), payload_sha256=sha256(raw)),
            constructor=identity(code / 'common-source/Common/TbSkillSkinInfo.cs'),
            decoder=identity(ROOT / 'scripts/official_tables.py'), generator=identity(Path(__file__)),
            format_changes_requiring_playback=changes,
            rows=[dict(skill_skin_id=int(row['ClassId']), skill_id=int(row['SkillId']),
                effect_skill_id=int(row['EffectSkillId']), skin_type=int(row['SkinType']),
                path=f"Character/SkillSkinVideos/{int(row['EffectSkillId'])}.mp4",
                sha256=sha256(payloads[int(row['EffectSkillId'])][0]),
                **payloads[int(row['EffectSkillId'])][1]) for row in rows])
    encoded_index = json.dumps(runtime, ensure_ascii=False, indent=2) + '\n'
    outputs = []
    for effect, (payload, _) in payloads.items():
        target = OUTPUT_ROOT / f'{effect}.mp4'
        if args.check:
            if not target.is_file() or target.read_bytes() != payload:
                raise ValueError(f'Installed current preview differs: {effect}')
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists() or target.read_bytes() != payload:
                target.write_bytes(payload)
            sidecar = Path(str(target) + '.meta')
            if not sidecar.exists():
                meta(target)
            sidecar.write_bytes(sidecar.read_bytes().replace(b'\r\n', b'\n'))
        outputs.extend(identity(path) for path in (target, Path(str(target) + '.meta')))
    if args.check:
        if RUNTIME_INDEX.read_text('utf-8') != encoded_index:
            raise ValueError('Installed current preview index differs')
    else:
        RUNTIME_INDEX.write_text(encoded_index, encoding='utf-8', newline='\n')
        index_meta = Path(str(RUNTIME_INDEX) + '.meta')
        index_meta.write_bytes(index_meta.read_bytes().replace(b'\r\n', b'\n'))
    outputs.extend(identity(path) for path in (RUNTIME_INDEX, Path(str(RUNTIME_INDEX) + '.meta')))
    provenance['outputs'] = outputs
    if args.check:
        # Format-change classification belongs to installation, not later reads.
        recorded = json.loads(SOURCE_MANIFEST.read_bytes())
        provenance['format_changes_requiring_playback'] = recorded['format_changes_requiring_playback']
        if recorded != provenance:
            raise ValueError('Current preview provenance differs')
    else:
        SOURCE_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        SOURCE_MANIFEST.write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(f'Current source {runtime["manifest"]}: {len(effects)} videos; format changes requiring playback: {changes}')


if __name__ == '__main__':
    main()
