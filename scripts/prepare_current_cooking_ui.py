"""Refresh Cooking UI and its PNG dependencies using the current official objects."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from official_apk import Apk, ROOT
from current_component_schemas import CurrentSchemas
import prepare_cooking_module as legacy
from prepare_current_cooking_data import sha
from validation_workspace import validation_root


class CurrentCooking(legacy.CookingConverter):
    def __init__(self, apk):
        self.apk = apk
        self.schemas = CurrentSchemas()
        self.sprite_outputs = {}
        self.records = {}

    def text_mesh_pro_fields(self, component):
        return self.schemas.read(component)

    def sprite_source(self, obj):
        return self.apk.provenance(obj)

    def add_sprite(self, obj):
        result = super().add_sprite(obj)
        name = obj.read().m_Name
        row = self.sprite_outputs[name]
        matches = list((ROOT/'unity/Assets/Game/Resources/Cooking/Sprites').glob(legacy.safe_name(name)+'-*.png'))
        if len(matches)>1:
            raise ValueError('Ambiguous existing Cooking Sprite loading key: '+name)
        if matches:
            row['file'] = matches[0].name
        return row['file']


def stage(work):
    work=work.resolve()
    if work==validation_root() or not work.is_relative_to(validation_root()):
        raise ValueError('Use an isolated validation session')
    work.mkdir(parents=True,exist_ok=True)
    with Apk.current() as apk:
        converter=CurrentCooking(apk)
        panel,_=converter.object_tree('CookingPanel')
        item,_=converter.object_tree('CookingPanelItem')
        ui=dict(manifest=apk.version,panel=panel,itemRow=item,
                panelBindings=next(value for value in panel['component_bindings'] if value['component']=='CookingPanel'),
                itemRowBindings=next(value for value in item['component_bindings'] if value['component']=='CookingPanelItem'))
        supported=set('parentIndex name path active is_rect_transform anchor_min anchor_max anchored_position size_delta pivot local_position local_rotation scale rotation scripts has_image image has_text text button item_icon mask rectmask2d has_layout layout has_grid grid has_size_fitter size_fitter has_layout_element layout_element has_scroll scroll alpha'.split())
        for tree in (panel,item):
            for node in tree['nodes']:
                if node.keys()-supported:
                    raise ValueError('Cooking UI format needs a runtime consumer update: '+repr(node.keys()-supported))
        outputs={ROOT/'unity/Assets/StreamingAssets/Cooking/ui.json':(json.dumps(ui,ensure_ascii=False,indent=2)+'\n').encode()}
        temporary=work/'sprites';temporary.mkdir(exist_ok=True)
        legacy.SPRITES=temporary
        for row in converter.sprite_outputs.values():
            converter.write_sprite(row['file'],row['bytes'],row)
        sprite_root=ROOT/'unity/Assets/Game/Resources/Cooking/Sprites'
        for path in temporary.iterdir():
            outputs[sprite_root/path.name]=path.read_bytes()
        records=[]
        for path,raw in outputs.items():
            before=path.read_bytes()if path.exists()else None
            if before and b'\r\n'in before and path.suffix!='.png':raw=raw.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
            # Existing metadata is the GUID/loading identity. Only official
            # Sprite geometry may change its importer fields.
            if path.suffix=='.meta'and before:
                import re
                old_guid=re.search(rb'^guid: ([a-f0-9]{32})',before,re.M)[1]
                raw=re.sub(rb'(?m)^guid: [a-f0-9]{32}',b'guid: '+old_guid,raw)
            target=work/'staged'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
            records.append(dict(path=path.relative_to(ROOT).as_posix(),staged=target.relative_to(ROOT).as_posix(),
                                sha256=sha(raw),previous_sha256=sha(before)if before else None))
        proof=dict(manifest=apk.version,apk_sha256=apk.source.apk_sha256,generator_sha256=sha(Path(__file__).read_bytes()),
                   converter_sha256=sha(Path(legacy.__file__).read_bytes()),
                   replacement_policy='Existing CookingUiData/CookingUiNodeData field format and PNG/TextureImporter format; direct replacement. Optional layout and mask fields are supported by the existing renderer.',
                   prefabs=[dict(source=panel['source'],path=panel['source_path']),dict(source=item['source'],path=item['source_path'])],
                   sprites=[{key:value for key,value in row.items()if key!='bytes'}for row in converter.sprite_outputs.values()],outputs=records)
    (work/'current-cooking-ui-source-manifest.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    print('Staged current Cooking UI:',len(panel['nodes']),len(item['nodes']),len(converter.sprite_outputs),'sprites',flush=True)


def activate(work):
    receipt=ROOT/'assets/reference/current-cooking-ui-source-manifest.json'
    if receipt.exists():raise FileExistsError('Retain the completed current Cooking UI receipt')
    proof=json.loads((work/'current-cooking-ui-source-manifest.json').read_bytes())
    if proof['generator_sha256']!=sha(Path(__file__).read_bytes()):raise ValueError('Generator changed after staging')
    payloads=[]
    for row in proof['outputs']:
        path=ROOT/row['path'];raw=(ROOT/row['staged']).read_bytes()
        if (sha(path.read_bytes())if path.exists()else None)!=row['previous_sha256'] or sha(raw)!=row['sha256']:
            raise ValueError('Cooking UI target or stage changed: '+row['path'])
        payloads.append((path,raw))
    for path,raw in payloads:
        if path.exists()and path.read_bytes()==raw:continue
        path.parent.mkdir(parents=True,exist_ok=True);temporary=path.with_name(path.name+'.current.tmp')
        temporary.write_bytes(raw);temporary.replace(path)
    for row in proof['outputs']:row.pop('staged')
    receipt.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--activate',action='store_true');args=parser.parse_args()
    stage(args.work)
    if args.activate:activate(args.work.resolve())
