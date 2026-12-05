"""Prepare actual geometry/GPU/render checks for the dungeon Common Sprite update."""
import argparse
import json
import os
from pathlib import Path

from official_source import ROOT
from refresh_current_home_tip_source_objects import encode, sha
from refresh_current_weapon_meshes import documents

TEMPLATE = 'scripts/fixtures/current_npc_icons_validation.cs'


BOOTSTRAP = r'''
using System;
using System.Collections;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;

[InitializeOnLoad]
public static class CurrentDungeonCommonSpriteValidation
{
    const string Key = "CurrentDungeonCommonSpriteValidation.Active";
    static CurrentDungeonCommonSpriteValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Current dungeon Common sprites").AddComponent<CurrentDungeonCommonSpriteRunner>();
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool(Key, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".Deadline", float.MaxValue))
                Finish(new TimeoutException("Dungeon Common Sprite validation timed out"));
        };
    }
    public static void Run()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        if (!Application.isBatchMode || !File.Exists(Path.Combine(work, ".zjcs-validation.json")))
            throw new InvalidOperationException("Quiet owned validation required");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Key, true);
        SessionState.SetFloat(Key + ".Deadline", (float)EditorApplication.timeSinceStartup + 300);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key, false);
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        File.WriteAllText(Path.Combine(work, "common-sprite-unity-result.json"), JsonUtility.ToJson(new Result {
            passed = error == null, error = error?.ToString(), plan_sha256 = File.ReadAllText(Path.Combine(work, "common-sprite-plan-sha.txt"))
        }, true));
        if (error != null) Debug.LogException(error);
        else Debug.Log("CURRENT_DUNGEON_COMMON_SPRITES_PASSED");
        EditorApplication.Exit(error == null ? 0 : 1);
    }
    [Serializable] sealed class Result { public bool passed; public string error, plan_sha256; }
}
public sealed class CurrentDungeonCommonSpriteRunner : MonoBehaviour
{
    IEnumerator Start()
    {
        // A render target drives the diagnostic; no GameView or OS display changes.
        GraphicsSettings.defaultRenderPipeline = null; QualitySettings.renderPipeline = null;
        yield return null;
        try { CurrentDungeonCommonSpriteChecks.Check(); CurrentDungeonCommonSpriteValidation.Finish(null); }
        catch (Exception error) { CurrentDungeonCommonSpriteValidation.Finish(error); }
    }
}
'''


def prepare(work, project):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    assert project.parent.parent == ROOT / 'output/validation'
    assert Path(json.loads((project.parent / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (project / 'Temp/UnityLockfile').exists()
    os.utime(work, None)
    os.utime(project.parent, None)
    plan_path = work / 'sprite-plan.json'
    plan = json.loads(plan_path.read_bytes())
    assert plan['validation'] == dict(required=True, status='pending')
    assert len(plan['sprites']) == 12 and len(plan['textures']) == 2
    inputs, installed = {}, {}

    def copy(path, raw=None):
        if raw is None:
            raw = (ROOT / path).read_bytes()
            inputs[path] = sha(raw)
        relative = path.removeprefix('unity/')
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        installed[relative] = sha(raw)

    for row in plan['outputs']:
        raw = (work / 'staged' / row['path']).read_bytes()
        assert sha(raw) == row['sha256']
        copy(row['path'], raw)
        copy(row['path'] + '.meta')
    expected_textures = []
    for row in plan['textures']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
        copy(row['path']); copy(row['path'] + '.meta')
        fields = next(iter(documents((ROOT / row['path']).read_bytes()).values()))['Texture2D']
        expected_textures.append(dict(path=row['path'].removeprefix('unity/'), pixels_sha256=row['pixels_sha256'],
            format=int(fields['m_TextureFormat']), width=int(fields['m_Width']), height=int(fields['m_Height']),
            readable=bool(int(fields['m_IsReadable'])),
            mips=[{k: mip[k] for k in ('level', 'width', 'height', 'rgba_size', 'rgba_sha256')} for mip in row['mips']],
            settings={k: float(v) if k == 'm_MipBias' else int(v) for k, v in fields['m_TextureSettings'].items() if k != 'serializedVersion'}))
    template_raw = (ROOT / TEMPLATE).read_bytes()
    text = template_raw.decode('utf-8-sig').replace('\r\n', '\n')
    text = text.replace('CurrentNpcIconsValidation', 'CurrentDungeonCommonSpriteChecks')
    text = text.replace('npc-icons-fixture.json', 'common-sprites-fixture.json')
    for line in ('using Zjcs.Offline.ProfessionUI;\n', 'using Zjcs.Official.BattleRoundUI;\n', 'using Zjcs.Presentation.Combat;\n'):
        text = text.replace(line, '')
    start = text.index('        var partner=Resources.Load<OfflineProfessionImageCatalog>')
    end = text.index('        ContactSheet(sprites);', start)
    text = text[:start] + text[end:]
    material = '        var material=Resources.Load<GameObject>("Combat/RoundUI/GameRoundCharacterItem_Scene").GetComponent<GameRoundCharacterItemScene>().FactionBgSr.sharedMaterial;'
    assert text.count(material) == 1
    text = text.replace(material, '        var material=new Material(Shader.Find("Sprites/Default")); Require(material,"Built-in Sprite renderer material");')
    text = text.replace('camera.orthographicSize=14', 'camera.orthographicSize=5.2f')
    text = text.replace('(i%16-7.5f)*2.5f,(5-i/16)*2.5f', '(i%4-1.5f)*2.5f,(1-i/4)*2.5f')
    text = text.replace('var renderer=item.AddComponent<SpriteRenderer>();',
        'float extent=Mathf.Max(sprites[i].bounds.size.x,sprites[i].bounds.size.y);'
        'if(extent>0)item.transform.localScale=Vector3.one*(1.8f/extent);\n'
        '            var renderer=item.AddComponent<SpriteRenderer>();')
    text = text.replace('current-npc-images.png', 'current-dungeon-common-sprites.png')
    text = text.replace('real battle and partner catalogs.', 'existing dungeon Sprite bindings.')
    folder = 'Assets/CurrentDungeonCommonSpriteValidation/Editor/'
    assembly = encode(dict(name='Zjcs.CurrentDungeonCommonSpriteValidation', includePlatforms=['Editor']))
    for name, raw in [('CurrentDungeonCommonSpriteChecks.cs', text.encode()),
                      ('CurrentDungeonCommonSpriteValidation.cs', BOOTSTRAP.encode()),
                      ('Zjcs.CurrentDungeonCommonSpriteValidation.asmdef', assembly)]:
        target = project / folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        installed[folder + name] = sha(raw)
    fixture = encode(dict(sprites=[r['expected'] for r in plan['sprites']], textures=expected_textures))
    (work / 'common-sprites-fixture.json').write_bytes(fixture)
    (work / 'common-sprite-plan-sha.txt').write_text(sha(plan_path.read_bytes()), encoding='ascii')
    inputs[TEMPLATE] = sha(template_raw)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    (work / 'common-sprite-validation-preparation.json').write_bytes(encode(dict(project=project.relative_to(ROOT).as_posix(),
        plan_sha256=sha(plan_path.read_bytes()), fixture_sha256=sha(fixture), inputs=inputs, installed=installed,
        scope='Actual current native geometry, UV, border, pivot, physics shapes, complete GPU mip bytes and samplers for all twelve existing Sprites; actual camera contact sheet. Existing consumer identities retained; no unrelated dungeon gameplay implementation or saves are substituted.')))
    print('Prepared twelve native Sprite imports and two current GPU texture inputs', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.work.resolve(), args.project.resolve())
