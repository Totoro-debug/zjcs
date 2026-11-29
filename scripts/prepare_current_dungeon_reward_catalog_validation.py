"""Import and verify every reward sprite, GPU mip and real catalog item binding."""
import argparse
import json
from pathlib import Path
import shutil
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory


def prepare(work):
    work=work_directory(work);folder=work/'current-dungeon-reward-catalog';source=folder/'source-manifest.json';proof=json.loads(source.read_bytes())
    project=work/'movement-effects-unity';runtime='unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonRewardAssetCatalog.cs'
    alias='Assets/CurrentDungeonImageConsumers/DailyDungeonRewardAssetCatalog.cs';compiled=[]
    for row in proof['outputs']:
        path=ROOT/row['staged']['path']
        if identity(path)!=row['staged']:raise ValueError('Changed staged current reward input')
        relative=alias+row['path'][len(runtime):]if row['path'].startswith(runtime)else Path(row['path']).relative_to('unity').as_posix()
        target=project/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
        compiled.append(dict(source=row['staged'],compiled=identity(target)))
    boolean={'canOverlap','showPlayerItemCount','showPieceIcon','isEquipment','isCommonEquipmentPiece','isRandomReward','isFiltrationItem'}
    items=[{k:bool(v)if k in boolean else v for k,v in row.items()}for row in proof['items']]
    fixture=dict(sprites=[row['expected']for row in proof['sprites']],textures=[dict(path=row['path'].removeprefix('unity/'),
        format=row['format'],width=row['original_fields']['m_Width'],height=row['original_fields']['m_Height'],readable=row['original_fields']['m_IsReadable'],
        mips=row['mips'],pixels_sha256=row['pixels_sha256'],settings=row['original_fields']['m_TextureSettings'])for row in proof['textures']],items=items,
        bindings=[dict(itemId=row['itemId'],path=proof['bindings'][row['rawIcon']]['row']['path'].removeprefix('unity/'))for row in proof['items']])
    fixture_path=work/'dungeon-reward-catalog-fixture.json';fixture_path.write_bytes((json.dumps(fixture,indent=2)+'\n').encode())
    template=ROOT/'scripts/fixtures/current_npc_icons_validation.cs';text=template.read_text('utf-8-sig')
    text=text.replace('CurrentNpcIconsValidation','CurrentDungeonRewardCatalogAssetsValidation').replace('Current NPC images:','Current dungeon reward images:')
    text=text.replace('npc-icons-fixture.json','dungeon-reward-catalog-fixture.json')
    text=text.replace('using Zjcs.Presentation.Combat;','using Zjcs.Presentation.Combat;\nusing Zjcs.Presentation.Home;')
    text=text.replace('public TextureExpected[] textures;','public TextureExpected[] textures; public DailyDungeonRewardAssetCatalog.Item[] items; public Binding[] bindings;')
    text=text.replace('    [Serializable] sealed class RectExpected','    [Serializable] sealed class Binding { public int itemId; public string path; }\n    [Serializable] sealed class RectExpected')
    start=text.index('        var partner=Resources.Load<OfflineProfessionImageCatalog>');end=text.index('        ContactSheet(sprites);',start)
    text=text[:start]+'''        var catalog=DailyDungeonRewardAssetCatalog.LoadDefault();
        Require(fixture.items.Length==fixture.bindings.Length,"complete selected current reward catalog");
        foreach(var expected in fixture.items)
        {
            var actual=catalog.Find(expected.itemId);Require(actual!=null,"current reward item "+expected.itemId);
            foreach(var field in typeof(DailyDungeonRewardAssetCatalog.Item).GetFields(System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.Public))
                if(field.Name!="sprite")Require(Equals(field.GetValue(expected),field.GetValue(actual)),"current item metadata "+expected.itemId+"/"+field.Name);
        }
        foreach(var binding in fixture.bindings)
            Require(catalog.Find(binding.itemId).sprite==AssetDatabase.LoadAssetAtPath<Sprite>(binding.path),"actual native reward binding "+binding.itemId);
'''+text[end:]
    text=text.replace('Current NPC image GPU validation passed:','CURRENT_DUNGEON_REWARD_CATALOG_PASSED:').replace('real battle and partner catalogs.','every selected current reward metadata row and actual native Sprite binding.')
    text=text.replace('for(int i=0;i<sprites.Count;i++)','for(int page=0;page*160<sprites.Count;page++)\n        {\n        for(int i=page*160;i<Math.Min(sprites.Count,(page+1)*160);i++)')
    text=text.replace('(i%16-7.5f)*2.5f,(5-i/16)*2.5f','(i%16-7.5f)*2.5f,(4.5f-(i%160)/16)*2.5f')
    text=text.replace('var renderer=item.AddComponent<SpriteRenderer>();','float size=Mathf.Max(sprites[i].bounds.size.x,sprites[i].bounds.size.y); if(size>0) item.transform.localScale=Vector3.one*(1.8f/size);\n            var renderer=item.AddComponent<SpriteRenderer>();')
    text=text.replace('"current-npc-images.png"','"current-dungeon-reward-icons-"+page+".png"')
    text=text.replace('Object.Destroy(root); Object.Destroy(cameraObject); Object.Destroy(target); Object.Destroy(pixels);','Object.DestroyImmediate(target); Object.DestroyImmediate(pixels);\n        foreach(Transform child in root.transform.Cast<Transform>().ToArray()) Object.DestroyImmediate(child.gameObject);\n        }\n        Object.DestroyImmediate(root); Object.DestroyImmediate(cameraObject);')
    validator=project/'Assets/Editor/CurrentDungeonRewardCatalogAssetsValidation.cs';validator.write_bytes(text.encode())
    driver=project/'Assets/Editor/CurrentDungeonRewardCatalogValidation.cs'
    editor_template=ROOT/'scripts/fixtures/current_dungeon_shared_confirm_editor.cs'
    driver_text=editor_template.read_text('utf-8-sig').replace('SharedConfirm','RewardCatalog').replace('shared-confirm','reward-catalog')
    driver.write_bytes(driver_text.encode())
    runner=ROOT/'scripts/fixtures/current_dungeon_reward_catalog_ui_validation.cs'
    compiled_runner=project/'Assets/CurrentDungeonImageConsumers/CurrentDungeonRewardCatalogRunner.cs';shutil.copyfile(runner,compiled_runner)
    visuals=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonResultItemIconAdapter.Visuals.cs'
    compiled_visuals=project/'Assets/CurrentDungeonImageConsumers/DailyDungeonResultItemIconAdapter.cs'
    shutil.copyfile(visuals,compiled_visuals)
    inputs=dict(source=identity(source),generator=identity(Path(__file__).resolve()),template=identity(template),fixture=identity(fixture_path),
        validator=identity(validator),driver=identity(driver),editor_template=identity(editor_template),runner=identity(runner),compiled_runner=identity(compiled_runner),
        visual_adapter=identity(visuals),compiled_visual_adapter=identity(compiled_visuals),compiled=compiled,aliases={runtime:alias})
    (folder/'validation-inputs.json').write_bytes((json.dumps(inputs,indent=2)+'\n').encode())
    (work/'dungeon-reward-catalog-result.json').write_bytes(b'{"passed":false,"pending":true}\n')
    print('Prepared native reward catalog import, exact geometry/GPU mip checks and rendered contact sheets.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);prepare(parser.parse_args().work.resolve())
