"""Validate current dungeon image imports and lazy runtime addresses on the GPU."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_dungeon_images import STAGED_PROOF,RUNTIME


def prepare(work):
    proof=json.loads((work/STAGED_PROOF).read_bytes())
    project=work/'movement-effects-unity'
    for row in proof['outputs']:
        path=ROOT/row['path']
        if path.is_relative_to(RUNTIME) or '/Official/Dungeons/'in row['path']:
            target=project/path.relative_to(ROOT/'unity');target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/row['staged'],target)
    fixture=dict(sprites=[dict(row['expected'],guid=row['guid'])for row in proof['sprites']],textures=[])
    for row in proof['textures']:
        fields=row['original_fields']
        fixture['textures'].append(dict(path=row['path'].removeprefix('unity/'),pixels_sha256=row['pixels_sha256'],
            format=row['format'],width=fields['m_Width'],height=fields['m_Height'],readable=fields['m_IsReadable'],
            mips=row['mips'],settings=fields['m_TextureSettings']))
    fixture['bindings']=[dict(key=r['key'],sha256=r['sha256'],path=r['sprite_path'].removeprefix('unity/'))for r in proof['bindings']]
    (work/'dungeon-images-fixture.json').write_text(json.dumps(fixture,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    source=(ROOT/'scripts/fixtures/current_npc_icons_validation.cs').read_text('utf-8-sig')
    source=source.replace('CurrentNpcIconsValidation','CurrentDungeonImagesValidation').replace('Current NPC images:','Current dungeon images:')
    source=source.replace('npc-icons-fixture.json','dungeon-images-fixture.json')
    source=source.replace('public TextureExpected[] textures;','public TextureExpected[] textures; public Binding[] bindings;')
    source=source.replace('    static void Require(', '    [Serializable] sealed class Binding { public string key,sha256,path; }\n    static void Require(')
    start=source.index('        var partner=Resources.Load<OfflineProfessionImageCatalog>')
    end=source.index('        ContactSheet(sprites);',start)
    source=source[:start]+'''        foreach(var row in fixture.bindings)
        {
            var actual=Zjcs.Official.DungeonImages.OfficialDungeonSpriteCatalog.Load(row.key,row.sha256);
            Require(actual==AssetDatabase.LoadAssetAtPath<Sprite>(row.path),"runtime native image address "+row.key);
            Require(actual==Zjcs.Official.DungeonImages.OfficialDungeonSpriteCatalog.Load(row.key,row.sha256),"shared image lifetime "+row.key);
        }
        bool rejected=false;
        try { Zjcs.Official.DungeonImages.OfficialDungeonSpriteCatalog.Load(fixture.bindings[0].key,new string('0',64)); }
        catch(InvalidDataException) { rejected=true; }
        Require(rejected,"reject mismatching source fingerprint");
        Require(Zjcs.Official.DungeonImages.OfficialDungeonSpriteCatalog.LoadOriginal("defaultpackage_assets_image_ui_notes_travelnotes.bundle","note_MapGamePlayEntry")!=null,"actual travel entry override");
        Require(Zjcs.Official.DungeonImages.OfficialDungeonSpriteCatalog.LoadOriginal("defaultpackage_assets_image_ui_notes_travelnotes.bundle","note_DailyDungeonEntry")!=null,"actual dungeon entry override");
        Require(Zjcs.Official.DungeonImages.OfficialDungeonSpriteCatalog.LoadOriginal("defaultpackage_assets_image_ui_arena.bundle","BgArena")!=null,"actual arena background override");
'''+source[end:]
    source=source.replace('Current NPC image GPU validation passed:','Current dungeon image GPU validation passed:').replace('real battle and partner catalogs.','all lazy dungeon image addresses.')
    source=source.replace('for(int i=0;i<sprites.Count;i++)','for(int page=0;page*160<sprites.Count;page++)\n        {\n        for(int i=page*160;i<Math.Min(sprites.Count,(page+1)*160);i++)')
    source=source.replace('(i%16-7.5f)*2.5f,(5-i/16)*2.5f','(i%16-7.5f)*2.5f,(4.5f-(i%160)/16)*2.5f')
    source=source.replace('var renderer=item.AddComponent<SpriteRenderer>();','float size=Mathf.Max(sprites[i].bounds.size.x,sprites[i].bounds.size.y); if(size>0) item.transform.localScale=Vector3.one*(1.8f/size);\n            var renderer=item.AddComponent<SpriteRenderer>();')
    source=source.replace('"current-npc-images.png"','"current-dungeon-images-"+page+".png"')
    source=source.replace('Object.Destroy(root); Object.Destroy(cameraObject); Object.Destroy(target); Object.Destroy(pixels);','Object.DestroyImmediate(target); Object.DestroyImmediate(pixels);\n        foreach(Transform child in root.transform.Cast<Transform>().ToArray()) Object.DestroyImmediate(child.gameObject);\n        }\n        Object.DestroyImmediate(root); Object.DestroyImmediate(cameraObject);')
    source=source.replace('    public static void Check()','''    public static void Run()
    {
        try { Check(); EditorApplication.Exit(0); }
        catch(Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
    }
    public static void Check()''')
    editor=project/'Assets/Editor';(editor/'CurrentDungeonImagesValidation.cs').write_text(source,encoding='utf-8')
    definition=editor/'RoundUiValidation.asmdef';data=json.loads(definition.read_bytes())
    data['references']=sorted(set(data['references'])|{'Zjcs.Official.DungeonImages'})
    definition.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    print('Prepared current dungeon GPU validation:',project,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    prepare(parser.parse_args().work.resolve())
