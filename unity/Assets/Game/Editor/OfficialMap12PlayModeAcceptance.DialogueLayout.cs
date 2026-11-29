using System;
using System.Collections;
using System.IO;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Presentation.World;

namespace Zjcs.Editor
{
    public static partial class OfficialMap12PlayModeAcceptance
    {
        public static void RunDialogueInputMap10()
        {
            Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
            Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_SIMULATED", "1");
            // This fixture validates the dialogue catalogs when mounting them;
            // unrelated battle/content acceptance belongs to its own entry.
            ShaderUtil.allowAsyncCompilation = false;
            foreach (string flag in new[] { ".ui", ".runtime", ".audio", ".chests", ".nativeWorld",
                ".buildingUi", ".steleUi", ".buildingPrelude", ".buildingBattle", ".privateDungeonEntry" })
                SessionState.SetBool(Key + flag, false);
            SessionState.SetBool(Key + ".dialogueInput", true);
            SessionState.SetInt(Key + ".uiMap", 10);
            SessionState.SetBool(Key, true);
            SessionState.SetInt(Key + ".result", 1);
            SessionState.SetFloat(Key + ".deadline", (float)EditorApplication.timeSinceStartup + 300);
            UnityEditor.SceneManagement.EditorSceneManager.NewScene(
                UnityEditor.SceneManagement.NewSceneSetup.EmptyScene, UnityEditor.SceneManagement.NewSceneMode.Single);
            Hook();
            EditorApplication.isPlaying = true;
        }

        private static IEnumerator VerifyLegacyDialogueLayout()
        {
            AudioListener.volume = 0;
            Application.runInBackground = true;
            SetUiGameViewSize(438, 960);
            yield return new WaitForSecondsRealtime(.2f);
            if (EventSystem.current == null) new GameObject("DialogueEvents", typeof(EventSystem));
            var parent = new GameObject("LegacyDialogueFixture", typeof(RectTransform), typeof(Canvas),
                typeof(CanvasScaler), typeof(GraphicRaycaster));
            parent.GetComponent<Canvas>().renderMode = RenderMode.ScreenSpaceOverlay;
            var scaler = parent.GetComponent<CanvasScaler>();
            scaler.referenceResolution = new Vector2(720, 1280);
            var ui = new OfficialWorldUiRenderer(OfficialMap10UiCatalog.LoadDefault());
            ui.Mount(parent.transform);
            string output = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
            foreach (string panel in new[] { "TalkDialog", "OptionTalkDialog" })
            {
                ui.SetPanelActive(panel, true);
                var type = typeof(OfficialMainlineMapRuntime).Assembly.GetType("Zjcs.Presentation.World.OfficialMap10DialoguePortraitView");
                object portraits = Activator.CreateInstance(type, ui, panel, 10);
                type.GetMethod("SetSpeaker").Invoke(portraits, new object[] {
                    new Map10RuntimeDialogRole { RoleId = 8402, PortraitPath = "UI/Portrait/Npc_Portrait_8402" }, "", null });
                string prefix = "/" + panel + "/Content/CharacterAndTalkContent/TalkContent/";
                ui.SetText(panel, prefix + "NpcName/NpcNameText", "绯乐");
                ui.SetText(panel, prefix + "NpcName/NpcNameText2", "绯乐");
                if (panel == "OptionTalkDialog")
                    ui.SetNodeActive(panel, "/OptionTalkDialog/OptionSlots", false);
                ui.SetText(panel, prefix + "TalkText", "这里遍布野猪和变异的植物，偶尔有些豺狼人小兵，拿来练手再适合不过啦！");
                foreach (var size in new[] { new Vector2Int(438, 960), new Vector2Int(450, 800), new Vector2Int(720, 1280) })
                {
                    SetUiGameViewSize(size.x, size.y);
                    yield return new WaitForSecondsRealtime(.5f);
                    var text = ui.Find(panel, prefix + "TalkText").GetComponent<TMP_Text>();
                    text.ForceMeshUpdate();
                    var content = (RectTransform)ui.Find(panel, "/" + panel + "/Content").transform;
                    for (Transform node = content; node != null; node = node.parent)
                        Debug.Log("Dialogue layout " + node.name + " local=" + node.localScale + " world=" + node.lossyScale
                            + " rect=" + (node is RectTransform rectangle ? rectangle.rect.ToString() : "none"));
                    float scale = Mathf.Min(Screen.width / 1080f, Screen.height / 1920f);
                    var contentCorners = Corners(content);
                    if (Mathf.Abs(contentCorners[0].x) > 1 || Mathf.Abs(contentCorners[2].x - Screen.width) > 1
                        || Mathf.Abs(contentCorners[0].y) > 1)
                        throw new InvalidDataException("Dialogue content does not fill the viewport in screen coordinates.");
                    if (Mathf.Abs(parent.GetComponent<Canvas>().scaleFactor - scale) > .001f
                        || Mathf.Abs(content.rect.width - ((RectTransform)parent.transform).rect.width) > .1f
                        || text.textInfo.lineCount < 2 || text.isTextOverflowing)
                        throw new InvalidDataException("Legacy dialogue scale, safe area or long-text wrapping failed.");
                    var corners = Corners(text.rectTransform);
                    if (corners[0].x < 0 || corners[2].x > Screen.width + 1)
                        throw new InvalidDataException("Dialogue text rectangle extends beyond the viewport.");
                    Button next = ui.Find(panel, "/" + panel + "/NextBtn").GetComponent<Button>();
                    int clicks = 0;
                    next.onClick.AddListener(() => clicks++);
                    yield return new WaitForEndOfFrame();
                    SimulateUiClick(next, null);
                    if (clicks != 1) throw new InvalidDataException("Dialogue next click was blocked.");
                    next.onClick.RemoveAllListeners();
                    var screenshot = ScreenCapture.CaptureScreenshotAsTexture();
                    File.WriteAllBytes(Path.Combine(output, panel + "-" + size.x + ".png"), screenshot.EncodeToPNG());
                    if (screenshot.width != size.x || screenshot.height != size.y
                        || screenshot.GetPixel(screenshot.width / 2, 8).r < .5f)
                        throw new InvalidDataException("Rendered dialogue background does not reach the bottom of the requested viewport.");
                    UnityEngine.Object.Destroy(screenshot);
                }
                ((IDisposable)portraits).Dispose();
                ui.SetPanelActive(panel, false);
            }
            ui.Dispose();
            if (scaler.referenceResolution != new Vector2(720, 1280))
                throw new InvalidDataException("Closing world UI failed to restore the previous canvas.");
            UnityEngine.Object.Destroy(parent);
        }
    }
}
