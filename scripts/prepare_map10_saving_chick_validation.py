"""Exercise the actual rescue graph after the native island entry regressions."""
import argparse
import json
from pathlib import Path
import shutil
import uuid
from official_apk import ROOT
from prepare_map10_native_windows_validation import prepare as prepare_windows


def prepare(work, resume_profile=None):
    prepare_windows(work)
    folder = work / 'world-unity/Assets/Editor/OpeningIslandEntryValidation'
    assembly = folder / 'OpeningIslandEntryValidation.asmdef'
    config = json.loads(assembly.read_bytes())
    config['references'] = sorted(set(config['references']) | {'Zjcs.Offline.HomeExperienceUI', 'Zjcs.Official.HomeExperienceRules',
        'Zjcs.Official.World.NativeEnvironment', 'spine-unity', 'spine-csharp', 'Zjcs.Official.EntityLifecycle', 'Zjcs.Official.EntityClientComponents', 'Zjcs.Official.EntityMapViews', 'Zjcs.Official.EntityWorldInput', 'Zjcs.Official.EntityTransformViews', 'Zjcs.Official.EntityViews', 'Zjcs.Official.World.Map13EntityEvents', 'Zjcs.Official.ProfessionUI', 'Zjcs.Official.StorySounds'})
    assembly.write_text(json.dumps(config), 'utf8')
    shutil.copy2(ROOT / 'scripts/fixtures/map10_saving_chick_validation.cs', folder / 'Map10SavingChickValidation.cs')
    shutil.copy2(ROOT / 'scripts/fixtures/map10_native_ground_validation.cs', folder / 'Map10NativeGroundValidation.cs')
    entry = folder / 'OpeningIslandEntryValidation.cs'
    text = entry.read_text('utf8')
    if resume_profile is not None:
        source = resume_profile.resolve()
        if work not in source.parents or not (source / 'saves').is_dir():
            raise ValueError('Resume only an existing isolated profile beneath this owned workspace')
        snapshot = work / ('chick-resume-' + uuid.uuid4().hex)
        shutil.copytree(source, snapshot)
        begin = text.index('        IEnumerator Check()\n        {')
        body = text.index('{', begin)
        depth, end = 1, body + 1
        while depth:
            depth += (text[end] == '{') - (text[end] == '}')
            end += 1
        replacement = '''        IEnumerator Check()
        {
            string saves = "PROFILE";
            string slot = new Zjcs.Offline.State.ProfileSlotCatalog(saves).GetSlotIds().Single();
            var canvasObject = new GameObject("Rescue host canvas", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            canvasObject.GetComponent<Canvas>().renderMode = RenderMode.ScreenSpaceOverlay;
            new GameObject("Isolated pointer events", typeof(EventSystem));
            for (int visit = 0; visit < 2; visit++)
            {
                var model = CharacterCreationNativeModelFactory.CreateWorldModel(slot, saves, out string name);
                var runtime = new GameObject("Actual resumed rescue").AddComponent<OfficialMainlineMapRuntime>();
                runtime.AutoStartPaused = true;
                runtime.KeyDownProvider = _ => false;
                runtime.MapMusicVolume = runtime.MapVoiceVolume = () => 0;
                runtime.Begin(10, slot, saves, canvasObject.transform, model, name, null);
                Read(runtime, "navigation").GetType().GetProperty("PointerPressProvider").SetValue(Read(runtime, "navigation"), (Func<Vector2?>)(() => null));
                var scope = (OfflineWorldCameraSession)Read(runtime, "nativeWorldCamera");
                float deadline = Time.realtimeSinceStartup + 120;
                while (!scope.IsReady)
                {
                    Require(Time.realtimeSinceStartup < deadline, "Resumed island becomes ready");
                    yield return null;
                }
                if (visit == 0)
                {
                    yield return Map10NativeGroundValidation.Check(runtime);
                    yield return Map10SavingChickValidation.Check(runtime);
                }
                else Map10SavingChickValidation.VerifyRestored(runtime);
                runtime.Close(); yield return null; yield return null;
            }
            UnityEngine.Object.Destroy(canvasObject);
        }'''.replace('PROFILE', snapshot.as_posix())
        entry.write_text(text[:begin] + replacement + text[end:], 'utf8')
        return
    begin = text.index('                if (visit == 0)\n                {\n                    var graph = (Map10RuntimeStory)((IDictionary)Read(runtime, "stories"))["SavingChick"];')
    end = text.index('                runtime.Close(); yield return null; yield return null;', begin)
    # Replace the historical isolated unlock-node probe with the real graph.
    text = text[:begin] + text[end:]
    marker = 'yield return Map10NativeWindowsValidation.CheckAfterStory(runtime);'
    if text.count(marker) != 1:
        raise ValueError('Review the completed first-battle and drag-guide check point')
    text = text.replace(marker, marker + '\n                    yield return Map10NativeGroundValidation.Check(runtime);\n                    yield return Map10SavingChickValidation.Check(runtime);')
    marker = 'StoryCameraDragRuntimeValidation.VerifyRestored(reopened);'
    if text.count(marker) != 1:
        raise ValueError('Review changed island reopen checks')
    text = text.replace(marker, marker + '\n            Map10SavingChickValidation.VerifyRestored(reopened);')
    entry.write_text(text, 'utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--resume-profile', type=Path)
    args = parser.parse_args()
    prepare(args.workspace.resolve(), args.resume_profile)
