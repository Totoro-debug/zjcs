"""Install verified shared current skill-detail widgets and native templates."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import uuid
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory


def install(work):
    work=work_directory(work);project=work/'source/unity'
    checked_path=work/'current-skill-detail-widgets-validation-inputs.json';checked=json.loads(checked_path.read_bytes())
    result=work/'current-skill-detail-widgets-result.json'
    if not json.loads(result.read_bytes()).get('passed'):raise ValueError('Complete the current native widget checks first')
    for key in ('fixture','runner','compiled','editor_template','editor'):
        row=checked[key]
        if identity(ROOT/row['path'])!=row:raise ValueError('Changed validated current widget input: '+key)
    dirty=set(subprocess.check_output(['git','diff','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    dirty.update(subprocess.check_output(['git','diff','--cached','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    outputs=[];proofs=[]
    for record in checked['sources']:
        path=ROOT/record['path']
        if identity(path)!=record:raise ValueError('Changed source snapshot after current widget validation')
        proof=json.loads(path.read_bytes());proofs.append(proof)
        for row in proof['outputs']:
            src=ROOT/row['staged']['path'];target=ROOT/row['path'];compiled=project/Path(row['path']).relative_to('unity')
            if identity(src)!=row['staged'] or not compiled.is_file() or identity(compiled)['sha256']!=row['staged']['sha256']:
                raise ValueError('Validate exact installed current widget payload: '+row['path'])
            previous=identity(target)if target.is_file()else None
            if previous!=row['previous'] or row['path']in dirty:raise ValueError('Preserve independently edited widget target: '+row['path'])
            outputs.append(row)
    # Native payload bytes participate in the source receipts and must survive
    # Git without newline conversions. Texture payloads follow existing LFS policy.
    attributes=ROOT/'.gitattributes';before=attributes.read_bytes()
    if '.gitattributes'in dirty:raise ValueError('Preserve independently edited Git asset policy')
    policy='''
# Current shared native skill-detail widgets.
unity/Assets/Game/Resources/SkillDetail/** -text whitespace=cr-at-eol,-blank-at-eol
unity/Assets/Game/Resources/SkillDetail.meta -text whitespace=cr-at-eol,-blank-at-eol
unity/Assets/Official/Skills/DetailWidgets/** -text whitespace=cr-at-eol,-blank-at-eol
unity/Assets/Official/Skills/DetailWidgets.meta -text whitespace=cr-at-eol,-blank-at-eol
unity/Assets/Official/Skills/DetailWidgets/Converted/*.asset filter=lfs diff=lfs merge=lfs -text
'''
    if 'unity/Assets/Official/Skills/DetailWidgets/**'in before.decode():raise ValueError('Review existing shared widget byte policy')
    for row in outputs:
        target=ROOT/row['path'];target.parent.mkdir(parents=True,exist_ok=True)
        temporary=target.with_name(target.name+'.'+uuid.uuid4().hex+'.tmp');temporary.write_bytes((ROOT/row['staged']['path']).read_bytes());os.replace(temporary,target)
    metadata=[]
    for row in outputs:
        parent=(ROOT/row['path']).parent
        while parent!=ROOT/'unity/Assets' and parent.is_relative_to(ROOT/'unity/Assets'):
            meta=Path(str(parent)+'.meta')
            if not meta.is_file():
                token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-skill-detail-widget-folder:'+parent.relative_to(ROOT).as_posix()).hex
                meta.write_text('fileFormatVersion: 2\nguid: '+token+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n',encoding='utf-8');metadata.append(identity(meta))
            parent=parent.parent
    attributes.write_bytes(before.rstrip(b'\r\n')+b'\n'+policy.encode())
    receipt=dict(manifest=proofs[0]['manifest'],apk_sha256=proofs[0]['apk_sha256'],generator=identity(Path(__file__).resolve()),
        controller_sources=proofs[0]['inputs'],controller_generator=proofs[0]['generator'],native_prefabs=proofs[1]['prefabs'],
        native_dependencies=proofs[1]['dependencies'],native_adaptations=proofs[1]['native_adaptations'],
        validation_inputs=identity(checked_path),validation_result=identity(result),
        installed_outputs=[identity(ROOT/row['path'])for row in outputs]+metadata,byte_policy=identity(attributes),
        scope='Current complete shared skill tag, profession-mark and range controllers plus exact original native subtrees/templates. '
              'Range/tag checks use the configured NPC skill cases and current native colors/layout fields; profession image leases use scoped probes. '
              'The detached range viewport applies the original LayoutElement minimum sizes only in validation. '
              'No production NPC selector or skill popup has been switched by installing these shared dependencies; '
              'full skill descriptions, numeric properties, hyperlinks and production profession-art resolution remain required.')
    path=ROOT/'assets/reference/dungeon-ui/current-skill-detail-widgets-source-manifest.json'
    path.write_bytes((json.dumps(receipt,ensure_ascii=False,indent=2)+'\n').encode())
    marker=work/'current-skill-detail-widgets-installed.json';marker.write_bytes((json.dumps(dict(receipt=identity(path),outputs=receipt['installed_outputs']),indent=2)+'\n').encode())
    print('Installed shared current skill-detail widget dependencies:',len(receipt['installed_outputs']),'files.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',required=True,type=Path);install(p.parse_args().work.resolve())
