"""Resume a focused story in a fresh copy of an owned, validated island profile."""
import json
from pathlib import Path
import shutil
import uuid


def resume(work, profile, fixture, untouched_stories):
    work, profile = work.resolve(), profile.resolve()
    if not (work / '.zjcs-validation.json').is_file() or work not in profile.parents:
        raise ValueError('Resume only an isolated profile under this owned validation workspace')
    progress, = list(profile.glob('saves/*/city-save.json'))
    stories = {row['Key']: row.get('Count', 0) for row in json.loads(progress.read_bytes())['Player']['Stories']}
    if any(stories.get(key) != 1 for key in ('FirstBattle', 'DragCameraGuide')):
        raise ValueError('Resume after the actual first battle and camera guide have completed')
    if any(stories.get(key, 0) for key in untouched_stories):
        raise ValueError('Resume before the focused story and its bypass conditions have completed')
    snapshot = work / ('story-resume-' + uuid.uuid4().hex)
    shutil.copytree(profile, snapshot)
    entry = work / 'world-unity/Assets/Editor/OpeningIslandEntryValidation/OpeningIslandEntryValidation.cs'
    text = entry.read_text('utf8')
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
            var canvasObject = new GameObject("Focused island story canvas", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            canvasObject.GetComponent<Canvas>().renderMode = RenderMode.ScreenSpaceOverlay;
            new GameObject("Isolated pointer events", typeof(EventSystem));
            for (int visit = 0; visit < 2; visit++)
            {
                var model = CharacterCreationNativeModelFactory.CreateWorldModel(slot, saves, out string name);
                var runtime = new GameObject("Actual resumed island story").AddComponent<OfficialMainlineMapRuntime>();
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
                yield return null; yield return null;
                if (visit == 0) { yield return FIXTURE.Check(runtime); }
                else FIXTURE.VerifyRestored(runtime);
                runtime.Close(); yield return null; yield return null;
            }
            UnityEngine.Object.Destroy(canvasObject);
        }'''.replace('PROFILE', snapshot.as_posix()).replace('FIXTURE', fixture)
    entry.write_text(text[:begin] + replacement + text[end:], 'utf8', newline='\n')
    return snapshot
