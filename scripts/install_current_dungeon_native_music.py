"""Install the verified current settlement bank and record its native playback source."""
import argparse
import json
from pathlib import Path
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory


REGISTRY='assets/reference/battle-animation/current-sound-packages-source-manifest.json'


def output(path):
    return dict(**identity(path),bytes=path.stat().st_size)


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    raw=(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode()
    if not path.exists()or path.read_bytes()!=raw:path.write_bytes(raw)


def install(work):
    work=work_directory(work);folder=work/'current-dungeon-native-music';inputs=folder/'validation-inputs.json';proof=json.loads(inputs.read_bytes())
    result=work/'dungeon-native-music-result.json';source=OfficialSource()
    if json.loads(result.read_bytes()).get('passed')is not True:raise ValueError('Pass actual native music playback first')
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Use the configured official source')
    for row in (proof['generator'],proof['conversion'],proof['catalog'],proof['runner'],proof['compiled_runner'],proof['editor_template'],proof['driver'],proof['native_window']):
        if identity(ROOT/row['path'])!=row:raise ValueError('Changed native music validation input: '+row['path'])
    if proof['runner']['sha256']!=proof['compiled_runner']['sha256']:raise ValueError('Compile the actual native music runner')
    for row in proof['runtime']+proof['assets']:
        if identity(ROOT/row['source']['path'])!=row['source']or identity(ROOT/row['compiled']['path'])!=row['compiled']or row['source']['sha256']!=row['compiled']['sha256']:
            raise ValueError('Changed validated native music dependency: '+row['source']['path'])
    selected=next(row for row in proof['packages']if row['name']=='Battle_ME_00')
    for row in proof['packages']:
        if row['name']=='Battle_ME_00':continue
        installed=ROOT/'unity/Assets/Official/Combat/NativeSound/Packages'/(row['name']+'.pck')
        actual=output(installed)
        if actual['sha256']!=row['source']['sha256']or actual['bytes']!=row['source']['bytes']:
            raise ValueError('Installed shared music dependency differs from the validated current source: '+row['name'])
    compiled=ROOT/selected['compiled']['path']
    if identity(compiled)!=selected['compiled']:raise ValueError('Changed validated settlement bank')
    target=ROOT/'unity/Assets/Official/Combat/NativeSound/Packages/Battle_ME_00.pck';meta=Path(str(target)+'.meta')
    if target.exists()and target.read_bytes()!=compiled.read_bytes():raise ValueError('Preserve an unrecognized current bank')
    if not target.exists():target.write_bytes(compiled.read_bytes())
    if not meta.exists():meta.write_bytes(('fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:windows-wwise:'+target.relative_to(ROOT/'unity/Assets').as_posix()).hex+'\n').encode())
    registry=ROOT/REGISTRY;base=ROOT/'assets/reference/battle-animation/windows-sound-runtime-source-manifest.json'
    current=json.loads(registry.read_bytes())if registry.exists()else dict(manifest=source.version,packages=[],outputs=[])
    if current['manifest']!=source.version:raise ValueError('Migrate the existing current sound package registry first')
    outputs={row['path']:row for row in current['outputs']}
    for path in (target,meta):outputs[path.relative_to(ROOT).as_posix()]=output(path)
    packages={row['name']:row for row in current['packages']};packages[selected['name']]=dict(name=selected['name'],source=selected['source'],events=proof['events'])
    current.update(base_source=output(base),packages=[packages[k]for k in sorted(packages)],outputs=[outputs[k]for k in sorted(outputs)],
        scope='Current selected native packages, verified from the configured APK/CDN and converted only at the Windows lookup header. The historical base and current routing receipts continue to identify the other installed packages.')
    catalog=ROOT/proof['production_catalog']['path'];catalog_raw=json.loads(catalog.read_bytes())
    if identity(catalog)!=proof['production_catalog']and catalog_raw.get('current_packages')!=REGISTRY:
        raise ValueError('Preserve concurrent sound catalog changes')
    entries={row['file']:row for row in catalog_raw['packages']};entries[target.name]=dict(file=target.name,bank=selected['name'],language='')
    catalog_raw['packages']=[entries[name]for name in sorted(entries)];catalog_raw['current_packages']=REGISTRY
    write(registry,current);write(catalog,catalog_raw)
    runtime=ROOT/'unity/Assets/Game/Runtime/Offline/BattleNativePlayables/OfflineBattleWwiseRuntime.Bgm.cs'
    build=ROOT/'unity/Assets/Game/Editor/BattleSounds/OfficialBattleWwisePackageBuild.cs'
    receipt=dict(manifest=source.version,apk_sha256=source.apk_sha256,generator=identity(Path(__file__).resolve()),validation=identity(inputs),validation_result=identity(result),
        native_window=proof['native_window'],events=proof['events'],packages=identity(registry),
        installed_outputs=[identity(p)for p in (target,meta,catalog,runtime,build)],
        scope='Actual current settlement bank and original popup music config passed native Windows engine playback with one shared battle/window music manager and dedicated emitter/listener. Hide and visible destruction stop settlement music and restore the underlying battle; reuse and engine disposal passed. Full live settlement-window activation remains separate.')
    write(ROOT/'assets/reference/dungeon-ui/current-native-music-source-manifest.json',receipt)
    print('Installed current Battle_ME_00 and recorded actual native popup music playback.',flush=True)


def record_checks(work):
    work=work_directory(work);path=ROOT/'assets/reference/dungeon-ui/current-native-music-source-manifest.json'
    proof=json.loads(path.read_bytes());log=work/'current-native-music-main-packages.log'
    text=log.read_text('utf-8-sig')
    if 'Exiting batchmode successfully now!'not in text or 'error CS'in text or 'BuildFailedException:'in text:
        raise ValueError('Pass main Unity compilation and actual package build validation')
    for row in proof['installed_outputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Installed music source changed after native validation')
    proof.update(generator=identity(Path(__file__).resolve()),main_compile_and_packages=identity(log),
        package_build_fixture=identity(ROOT/'scripts/fixtures/battle_wwise_package_build_harness.cs'))
    write(path,proof)
    print('Recorded main Unity compilation and actual configured package build validation.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);parser.add_argument('--record-checks',action='store_true')
    args=parser.parse_args();(record_checks if args.record_checks else install)(args.work.resolve())
