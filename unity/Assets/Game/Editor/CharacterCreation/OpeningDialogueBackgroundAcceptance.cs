using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Presentation.Opening;

namespace Zjcs.Editor.CharacterCreation
{
    public static class OpeningDialogueBackgroundAcceptance
    {
        private const string Key = "Zjcs.OpeningDialogueBackgroundAcceptance";

        public static void Run()
        {
            Environment.SetEnvironmentVariable("ZJCS_CREATION_AUTOMATION", "1");
            Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SessionState.SetBool(Key, true);
            Hook();
            EditorApplication.EnterPlaymode();
        }

        [InitializeOnLoadMethod]
        private static void Hook()
        {
            EditorApplication.playModeStateChanged -= Changed;
            EditorApplication.playModeStateChanged += Changed;
        }

        private static void Changed(PlayModeStateChange state)
        {
            if (state != PlayModeStateChange.EnteredPlayMode || !SessionState.GetBool(Key, false)) return;
            SessionState.SetBool(Key, false);
            try { Verify(); EditorApplication.Exit(0); }
            catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
        }

        private static void Verify()
        {
            AudioListener.volume = 0;
            string directory = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
            string uiPath = Path.Combine(Application.streamingAssetsPath, "Opening/ui");
            var data = OpeningUiData.Parse(File.ReadAllBytes(Path.Combine(uiPath, "opening-ui.json")), uiPath);
            var cameraObject = new GameObject("Dialogue render camera", typeof(Camera));
            var camera = cameraObject.GetComponent<Camera>();
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(.15f, .45f, .65f, 1);
            var target = new RenderTexture(720, 1280, 24);
            camera.targetTexture = target;
            var eventObject = new GameObject("Dialogue test events", typeof(EventSystem));
            using (var view = new OpeningUiView(data, null, null, 60))
            {
                var canvas = view.Root.GetComponent<Canvas>();
                canvas.renderMode = RenderMode.ScreenSpaceCamera;
                canvas.worldCamera = camera;
                canvas.planeDistance = 10;
                GameObject panel = view.Create("talk_dialog");
                panel.SetActive(true);
                var content = panel.transform.Find("Content/CharacterAndTalkContent/TalkContent");
                Image container = content.GetComponent<Image>();
                Require(!container.enabled, "Official disabled container Image was re-enabled.");
                Require(content.Find("BgImg").GetComponent<Image>().enabled, "The wave background was disabled.");
                foreach (CanvasGroup group in panel.GetComponentsInChildren<CanvasGroup>(true)) group.alpha = 1;
                foreach (Graphic graphic in panel.GetComponentsInChildren<Graphic>(true))
                    if (!graphic.transform.IsChildOf(content)) graphic.enabled = false;
                var next = panel.transform.Find("NextBtn").GetComponent<Button>();
                bool clicked = false;
                next.onClick.AddListener(() => clicked = true);
                var pointer = new PointerEventData(eventObject.GetComponent<EventSystem>())
                    { button = PointerEventData.InputButton.Left };
                ExecuteEvents.Execute(next.gameObject, pointer, ExecuteEvents.pointerClickHandler);
                Require(clicked, "Dialogue next button did not accept simulated input.");
                var corrected = Capture(camera, target, Path.Combine(directory, "dialogue-corrected.png"));
                container.enabled = true;
                var previous = Capture(camera, target, Path.Combine(directory, "dialogue-reproduced.png"));
                int removed = 0;
                for (int y = 0; y < target.height; y++)
                for (int x = 0; x < target.width; x++)
                {
                    Color before = previous.GetPixel(x, y), after = corrected.GetPixel(x, y);
                    if (after.b > after.r + .1f && before.r - after.r > .1f) removed++;
                }
                Require(removed > 100, "The white rectangle was not reproduced and removed in the actual render.");
                UnityEngine.Object.DestroyImmediate(previous);
                UnityEngine.Object.DestroyImmediate(corrected);
                Debug.Log("OPENING_DIALOGUE_BACKGROUND_PASSED: official Image states, rendered white rectangle removal ("
                    + removed + " pixels), simulated next click; no player profile accessed.");
            }
            UnityEngine.Object.DestroyImmediate(eventObject);
            UnityEngine.Object.DestroyImmediate(cameraObject);
            target.Release();
            UnityEngine.Object.DestroyImmediate(target);
        }

        private static Texture2D Capture(Camera camera, RenderTexture target, string path)
        {
            Canvas.ForceUpdateCanvases();
            camera.Render();
            var previous = RenderTexture.active;
            RenderTexture.active = target;
            var pixels = new Texture2D(target.width, target.height, TextureFormat.RGBA32, false);
            pixels.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0);
            pixels.Apply();
            RenderTexture.active = previous;
            File.WriteAllBytes(path, pixels.EncodeToPNG());
            return pixels;
        }

        private static void Require(bool value, string message)
        {
            if (!value) throw new InvalidOperationException(message);
        }
    }
}
