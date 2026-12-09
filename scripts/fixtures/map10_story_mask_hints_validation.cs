using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.StoryMasks;
using Zjcs.Presentation.World;

[InitializeOnLoad]
public static class Map10StoryMaskHintsValidation
{
    const string Active = "Zjcs.Map10StoryMaskHintsValidation.Active";
    static Map10StoryMaskHintsValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
                new GameObject("Owned original mask hint validation").AddComponent<Runner>();
        };
    }
    public static void Run()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        if (string.IsNullOrEmpty(work) || !File.Exists(Path.Combine(work, ".zjcs-validation.json"))
            || Path.GetFullPath(Application.dataPath) != Path.GetFullPath(Path.Combine(work, "world-unity/Assets")))
            throw new InvalidOperationException("Use the owned isolated Unity project.");
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        typeof(OpeningIslandEntryValidation).GetMethod("ConfigurePortraitGameView", BindingFlags.Static | BindingFlags.NonPublic).Invoke(null, null);
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode();
    }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    sealed class Runner : MonoBehaviour
    {
        IEnumerator Start()
        {
            var test = Check();
            while (true)
            {
                bool more;
                try { more = test.MoveNext(); }
                catch (Exception error) { Debug.LogException(error); SessionState.SetBool(Active, false); EditorApplication.Exit(1); yield break; }
                if (!more) break;
                yield return test.Current;
            }
            SessionState.SetBool(Active, false); Debug.Log("MAP10_STORY_MASK_HINTS_RENDER_PASSED"); EditorApplication.Exit(0);
        }
        IEnumerator Check()
        {
            var canvas = new GameObject("Owned original mask canvas", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            canvas.GetComponent<Canvas>().renderMode = RenderMode.ScreenSpaceOverlay;
            var scaler = canvas.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize; scaler.referenceResolution = new Vector2(608, 1080);
            var task = Instantiate(Resources.Load<GameObject>("Map10/UI/TaskListItem"), canvas.transform, false);
            var catalog = JObject.Parse(Resources.Load<TextAsset>("Map10/UI/catalog").text);
            string path = (string)catalog["components"].Single(row => (string)row["panel"] == "TaskListItem" && (string)row["type"] == "TaskListItem")["fields"]["mClaimBtn"];
            var button = task.transform.Find(path.Substring("/TaskListItem/".Length)).GetComponent<Button>();
            for (var node = button.transform; node && node != canvas.transform; node = node.parent) node.gameObject.SetActive(true);
            var host = NativeStoryMaskHost.Create(canvas.transform, key => NativeStoryMaskHost.LocalizeInitialHint(key) ?? key);
            var hints = JObject.Parse(Resources.Load<TextAsset>("StoryUI/initial-mask-hints").text);
            foreach (var entry in hints["Entries"])
                Require(NativeStoryMaskHost.LocalizeInitialHint((string)entry["Key"]) == (string)entry["Text"], "All referenced original hint keys share the exact selected local text");
            string expected = (string)hints["Entries"].Single(entry => (string)entry["Key"] == "story_tip_5")["Text"];
            host.Manager.OpenRectMask(button, new MaskSetting { TipUIKeyId = 5 });
            float deadline = Time.realtimeSinceStartup + 30;
            TMP_Text caption;
            do
            {
                Require(Time.realtimeSinceStartup < deadline, "The actual original tip panel resolves and displays the selected claim hint");
                yield return null;
                caption = canvas.GetComponentsInChildren<TMP_Text>(false).FirstOrDefault(text => text.text == expected);
            } while (!caption);
            caption.ForceMeshUpdate();
            Require(caption.textInfo.characterInfo.Any(character => character.isVisible), "The original Chinese tip generates actual visible glyphs");
            for (int frame = 0; frame < 20; frame++) yield return null;
            ScreenCapture.CaptureScreenshot(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "map10-mask-hint-5.png"));
            yield return new WaitForEndOfFrame(); yield return null;
            host.Manager.Reset(); Destroy(canvas); yield return null;
        }
    }
}
