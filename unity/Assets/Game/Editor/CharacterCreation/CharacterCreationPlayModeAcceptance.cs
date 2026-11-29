using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.EventSystems;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Presentation.CharacterCreation;
using Process = System.Diagnostics.Process;

namespace Zjcs.Editor.CharacterCreation
{
    public static class CharacterCreationPlayModeAcceptance
    {
        private const string ActiveKey = "Zjcs.CharacterCreation.Acceptance.Active";
        private const string PathKey = "Zjcs.CharacterCreation.Acceptance.Path";
        private const string ResultKey = "Zjcs.CharacterCreation.Acceptance.Result";
        private const string DeadlineKey = "Zjcs.CharacterCreation.Acceptance.Deadline";
        private const string BodySelectionOnlyKey = "Zjcs.CharacterCreation.Acceptance.BodySelectionOnly";
        private const string LayoutOnlyKey = "Zjcs.CharacterCreation.Acceptance.LayoutOnly";
        private static bool started;
        private static double nextRefresh;
        private const string RetryKey = "Zjcs.CharacterCreation.Acceptance.Retry";
        private static bool KeepAlive => Environment.GetEnvironmentVariable("ZJCS_CREATION_KEEP_ALIVE") == "1";

        public static void PrepareAndRun()
        {
            SessionState.SetBool(RetryKey, KeepAlive);
            try
            {
                CharacterCreationAssetTools.Validate();
                Run();
            }
            catch (Exception error)
            {
                if (!KeepAlive) throw;
                Debug.LogException(error);
            }
        }

        [MenuItem("Zjcs/Validate/Character Creation Play Mode")]
        public static void Run()
        {
            Run(false);
        }

        public static void RunBodySelection()
        {
            Run(true);
        }

        public static void RunLayouts()
        {
            Run(false);
            SessionState.SetBool(LayoutOnlyKey, true);
        }

        private static void Run(bool bodySelectionOnly)
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode)
                throw new InvalidOperationException("Exit Play Mode before running character creation acceptance.");

            ConfigurePortraitGameView();

            string validationRoot = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
            string testRoot = string.IsNullOrWhiteSpace(validationRoot)
                ? Path.Combine(Directory.GetParent(Application.dataPath).FullName,
                    "output", "character-creation-smoke-" + Guid.NewGuid().ToString("N"))
                : Path.Combine(Path.GetFullPath(validationRoot), "character-creation-smoke");
            SessionState.SetString(PathKey, testRoot);
            SessionState.SetBool(BodySelectionOnlyKey, bodySelectionOnly);
            SessionState.SetBool(LayoutOnlyKey, false);
            SessionState.SetInt(ResultKey, 2);
            SessionState.SetFloat(DeadlineKey, (float)EditorApplication.timeSinceStartup + 300f);
            SessionState.SetBool(ActiveKey, true);
            started = false;
            HookEditorEvents();
            Application.runInBackground = true;
            EditorApplication.isPlaying = true;
        }

        [InitializeOnLoadMethod]
        private static void RestoreAfterDomainReload()
        {
            if (SessionState.GetBool(ActiveKey, false)) HookEditorEvents();
            if (KeepAlive)
            {
                EditorApplication.update -= RefreshDuringDiagnosis;
                EditorApplication.update += RefreshDuringDiagnosis;
                if (SessionState.GetBool(RetryKey, false) && !SessionState.GetBool(ActiveKey, false))
                    EditorApplication.delayCall += PrepareAndRun;
            }
        }

        private static void RefreshDuringDiagnosis()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode || EditorApplication.isCompiling
                || EditorApplication.timeSinceStartup < nextRefresh) return;
            nextRefresh = EditorApplication.timeSinceStartup + 3;
            AssetDatabase.Refresh();
        }

        private static void HookEditorEvents()
        {
            EditorApplication.playModeStateChanged -= OnPlayModeStateChanged;
            EditorApplication.playModeStateChanged += OnPlayModeStateChanged;
            EditorApplication.update -= LocateController;
            EditorApplication.update += LocateController;
        }

        private static void OnPlayModeStateChanged(PlayModeStateChange state)
        {
            if (!SessionState.GetBool(ActiveKey, false)) return;
            if (state == PlayModeStateChange.EnteredEditMode)
            {
                EditorApplication.update -= LocateController;
                EditorApplication.playModeStateChanged -= OnPlayModeStateChanged;
                string testRoot = SessionState.GetString(PathKey, string.Empty);
                if (Directory.Exists(testRoot)) Directory.Delete(testRoot, true);
                bool passed = SessionState.GetInt(ResultKey, 1) == 0;
                SessionState.SetBool(ActiveKey, false);
                if (passed) SessionState.SetBool(RetryKey, false);
                if ((Application.isBatchMode || Environment.GetEnvironmentVariable("ZJCS_CREATION_AUTOMATION") == "1")
                    && (passed || !KeepAlive)) EditorApplication.Exit(passed ? 0 : 1);
                return;
            }

            if (state == PlayModeStateChange.EnteredPlayMode)
                EditorApplication.update += LocateController;
        }

        private static void LocateController()
        {
            if (!SessionState.GetBool(ActiveKey, false) || !EditorApplication.isPlaying) return;
            if (EditorApplication.timeSinceStartup > SessionState.GetFloat(DeadlineKey, 0f))
            {
                Finish(false, new TimeoutException("Character creation acceptance exceeded its deadline."));
                return;
            }
            if (started) return;
            CharacterCreationFlowController controller = UnityEngine.Object.FindObjectOfType<CharacterCreationFlowController>();
            if (controller == null)
            {
                if (EditorApplication.timeSinceStartup > SessionState.GetFloat(DeadlineKey, 0f))
                    Finish(false, new TimeoutException("Character creation runtime controller did not start."));
                return;
            }

            started = true;
            Application.logMessageReceived -= OnRuntimeLog;
            Application.logMessageReceived += OnRuntimeLog;
            try
            {
                string testRoot = SessionState.GetString(PathKey, string.Empty);
                typeof(SaveSelectionProbe).GetField("output", BindingFlags.NonPublic | BindingFlags.Static)
                    .SetValue(null, testRoot);
                Field(controller, "service").SetValue(controller,
                    CharacterCreationOfflineService.OpenDefault(Path.Combine(testRoot, "profiles")));
                typeof(CharacterCreationFlowController).GetMethod("ShowSlots", BindingFlags.Instance | BindingFlags.NonPublic)
                    .Invoke(controller, new object[] { null });
                controller.StartCoroutine(Guarded(RunScenario(controller)));
            }
            catch (Exception error)
            {
                Finish(false, error);
            }
        }

        private static IEnumerator Guarded(IEnumerator scenario)
        {
            var stack = new Stack<IEnumerator>();
            stack.Push(scenario);
            while (stack.Count > 0)
            {
                scenario = stack.Peek();
                object current;
                bool moved;
                try
                {
                    moved = scenario.MoveNext();
                    current = moved ? scenario.Current : null;
                }
                catch (Exception error)
                {
                    Finish(false, error);
                    yield break;
                }

                if (!moved) { stack.Pop(); continue; }
                if (current is IEnumerator nested) { stack.Push(nested); continue; }
                yield return current;
            }
        }

        private static void OnRuntimeLog(string message, string stackTrace, LogType type)
        {
            if ((type == LogType.Error || type == LogType.Exception) && SessionState.GetInt(ResultKey, 1) == 2)
                Finish(false, new InvalidOperationException(message + "\n" + stackTrace));
        }

        private static IEnumerator RunScenario(CharacterCreationFlowController controller)
        {
            Debug.Log("Creation acceptance viewport: " + UnityEngine.Screen.width + "x" + UnityEngine.Screen.height);
            string testRoot = SessionState.GetString(PathKey, string.Empty);
            string testPath = Path.Combine(testRoot, "profiles");
            CharacterCreationOfflineService service = (CharacterCreationOfflineService)Field(controller, "service").GetValue(controller);

            // This suite covers creation itself. The opening has its own playback suite.
            object opening = Field(controller, "opening").GetValue(controller);
            var played = (HashSet<string>)opening.GetType().GetField("PlayedSlots", BindingFlags.NonPublic | BindingFlags.Static).GetValue(null);
            played.Add("slot-1");
            played.Add("slot-2");

            Zjcs.Presentation.Opening.CharacterOpeningFlow.SkipOpeningForAcceptance = true;
            Zjcs.Presentation.Opening.CharacterOpeningFlow.SkipFirstStoryForAcceptance = false;
            if (Environment.GetEnvironmentVariable("ZJCS_PARTNER_AUTOMEET_ONLY") == "1")
            {
                yield return VerifyPartnerAutoMeet(controller, service, testPath);
                yield break;
            }
            if (Environment.GetEnvironmentVariable("ZJCS_MAP11_HOME_RETURN_ONLY") == "1")
            {
                yield return VerifyMap11HomeReturn(controller, service, testPath);
                yield break;
            }
            yield return null;
            yield return WaitUntil(() => Screen(controller)?.GetComponent<OfficialSaveSelectionView>()?.IsReady == true,
                "The official save selection did not finish opening.");
            GameObject startScreen = Screen(controller);
            Debug.Log("Character creation start screen: " + (startScreen == null ? "null" : startScreen.name)
                + "; buttons=" + (startScreen == null ? 0 : startScreen.GetComponentsInChildren<Button>(true).Length)
                + "; labels=" + string.Join("|", startScreen == null ? Array.Empty<string>()
                    : startScreen.GetComponentsInChildren<TMP_Text>(true).Select(value => value.text).ToArray()));
            yield return Capture(controller, "initial-save-selection");
            if (Environment.GetEnvironmentVariable("ZJCS_CREATION_NAME_INPUT_ONLY") == "1")
            {
                yield return VerifyNameInputOnly(controller);
                yield break;
            }
            ClickLastButtonByLabel(Screen(controller), "新建存档");
            yield return WaitForPage(controller, "body");
            Require(Panel(controller) != null, "Creation panel initialization failed: " + CurrentStatus(controller));
            if (SessionState.GetBool(BodySelectionOnlyKey, false))
            {
                yield return VerifyBodySelection(controller, service);
                Finish(true, null);
                yield break;
            }
            TMP_Text[] initialLabels = Screen(controller).GetComponentsInChildren<TMP_Text>(true);
            TMP_FontAsset officialFont = (TMP_FontAsset)Field(controller, "font").GetValue(controller);
            Require(officialFont != null && initialLabels.Length > 0,
                "The official font or save creation labels are missing.");
            foreach (TMP_Text label in initialLabels)
            {
                // The title owns a font instance for its original outline effect.
                bool originalTitleFont = label.name == "SelectSexTitle" && label.font != null
                    && label.font.sourceFontFile != null && label.font.sourceFontFile == officialFont.sourceFontFile;
                Require(label.font == officialFont || originalTitleFont, "The official font was not applied to save creation label '"
                    + label.text + "': " + (label.font == null ? "null" : label.font.name));
                string visibleText = label.text.Replace("\u200b", string.Empty).Replace("\n", string.Empty).Replace("\r", string.Empty);
                Require(officialFont.HasCharacters(visibleText, out uint[] missingGlyphs, false, true),
                    "The original FZY4K font has missing characters in: " + label.text);
            }
            string slotId = (string)Field(controller, "slotId").GetValue(controller);
            Require(!string.IsNullOrEmpty(slotId) && slotId == "slot-1", "The isolated profile slot was not created.");
            Require(((CharacterCreationDraft)Field(controller, "draft").GetValue(controller)).body_type == "male",
                "The official default body selection was not restored.");
            RequireNativePreview(controller, "malePreview", true);

            yield return WaitForTransition(controller);
            yield return Capture(controller, "male-body");
            ClickOfficial(controller, "FemaleBtn");
            RequireNativePreview(controller, "femalePreview", true);
            RequireNativePreview(controller, "malePreview", false);
            yield return WaitForTransition(controller);
            ClickOfficial(controller, "NextBtn");
            yield return WaitForPage(controller, "appearance");
            yield return WaitForTransition(controller);

            yield return Capture(controller, "female-appearance");
            Transform panel = Panel(controller).transform;
            Transform diyRoot = Deep(panel, "DIYContent");
            Transform mainTabs = Deep(Deep(diyRoot, "TabGroupGo"), "TabGroup");
            Transform[] tabItems = OfficialTabItems(mainTabs);
            Require(tabItems.Length == 4, "Official appearance tab group is incomplete.");

            CharacterAppearanceDraft femaleAppearance = ActiveAppearance(controller);
            string originalFemaleHair = femaleAppearance.hairstyle_id;
            string originalFemaleEye = femaleAppearance.eye_id;
            CharacterCreationAssetCatalog groupAssets = CharacterCreationAssetCatalog.LoadDefault();
            int[][] conditionedGroupIds = { new[] { 5, 6 }, new[] { 15, 16 } };
            for (int sex = 0; sex < conditionedGroupIds.Length; sex++)
            {
                foreach (int groupId in conditionedGroupIds[sex])
                {
                    Require(groupAssets.TryGetAppearanceGroup(sex, groupId,
                            out CharacterCreationAppearanceGroupInfo conditionedGroup)
                        && conditionedGroup.condition_id == 30110,
                        "Official appearance group " + groupId + " no longer has LuoTianYi condition 30110.");
                    if (sex == 1)
                        Require(Deep(diyRoot, "AppearanceGroup_" + groupId) == null,
                            "LuoTianYi-only female appearance group " + groupId + " was shown offline.");
                }
            }
            Transform group14 = Deep(diyRoot, "AppearanceGroup_14");
            Button group14Button = group14 == null ? null : group14.GetComponent<Button>();
            Require(group14 != null && group14Button != null,
                "The official female appearance group 14 is unavailable.");
            if (Environment.GetEnvironmentVariable("ZJCS_CREATION_SIMULATED_INPUT") == "1")
            {
                ClickAt(group14.gameObject);
                yield return null;
                Debug.Log("Group 14 verified through simulated EventSystem pointer input.");
            }
            else
            {
                FocusGameView();
                yield return null;
                Require(IsEditorForeground(),
                    "Windows is locked or another application owns input; unlock the desktop and focus the Unity Editor.");
                RectTransform groupRect = group14.GetComponent<RectTransform>();
                Vector2 groupScreenPoint = RectTransformUtility.WorldToScreenPoint(null,
                    groupRect.TransformPoint(groupRect.rect.center));
                Require(TryGetDesktopPoint(group14.gameObject, out Vector2 approximateDesktopPoint),
                    "The group 14 button could not be mapped to the desktop.");
                Require(MoveCursorWithOs(approximateDesktopPoint), "The OS cursor could not move to calibrate the GameView.");
                yield return new WaitForSecondsRealtime(0.15f);
                Vector2 firstInputPoint = Input.mousePosition;
                Vector2 probeDesktopPoint = approximateDesktopPoint + new Vector2(48f, 48f);
                Require(MoveCursorWithOs(probeDesktopPoint), "The OS cursor could not reach the GameView calibration point.");
                yield return new WaitForSecondsRealtime(0.15f);
                Vector2 probeInputPoint = Input.mousePosition;
                Vector2 inputPerDesktopPixel = (probeInputPoint - firstInputPoint) / 48f;
                Require(Mathf.Abs(inputPerDesktopPixel.x) > 0.1f && Mathf.Abs(inputPerDesktopPixel.y) > 0.1f,
                    "The GameView mouse mapping could not be calibrated: " + firstInputPoint + " -> " + probeInputPoint);
                Vector2 calibratedDesktopPoint = probeDesktopPoint + new Vector2(
                    (groupScreenPoint.x - probeInputPoint.x) / inputPerDesktopPixel.x,
                    (groupScreenPoint.y - probeInputPoint.y) / inputPerDesktopPixel.y);
                Debug.Log("Calibrated OS click " + group14.name + " expected=" + groupScreenPoint + " first="
                    + firstInputPoint + " probe=" + probeInputPoint + " gain=" + inputPerDesktopPixel
                    + " desktop=" + calibratedDesktopPoint);
                Require(MoveCursorWithOs(calibratedDesktopPoint),
                    "The calibrated OS mouse could not reach the group 14 button.");
                yield return new WaitForSecondsRealtime(0.15f);
                Vector2 clickInputPoint = Input.mousePosition;
                var targetPointer = new PointerEventData(EventSystem.current) { position = clickInputPoint };
                var targetHits = new List<RaycastResult>();
                EventSystem.current.RaycastAll(targetPointer, targetHits);
                GameObject targetReceiver = targetHits.Count == 0
                    ? null : ExecuteEvents.GetEventHandler<IPointerClickHandler>(targetHits[0].gameObject);
                Require(targetReceiver == group14.gameObject,
                    "The OS mouse raycast did not reach group 14 before the click. Receiver="
                    + (targetReceiver == null ? "<none>" : targetReceiver.name) + " actual=" + clickInputPoint
                    + " expected=" + groupScreenPoint + " hits="
                    + string.Join(",", targetHits.Select(hit => hit.gameObject.name).Take(5)) + ".");
                Require(Vector2.Distance(groupScreenPoint, clickInputPoint) <= 4f,
                    "The OS mouse did not land on the group 14 screen point. Expected " + groupScreenPoint
                    + ", got " + clickInputPoint + ".");
                mouse_event(MouseEventLeftDown, 0, 0, 0, UIntPtr.Zero);
                yield return null;
                bool mouseDownObserved = Input.GetMouseButtonDown(0) || Input.GetMouseButton(0);
                yield return new WaitForSecondsRealtime(0.05f);
                mouse_event(MouseEventLeftUp, 0, 0, 0, UIntPtr.Zero);
                yield return null;
                bool mouseUpObserved = Input.GetMouseButtonUp(0);
                yield return new WaitForSecondsRealtime(0.15f);
                CharacterAppearanceDraft osSelectedAppearance = ActiveAppearance(controller);
                Debug.Log("Group 14 OS click down=" + mouseDownObserved + " up=" + mouseUpObserved
                    + " selected=" + osSelectedAppearance.appearance_group_id);
                Require(mouseDownObserved && mouseUpObserved,
                    "The OS mouse did not deliver a complete click to group 14.");
            }
            CharacterAppearanceDraft selectedFemaleAppearance = ActiveAppearance(controller);
            yield return Capture(controller, "female-group-14-click");
            Require(selectedFemaleAppearance.appearance_group_id == 14
                && selectedFemaleAppearance.hairstyle_id == originalFemaleHair
                && selectedFemaleAppearance.eye_id == originalFemaleEye,
                "Selecting an appearance group did not preserve the selection independently of DIY fields. "
                + "Expected group 14, got " + selectedFemaleAppearance.appearance_group_id + "; hair "
                + originalFemaleHair + " -> " + selectedFemaleAppearance.hairstyle_id + "; eyes "
                + originalFemaleEye + " -> " + selectedFemaleAppearance.eye_id + ".");
            Require(groupAssets.TryGetAppearanceGroup(1, 14, out CharacterCreationAppearanceGroupInfo femaleGroup14),
                "Official female appearance group 14 data could not be loaded.");
            CharacterCreationMeshFramePlayer femaleMesh = PreviewMeshPlayer(controller, "femalePreview");
            HashSet<string> selectedSkins = (HashSet<string>)Field(femaleMesh, "selected").GetValue(femaleMesh);
            foreach (CharacterCreationAppearanceGroupSkin groupSkin in femaleGroup14.appearance_skins)
                Require(selectedSkins.Contains(groupSkin.skin_name),
                    "A group 14 native mesh was not shown: " + groupSkin.skin_name);

            Click(tabItems[1]);
            yield return null;
            selectedSkins = (HashSet<string>)Field(femaleMesh, "selected").GetValue(femaleMesh);
            CharacterCreationAppearanceGroupSkin groupHair = femaleGroup14.appearance_skins
                .Single(skin => skin.skin_type == 3);
            Require(!selectedSkins.Contains(groupHair.skin_name),
                "The official hair-tab mutex did not hide the appended group hair skin.");
            string initialHair = ActiveAppearance(controller).hairstyle_id;
            string selectedHair = SelectDifferentOption(controller, initialHair);
            Require(ActiveAppearance(controller).hairstyle_id == selectedHair, "Hair option did not update the draft.");

            Transform diy = Deep(panel, "DIYContent");
            Transform hairFields = Deep(Deep(diy, "HairTabGroup"), "TabGroup");
            Require(hairFields != null && hairFields.childCount == 2, "Official hair color controls are incomplete.");
            Click(hairFields.GetChild(1));
            yield return null;
            string oldHairColor = ActiveAppearance(controller).hair_color;
            SelectDifferentDye(controller);
            Require(ActiveAppearance(controller).hair_color != oldHairColor, "Fixed hair color selection did not update the draft.");
            OpenCustomColorAndChangeHue(controller);
            yield return Capture(controller, "female-custom-dye");

            Click(tabItems[2]);
            yield return null;
            selectedSkins = (HashSet<string>)Field(femaleMesh, "selected").GetValue(femaleMesh);
            Require(selectedSkins.Contains(groupHair.skin_name),
                "The group skin did not return after leaving its official mutex tab.");
            ClickField(controller, "FaceTabGroup", 0);
            yield return null;
            SelectDifferentOption(controller, ActiveAppearance(controller).eyebrow_id);
            ClickField(controller, "FaceTabGroup", 1);
            yield return null;
            SelectDifferentOption(controller, ActiveAppearance(controller).eye_id);
            ClickField(controller, "FaceTabGroup", 2);
            yield return null;
            SelectDifferentDye(controller);
            ClickField(controller, "FaceTabGroup", 3);
            yield return null;
            SelectDifferentOption(controller, ActiveAppearance(controller).mouth_id);
            ClickField(controller, "FaceTabGroup", 4);
            yield return null;
            SelectDifferentOption(controller, ActiveAppearance(controller).makeup_id);
            Click(tabItems[3]);
            yield return null;
            selectedSkins = (HashSet<string>)Field(femaleMesh, "selected").GetValue(femaleMesh);
            Require(!selectedSkins.Contains(groupHair.skin_name),
                "The official feature-tab mutex did not hide the appended group hair skin.");
            SelectDifferentOption(controller, ActiveAppearance(controller).feature_id);
            Click(tabItems[0]);
            yield return null;
            SelectDifferentDye(controller);

            ClickOfficial(controller, "NextBtn");
            yield return WaitForPage(controller, "name");
            yield return WaitForTransition(controller);
            string savedHair = ActiveAppearance(controller).hairstyle_id;
            string savedHairColor = ActiveAppearance(controller).hair_color;
            TMP_InputField name = Deep(Panel(controller).transform, "NameInput").GetComponent<TMP_InputField>();
            Require(name != null, "Official character name input was not imported.");
            yield return WaitUntil(() => name.isFocused, "The character name input did not activate after the name page opened.");
            yield return Capture(controller, "female-name");
            Require(EventSystem.current != null && EventSystem.current.isActiveAndEnabled
                && EventSystem.current.currentInputModule != null
                && EventSystem.current.currentInputModule.isActiveAndEnabled,
                "Character creation has no active UI input module.");
            Require(EventSystem.current.currentSelectedGameObject == name.gameObject && name.isFocused,
                "Opening the name page did not focus the character name input.");
            name.ProcessEvent(new Event { type = EventType.KeyDown, character = '测' });
            Require(name.text == "测", "A simulated keyboard character was not accepted by the name input.");
            object nameDraft = Field(controller, "draft").GetValue(controller);
            Require((string)Field(nameDraft, "name").GetValue(nameDraft) == "测",
                "Keyboard input did not update the saved character draft.");
            name.text = "测试法师";
            yield return new WaitForSecondsRealtime(0.4f);

            ClickOfficial(controller, "CloseBtn_dark");
            yield return WaitForPage(controller, "appearance");
            yield return WaitForTransition(controller);
            ClickOfficial(controller, "CloseBtn_dark");
            yield return WaitForPage(controller, "body");
            yield return WaitForTransition(controller);
            ClickOfficial(controller, "CloseBtn_dark");
            yield return WaitUntil(() => Screen(controller).name == "Screen_选择存档", "Returning to the save list timed out.");

            yield return WaitUntil(() => Screen(controller)?.GetComponent<OfficialSaveSelectionView>()?.IsReady == true,
                "The official save selection did not finish reopening.");
            ClickByLabel(Screen(controller), "存档 1");
            yield return WaitForPage(controller, "body");
            yield return WaitForTransition(controller);
            ClickOfficial(controller, "NextBtn");
            yield return WaitForPage(controller, "appearance");
            yield return WaitForTransition(controller);
            ClickOfficial(controller, "NextBtn");
            yield return WaitForPage(controller, "name");
            yield return WaitForTransition(controller);
            name = Deep(Panel(controller).transform, "NameInput").GetComponent<TMP_InputField>();
            Require(name.text == "测试法师", "Manual name did not survive reopening the draft.");
            Require(ActiveAppearance(controller).hairstyle_id == savedHair, "Selected hairstyle did not survive reopening the draft.");
            Require(ActiveAppearance(controller).hair_color == savedHairColor, "Custom hair color did not survive reopening the draft.");
            Require(ActiveAppearance(controller).appearance_group_id == 14,
                "Selected appearance group did not survive reopening the draft.");
            Require(Deep(Panel(controller).transform, "SetNameContent").gameObject.activeInHierarchy,
                "Saved name page was not restored to its final UI state.");

            name.text = string.Empty;
            ClickOfficial(controller, "CommonBtn_2");
            Require(!service.HasCharacter(slotId), "A character was created without a required name.");
            GameObject requiredNameDialog = (GameObject)Field(controller, "activeConfirmation").GetValue(controller);
            Require(requiredNameDialog != null, "Required-name validation did not show its message.");
            ClickByLabel(requiredNameDialog, "确认");
            yield return null;
            name = Deep(Panel(controller).transform, "NameInput").GetComponent<TMP_InputField>();
            name.text = "测试法师";
            yield return new WaitForSecondsRealtime(0.4f);
            ClickOfficial(controller, "CommonBtn_2");
            GameObject submissionDialog = (GameObject)Field(controller, "activeConfirmation").GetValue(controller);
            Require(service.HasCharacter(slotId), "Submitting the named character did not persist it: "
                + (submissionDialog == null ? CurrentStatus(controller) : string.Join(";", Array.ConvertAll(submissionDialog.GetComponentsInChildren<TMP_Text>(), label => label.text))));
            if (SessionState.GetBool(LayoutOnlyKey, false))
            {
                Require(service.GetCharacterName(slotId) == "测试法师", "Submitted name was not persisted.");
                Debug.Log("CREATION_LAYOUTS_PASSED: body, trial appearance, dye, name input, confirmation and draft restoration.");
                Finish(true, null);
                yield break;
            }
            yield return AdvanceToWeapon(controller);
            ClickByLabel(Screen(controller), "法师");
            Require(Screen(controller).name == "Screen_角色创建完成",
                "Initial weapon click left " + Screen(controller).name + ": " + CurrentStatus(controller));
            yield return WaitUntil(() => Screen(controller) != null && Screen(controller).name == "Screen_角色创建完成",
                "Initial weapon selection did not finish character creation. screen="
                + (Screen(controller) == null ? "null" : Screen(controller).name)
                + " status=" + CurrentStatus(controller));

            Require(service.HasCharacter(slotId), "The character was not written to the isolated profile.");
            Require(service.GetCharacterName(slotId) == "测试法师", "The saved character name differs from the submitted name.");
            Require(service.GetInitialWeaponType(slotId) == CharacterCreationOfflineService.WandInitialWeaponType,
                "The selected initial weapon was not persisted.");

            CharacterCreationOfflineService reopened = CharacterCreationOfflineService.OpenDefault(testPath);
            Require(reopened.GetCharacterName(slotId) == "测试法师"
                && reopened.GetInitialWeaponType(slotId) == CharacterCreationOfflineService.WandInitialWeaponType,
                "The character record could not be read back from disk.");
            string savePath = Path.Combine(testPath, "saves", slotId, "city-save.json");
            string json = File.ReadAllText(savePath, Encoding.UTF8);
            OfflineMainlineSave saved = JsonUtility.FromJson<OfflineMainlineSave>(json);
            CharacterCreationAssetCatalog catalog = CharacterCreationAssetCatalog.LoadDefault();
            catalog.TryGetAppearanceOption("female", "hairstyle_id", savedHair, out CharacterCreationOptionInfo hairOption);
            Require(saved.Player.Wardrobe.WornSkins.Any(skin => skin.Type == hairOption.SkinType && skin.Id == hairOption.SkinId),
                "The selected official hairstyle ID was not serialized into the character save.");
            Require(saved.Player.Wardrobe.WornItems.Count == 0,
                "The appearance group selected for try-on was persisted as worn items.");
            OfflineAppearanceDye savedDye = saved.Player.Wardrobe.Dyes.Single(dye => dye.Type == 2);
            Color actualHair = Color.HSVToRGB(savedDye.Hue / 360f, savedDye.Saturation / 100f, savedDye.Value / 100f);
            Color expectedHair = ParseHex(savedHairColor);
            Require(Mathf.Abs(actualHair.r - expectedHair.r) <= .01f && Mathf.Abs(actualHair.g - expectedHair.g) <= .01f
                && Mathf.Abs(actualHair.b - expectedHair.b) <= .01f, "The custom hair dye did not survive save readback.");

            yield return Capture(controller, "saved-character");
            ClickByLabel(Screen(controller), "返回存档");
            yield return null;
            ConfigurePortraitGameView(450, 800);
            ClickByLabel(Screen(controller), "新建存档");
            yield return WaitForPage(controller, "body");
            yield return WaitForTransition(controller);
            Require(((CharacterCreationDraft)Field(controller, "draft").GetValue(controller)).body_type == "male",
                "The second slot did not keep its own default body.");
            ClickOfficial(controller, "NextBtn");
            yield return WaitForPage(controller, "appearance");
            yield return WaitForTransition(controller);
            panel = Panel(controller).transform;
            diyRoot = Deep(panel, "DIYContent");
            tabItems = OfficialTabItems(Deep(Deep(diyRoot, "TabGroupGo"), "TabGroup"));
            Click(tabItems[1]);
            yield return null;
            string defaultMaleHair = ActiveAppearance(controller).hairstyle_id;
            SelectDifferentOption(controller, defaultMaleHair);
            ClickOfficial(controller, "ResetBtn");
            yield return null;
            ClickByLabel((GameObject)Field(controller, "activeConfirmation").GetValue(controller), "取消");
            Require(ActiveAppearance(controller).hairstyle_id != defaultMaleHair, "Cancelling reset changed the appearance.");
            yield return null;
            ClickOfficial(controller, "ResetBtn");
            yield return null;
            ClickByLabel((GameObject)Field(controller, "activeConfirmation").GetValue(controller), "确认");
            yield return null;
            Require(ActiveAppearance(controller).hairstyle_id == defaultMaleHair, "Confirmed reset did not restore the default hair.");
            RequireNativePreview(controller, "malePreview", true);
            object malePreview = Field(controller, "malePreview").GetValue(controller);
            GameObject maleModel = (GameObject)Field(malePreview, "modelRoot").GetValue(malePreview);
            var meshPlayer = maleModel.GetComponent<CharacterCreationMeshFramePlayer>();
            int frame = meshPlayer.CurrentFrame;
            yield return new WaitForSecondsRealtime(.15f);
            Require(meshPlayer.CurrentFrame != frame, "Native official idle frames did not advance.");
            yield return Capture(controller, "male-appearance-450");
            ClickOfficial(controller, "NextBtn");
            yield return WaitForPage(controller, "name");
            yield return WaitForTransition(controller);
            Deep(Panel(controller).transform, "NameInput").GetComponent<TMP_InputField>().text = "测试剑士";
            yield return new WaitForSecondsRealtime(.4f);
            ClickOfficial(controller, "CommonBtn_2");
            yield return AdvanceToWeapon(controller);
            ClickByLabel(Screen(controller), "战士");
            yield return WaitUntil(() => Screen(controller).name == "Screen_角色创建完成", "Male character did not finish.");
            reopened = CharacterCreationOfflineService.OpenDefault(testPath);
            Require(reopened.GetCharacterName("slot-1") == "测试法师" && reopened.GetCharacterName("slot-2") == "测试剑士",
                "The two saved character slots were not kept independent.");
            Require(reopened.GetInitialWeaponType("slot-2") == CharacterCreationOfflineService.SwordInitialWeaponType,
                "The sword choice was not persisted.");

            string progressPath = Path.Combine(testPath, "saves", "slot-2", "city-save.json");
            OfflineMainlineSave mapUnlock = JsonUtility.FromJson<OfflineMainlineSave>(File.ReadAllText(progressPath, Encoding.UTF8));
            if (!mapUnlock.Tasks.ClaimedMainlineTaskIds.Contains(1040))
                mapUnlock.Tasks.ClaimedMainlineTaskIds.Add(1040);
            File.WriteAllText(progressPath, JsonUtility.ToJson(mapUnlock, true), Encoding.UTF8);
            ClickByLabel(Screen(controller), "进入家园");
            yield return WaitUntil(() => GameObject.Find("HomeGameRuntime") != null,
                "The home runtime did not open from the completed character page.");
            Selectable mainland = FindSelectableByHierarchySuffix("/PublicBottomBar/Content/Group/Mainland/UnlockObj");
            ClickAt(mainland.gameObject);
            yield return WaitUntil(() => GameObject.Find("Map11GameRuntime") != null,
                "The home mainland tab did not open the unlocked Map11 runtime.");
            Button returnHome = FindButtonByHierarchySuffix("/ReturnHomeBtn");
            ClickAt(returnHome.gameObject);
            yield return WaitUntil(() => GameObject.Find("HomeGameRuntime") != null
                && GameObject.Find("Map11GameRuntime") == null,
                "The Map11 ReturnHome button did not close the map and restore the home runtime.");
            Require(GameObject.Find("HomeGameRuntime").activeInHierarchy,
                "The home runtime is inactive after returning from Map11.");
            yield return Capture(controller, "map11-home-return");
            Debug.Log("Character creation Play Mode acceptance passed: character creation, persistence, and simulated home-to-Map11-to-home navigation.");
            Finish(true, null);
        }

        private static IEnumerator VerifyPartnerAutoMeet(CharacterCreationFlowController controller,
            CharacterCreationOfflineService service, string testPath)
        {
            Zjcs.Presentation.Opening.CharacterOpeningFlow.SkipFirstStoryForAcceptance = true;
            yield return WaitUntil(() => Screen(controller).GetComponentsInChildren<TMP_Text>()
                .Any(text => text.text != null && text.text.Contains("新建存档")), "Save creation button did not become ready.");
            yield return Capture(controller, "partner-auto-save-selection");
            ClickLastButtonByLabel(Screen(controller), "新建存档");
            yield return WaitForPage(controller, "body");
            yield return WaitForTransition(controller);
            ClickOfficial(controller, "NextBtn");
            yield return WaitForPage(controller, "appearance");
            yield return WaitForTransition(controller);
            ClickOfficial(controller, "NextBtn");
            yield return WaitForPage(controller, "name");
            yield return WaitForTransition(controller);
            var slots = new ProfileSlotCatalog(testPath);
            string slot = (string)Field(controller, "slotId").GetValue(controller);
            var session = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            Require(!session.Save.Player.CharacterCreated && session.Save.Player.CharacterProperties.NpcFriendships.Count == 0,
                "The isolated draft unexpectedly has a created character or partner.");
            // Existing local drafts start at level zero. Exercise the confirmed
            // condition at its threshold without changing production creation defaults.
            Require(session.ApplyCharacterMutation(player => player.Level = 1).IsApplied,
                "Could not prepare the isolated level-one draft.");
            Deep(Panel(controller).transform, "NameInput").GetComponent<TMP_InputField>().text = "自动伙伴验收";
            yield return new WaitForSecondsRealtime(.4f);
            yield return Capture(controller, "partner-auto-before-creation");
            ClickOfficial(controller, "CommonBtn_2");
            yield return WaitUntil(() => Screen(controller) != null && Screen(controller).name == "Screen_选择初始职业",
                "Creation did not reach initial weapon selection.");
            ClickLastButtonByLabel(Screen(controller), "战士");
            yield return WaitUntil(() => Screen(controller).name == "Screen_角色创建完成", "Partner creation did not finish.");
            session.Reload();
            var created = session.Save.Player.CharacterProperties.NpcFriendships.Single();
            Require(created.NpcClassId == 8402 && created.Level == 1 && created.FriendshipExp == 0
                && created.ActivateTimeTicks > 0, "Creation did not save the configured automatic partner.");
            yield return Capture(controller, "partner-auto-created");

            // Model a real older profile that predates the local auto trigger.
            Require(session.ApplyCharacterMutation(player => player.CharacterProperties.NpcFriendships.Clear()).IsApplied,
                "Could not prepare the older isolated profile.");
            byte[] beforeBrowse = File.ReadAllBytes(slots.GetProgressPath(slot));
            ClickLastButtonByLabel(Screen(controller), "返回存档");
            yield return WaitUntil(() => Screen(controller).GetComponent<OfficialSaveSelectionView>()?.IsReady == true,
                "Older profile card did not become ready.");
            Require(beforeBrowse.SequenceEqual(File.ReadAllBytes(slots.GetProgressPath(slot))),
                "Browsing profile cards unexpectedly wrote partner state.");
            ClickAt(FindTextContaining("自动伙伴验收").GetComponentInParent<Button>().gameObject);
            yield return WaitUntil(() => Screen(controller).name == "Screen_角色创建完成", "Older profile did not load.");
            session.Reload();
            var loaded = session.Save.Player.CharacterProperties.NpcFriendships.Single();
            Require(loaded.NpcClassId == 8402 && loaded.Level == 1 && loaded.FriendshipExp == 0,
                "Actual profile-entry click did not initialize the missing automatic partner.");
            long activation = loaded.ActivateTimeTicks;
            Require(session.ApplyCharacterMutation(player => {
                var npc = player.CharacterProperties.NpcFriendships.Single();
                npc.Level = 10; npc.FriendshipExp = 12345; npc.CustomFriendshipTag = "kept";
            }).IsApplied, "Could not seed existing partner progress.");
            byte[] beforeReload = File.ReadAllBytes(slots.GetProgressPath(slot));
            ClickLastButtonByLabel(Screen(controller), "返回存档");
            yield return WaitUntil(() => Screen(controller).GetComponent<OfficialSaveSelectionView>()?.IsReady == true,
                "Existing partner profile card did not become ready.");
            ClickAt(FindTextContaining("自动伙伴验收").GetComponentInParent<Button>().gameObject);
            yield return WaitUntil(() => Screen(controller).name == "Screen_角色创建完成", "Repeated profile entry did not finish.");
            session.Reload(); loaded = session.Save.Player.CharacterProperties.NpcFriendships.Single();
            Require(loaded.Level == 10 && loaded.FriendshipExp == 12345 && loaded.CustomFriendshipTag == "kept"
                && loaded.ActivateTimeTicks == activation && beforeReload.SequenceEqual(File.ReadAllBytes(slots.GetProgressPath(slot))),
                "Repeated profile entry overwrote existing friendship, title, time or save bytes.");
            yield return Capture(controller, "partner-auto-reloaded");
            Debug.Log("PARTNER_AUTOMEET_UI_PASSED: simulated creation/profile-entry clicks, original initial friendship, read-only browsing, older-save initialization and preservation on repeated load.");
            Finish(true, null);
        }

        private static IEnumerator VerifyMap11HomeReturn(CharacterCreationFlowController controller,
            CharacterCreationOfflineService service, string testPath)
        {
            var slots = new ProfileSlotCatalog(testPath);
            string slotId = slots.CreateSlot();
            var unlock = new OfflineMainlineSave { CreatedAtUnixSeconds = DateTimeOffset.UtcNow.ToUnixTimeSeconds() };
            unlock.Player.CharacterCreated = true;
            unlock.Player.CharacterName = "地图往返验收";
            unlock.Player.InitialWeaponType = CharacterCreationOfflineService.SwordInitialWeaponType;
            unlock.Player.Level = 20;
            unlock.Player.Experience = OfficialCharacterAssetCatalog.LoadDefault().Load().CumulativeLevelExperience[20];
            unlock.Player.Rank = unlock.Player.SubRank = unlock.Player.SeasonRank = 1;
            unlock.Player.Wardrobe.Profession = CharacterCreationOfflineService.DefaultProfession;
            unlock.Tasks.ClaimedMainlineTaskIds.AddRange(OfficialMainlineTaskCatalog.LoadDefault().OrderedTasks
                .Where(value => value.classId <= 1040).Select(value => value.classId));
            string fixtureJson = JsonUtility.ToJson(unlock, true);
            bool validFixture = (bool)typeof(OfflineMainlineProgressSession)
                .GetMethod("IsValidSaveJson", BindingFlags.Static | BindingFlags.NonPublic)
                .Invoke(null, new object[] { fixtureJson });
            Require(validFixture, "The isolated Map11 profile fixture failed its offline save validator: " + fixtureJson);
            File.WriteAllText(slots.GetProgressPath(slotId), fixtureJson);
            OfflineMainlineProgressSession profile = OfflineMainlineProgressSession.OpenCharacter(slots, slotId);
            new OfflineCharacterProgressionService(profile, OfficialCharacterAssetCatalog.LoadDefault().Load())
                .InitializeWardrobe("map11-home-return-fixture-wardrobe");
            Require(service.HasCharacter(slotId), "The isolated profile did not retain its created character.");
            Require(service.GetInitialWeaponType(slotId) == CharacterCreationOfflineService.SwordInitialWeaponType,
                "The isolated profile did not retain its initial weapon.");
            Field(controller, "slotId").SetValue(controller, slotId);

            Debug.Log("Map11 home return fixture: slot=" + slotId + "; profileRoot=" + SaveSelectionProbe.ProfileRoot
                + "; character=" + service.HasCharacter(slotId) + "; weapon=" + service.GetInitialWeaponType(slotId));
            typeof(CharacterCreationFlowController).GetMethod("EnterHome", BindingFlags.Instance | BindingFlags.NonPublic)
                .Invoke(controller, null);
            object homeRuntime = Field(controller, "homeRuntime").GetValue(controller);
            Require(homeRuntime != null, "The isolated home runtime was not assigned to the character flow.");
            homeRuntime.GetType().GetProperty("TutorialAutoStartEnabled").SetValue(homeRuntime, false);
            yield return WaitUntil(() => GameObject.Find("HomeGameRuntime") != null,
                "The isolated home runtime did not open; screen=" + CurrentStatus(controller));
            yield return Capture(controller, "map11-home-before-mainland");
            Selectable mainland = FindSelectableByHierarchySuffix("/PublicBottomBar/Content/Group/Mainland/UnlockObj");
            ClickAt(mainland.gameObject);
            yield return WaitUntil(() => GameObject.Find("Map11GameRuntime") != null,
                "The home mainland tab did not open the unlocked Map11 runtime.");
            Button returnHome = FindButtonByHierarchySuffix("/ReturnHomeBtn");
            ClickAt(returnHome.gameObject);
            yield return WaitUntil(() => GameObject.Find("HomeGameRuntime") != null
                && GameObject.Find("Map11GameRuntime") == null,
                "The Map11 ReturnHome button did not close the map and restore the home runtime.");
            Require(GameObject.Find("HomeGameRuntime").activeInHierarchy,
                "The home runtime is inactive after returning from Map11.");
            yield return new WaitForEndOfFrame();
            yield return null;
            Require(GameObject.Find("Map11GameRuntime") == null,
                "A Map11 runtime remains alive after navigation returned home.");
            Require(FindSelectableByHierarchySuffix("/PublicBottomBar/Content/Group/Mainland/UnlockObj") != null,
                "The official home mainland tab is not active after returning from Map11.");
            yield return Capture(controller, "map11-home-return");
            Debug.Log("Map11 home return Play Mode acceptance passed: simulated UGUI clicks opened Map11 and returned to the active home runtime.");
            Finish(true, null);
        }

        private static IEnumerator Capture(CharacterCreationFlowController controller, string name)
        {
            string directory = Environment.GetEnvironmentVariable("ZJCS_CREATION_CAPTURE_DIR");
            if (string.IsNullOrEmpty(directory)) yield break;
            Directory.CreateDirectory(directory);
            yield return null;
            Canvas.ForceUpdateCanvases();
            string path = Path.Combine(directory, name + ".png");
            if (File.Exists(path)) File.Delete(path);
            ScreenCapture.CaptureScreenshot(path);
            yield return WaitUntil(() => File.Exists(path), "Screenshot was not rendered: " + name);
            object preview = Field(controller, "femalePreview").GetValue(controller)
                ?? Field(controller, "malePreview").GetValue(controller);
            if (preview != null)
            {
                Camera camera = (Camera)Field(preview, "camera").GetValue(preview);
                GameObject model = (GameObject)Field(preview, "modelRoot").GetValue(preview);
                if (!model.activeInHierarchy)
                {
                    preview = Field(controller, "malePreview").GetValue(controller);
                    camera = (Camera)Field(preview, "camera").GetValue(preview);
                }
                camera.Render();
                RenderTexture previous = RenderTexture.active;
                RenderTexture.active = camera.targetTexture;
                var texture = new Texture2D(camera.targetTexture.width, camera.targetTexture.height, TextureFormat.RGBA32, false);
                texture.ReadPixels(new Rect(0, 0, texture.width, texture.height), 0, 0);
                texture.Apply();
                int visible = 0;
                foreach (Color32 pixel in texture.GetPixels32()) if (pixel.a > 20) visible++;
                Require(visible > 500, "Native character preview rendered no visible geometry: " + name);
                File.WriteAllBytes(Path.Combine(directory, name + "-preview.png"), texture.EncodeToPNG());
                UnityEngine.Object.Destroy(texture);
                RenderTexture.active = previous;
                Debug.Log("Creation snapshot: " + path + "; visible preview pixels=" + visible);
            }
        }

        private static IEnumerator VerifyNameInputOnly(CharacterCreationFlowController controller)
        {
            ClickLastButtonByLabel(Screen(controller), "新建存档");
            yield return null;
            if (Screen(controller) != null && Screen(controller).name == "Screen_选择存档")
                ClickLastButtonByLabel(Screen(controller), "新建存档");
            yield return WaitForPage(controller, "body");
            Require(Panel(controller) != null, "Creation panel initialization failed: " + CurrentStatus(controller));
            yield return WaitForTransition(controller);
            ClickOfficial(controller, "NextBtn");
            yield return WaitForPage(controller, "appearance");
            yield return WaitForTransition(controller);
            ClickOfficial(controller, "NextBtn");
            yield return WaitForPage(controller, "name");
            yield return WaitForTransition(controller);

            TMP_InputField name = Deep(Panel(controller).transform, "NameInput").GetComponent<TMP_InputField>();
            Require(name != null, "The official character name input was not imported.");
            string canvasGroups = string.Join(" | ", name.GetComponentsInParent<CanvasGroup>(true).Select(group =>
                group.name + ":enabled=" + group.enabled + ":interactable=" + group.interactable
                + ":blocksRaycasts=" + group.blocksRaycasts));
            Debug.Log("Name input readiness: interactable=" + name.IsInteractable()
                + ":fieldInteractable=" + name.interactable + ":readOnly=" + name.readOnly
                + ":textComponent=" + (name.textComponent != null)
                + ":font=" + (name.textComponent == null || name.textComponent.font == null
                    ? "<null>" : name.textComponent.font.name)
                + ":canvasGroups=" + canvasGroups);
            EventSystem eventSystem = EventSystem.current;
            BaseInputModule inputModule = eventSystem == null ? null : eventSystem.currentInputModule;
            GameObject selected = eventSystem == null ? null : eventSystem.currentSelectedGameObject;
            string systems = string.Join(" | ", UnityEngine.Object.FindObjectsOfType<EventSystem>(true).Select(system =>
                system.name + ":enabled=" + system.isActiveAndEnabled + ":module="
                + (system.currentInputModule == null ? "<null>" : system.currentInputModule.GetType().Name)
                + ":moduleEnabled=" + (system.currentInputModule != null && system.currentInputModule.isActiveAndEnabled)));
            Debug.Log("Name input focus state before assertion: current=" + (eventSystem == null ? "<null>" : eventSystem.name)
                + ":enabled=" + (eventSystem != null && eventSystem.isActiveAndEnabled)
                + ":module=" + (inputModule == null ? "<null>" : inputModule.GetType().Name)
                + ":moduleEnabled=" + (inputModule != null && inputModule.isActiveAndEnabled)
                + ":selected=" + (selected == null ? "<null>" : selected.name)
                + ":fieldActive=" + name.isActiveAndEnabled + ":focused=" + name.isFocused
                + ":systems=" + systems);
            yield return WaitUntil(() => name.isFocused, "The name input did not activate after the page opened.");
            selected = eventSystem == null ? null : eventSystem.currentSelectedGameObject;
            Require(eventSystem != null && eventSystem.isActiveAndEnabled
                && inputModule != null && inputModule.isActiveAndEnabled
                && selected == name.gameObject && name.isFocused,
                "The name page did not focus the input with an active UI input module.");
            eventSystem.SetSelectedGameObject(null);
            Require(!name.isFocused, "The name input did not lose focus before the mouse click.");

            Canvas.ForceUpdateCanvases();
            var rect = (RectTransform)name.transform;
            Vector2 center = RectTransformUtility.WorldToScreenPoint(null, rect.TransformPoint(rect.rect.center));
            var pointer = new PointerEventData(eventSystem)
            {
                button = PointerEventData.InputButton.Left,
                position = center,
                pressPosition = center
            };
            var hits = new List<RaycastResult>();
            eventSystem.RaycastAll(pointer, hits);
            Require(hits.Count > 0, "The naming field had no raycast hit at its center.");
            pointer.pointerCurrentRaycast = pointer.pointerPressRaycast = hits[0];
            GameObject hit = hits[0].gameObject;
            Require(ExecuteEvents.GetEventHandler<IPointerClickHandler>(hit) == name.gameObject,
                "The name input click was intercepted by " + HierarchyPath(hit.transform));
            ExecuteEvents.ExecuteHierarchy(hit, pointer, ExecuteEvents.pointerDownHandler);
            ExecuteEvents.ExecuteHierarchy(hit, pointer, ExecuteEvents.pointerUpHandler);
            ExecuteEvents.ExecuteHierarchy(hit, pointer, ExecuteEvents.pointerClickHandler);
            yield return WaitUntil(() => name.isFocused && eventSystem.currentSelectedGameObject == name.gameObject,
                "Clicking the name input did not restore focus.");

            yield return Capture(controller, "name-input-focused");
            name.ProcessEvent(new Event { type = EventType.KeyDown, character = '测' });
            Require(name.text == "测", "A simulated keyboard character was not accepted by the name input.");
            CharacterCreationDraft draft = (CharacterCreationDraft)Field(controller, "draft").GetValue(controller);
            Require(draft.name == "测", "Keyboard input did not update the character draft.");
            name.ForceLabelUpdate();
            yield return null;
            Debug.Log("Name input rendered text: value=" + name.text + ":label=" + name.textComponent.text
                + ":placeholder=" + (name.placeholder == null ? "<null>" : name.placeholder.enabled.ToString()));
            Require(name.textComponent.text.Contains("测") && (name.placeholder == null || !name.placeholder.enabled),
                "The entered name did not replace the visible placeholder text.");
            var service = (CharacterCreationOfflineService)Field(controller, "service").GetValue(controller);
            string slotId = (string)Field(controller, "slotId").GetValue(controller);
            yield return WaitUntil(() => service.OpenDraft(slotId).name == "测",
                "The name entered after clicking was not persisted in the slot draft.");
            yield return Capture(controller, "name-input-entered");
            name.ProcessEvent(new Event { type = EventType.KeyDown, keyCode = KeyCode.Backspace });
            Require(name.text.Length == 0, "Deleting the name did not restore an empty input.");
            float blinkRate = name.caretBlinkRate;
            name.caretBlinkRate = 0;
            yield return null;
            Canvas.ForceUpdateCanvases();
            var caretRenderer = (CanvasRenderer)typeof(TMP_InputField)
                .GetField("m_CachedInputRenderer", BindingFlags.NonPublic | BindingFlags.Instance).GetValue(name);
            Mesh caretMesh = caretRenderer.GetMesh();
            Require(caretMesh != null && !caretRenderer.cull
                && caretMesh.bounds.size.y * Mathf.Abs(caretRenderer.transform.lossyScale.y) > 0f
                && caretMesh.bounds.size.x * Mathf.Abs(caretRenderer.transform.lossyScale.x) >= 2f,
                "The focused empty name field did not render a caret at least two screen pixels wide.");
            Require(name.placeholder != null && !name.placeholder.enabled,
                "The empty name placeholder overlaps the focused caret.");
            yield return Capture(controller, "name-input-empty-caret");
            name.caretBlinkRate = blinkRate;
            eventSystem.SetSelectedGameObject(null);
            yield return null;
            Require(name.placeholder.enabled, "The empty name placeholder did not return after losing focus.");
            Debug.Log("NAME_INPUT_PASSED: clicking restored focus and simulated Chinese text was saved to the draft.");
            Finish(true, null);
        }

        private static IEnumerator AdvanceToWeapon(CharacterCreationFlowController controller)
        {
            yield return WaitUntil(() => FindTextContaining("这个世界面临着深重的危机") != null,
                "The official FirstStory first dialogue was not presented.");
            Require(FindTextContaining("薇兰") != null, "The FirstStory role name was not presented.");
            yield return Capture(controller, "first-story-dialogue-1");
            ClickStoryNext();
            yield return WaitUntil(() => FindTextContaining("请务必前来") != null,
                "The official FirstStory second dialogue was not presented.");
            Require(FindTextContaining("薇兰") != null, "The second FirstStory role name was not presented.");
            yield return Capture(controller, "first-story-dialogue-2");
            float actionStart = Time.realtimeSinceStartup;
            ClickStoryNext();
            yield return WaitUntil(() =>
            {
                GameObject actor = (GameObject)Field(controller, "firstStoryHomeActor").GetValue(controller);
                return actor != null && Mathf.Abs(Mathf.DeltaAngle(0f, actor.transform.localEulerAngles.z)) > 30f;
            }, "The official StoryStun home action did not animate the created character.");
            yield return Capture(controller, "first-story-stun-approximation");
            yield return WaitUntil(() => Screen(controller) != null
                && Screen(controller).name == "Screen_选择初始职业",
                "FirstStory did not hand off to initial weapon selection.");
            Require(Time.realtimeSinceStartup - actionStart >= 2.9f,
                "FirstStory advanced before the official three-second StoryStun action completed.");
        }

        private static TMP_Text FindTextContaining(string value)
        {
            foreach (TMP_Text text in UnityEngine.Object.FindObjectsOfType<TMP_Text>(true))
                if (text.isActiveAndEnabled && text.text != null && text.text.Contains(value)) return text;
            return null;
        }

        private static void ClickStoryNext()
        {
            foreach (Button button in UnityEngine.Object.FindObjectsOfType<Button>(true))
            {
                if (!button.gameObject.activeInHierarchy || !button.interactable
                    || !button.name.EndsWith("NextBtn", StringComparison.Ordinal)) continue;
                ClickAt(button.gameObject);
                return;
            }
            throw new InvalidOperationException("The official story NextBtn was not available.");
        }

        private static Color ParseHex(string hex)
        {
            if (!ColorUtility.TryParseHtmlString("#" + hex, out Color color)) throw new FormatException("Invalid saved dye: " + hex);
            return color;
        }

        private static void ConfigurePortraitGameView(int width = 720, int height = 1280)
        {
            Assembly editor = typeof(UnityEditor.Editor).Assembly;
            Type sizesType = editor.GetType("UnityEditor.GameViewSizes");
            Type singleton = typeof(ScriptableSingleton<>).MakeGenericType(sizesType);
            object sizes = singleton.GetProperty("instance").GetValue(null);
            object group = sizesType.GetMethod("GetGroup").Invoke(sizes, new[] { Enum.ToObject(editor.GetType("UnityEditor.GameViewSizeGroupType"), 1) });
            Type sizeType = editor.GetType("UnityEditor.GameViewSize");
            Type kind = editor.GetType("UnityEditor.GameViewSizeType");
            object size = Activator.CreateInstance(sizeType, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic,
                null, new object[] { Enum.ToObject(kind, 1), width, height, "Creation acceptance" }, null);
            group.GetType().GetMethod("AddCustomSize").Invoke(group, new[] { size });
            int index = (int)group.GetType().GetMethod("GetTotalCount").Invoke(group, null) - 1;
            Type viewType = editor.GetType("UnityEditor.GameView");
            EditorWindow view = EditorWindow.GetWindow(viewType, false, null, false);
            viewType.GetProperty("selectedSizeIndex", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic).SetValue(view, index);
        }

        private static IEnumerator WaitForPage(CharacterCreationFlowController controller, string page)
        {
            yield return WaitUntil(() => ((CharacterCreationDraft)Field(controller, "draft").GetValue(controller))?.page == page,
                "Character creation page did not become " + page + ".");
        }

        private static IEnumerator WaitForTransition(CharacterCreationFlowController controller)
        {
            double deadline = Time.realtimeSinceStartupAsDouble + 10.0;
            CharacterCreationPerformancePlayer player = (CharacterCreationPerformancePlayer)Field(controller, "performancePlayer").GetValue(controller);
            while (player != null && player.IsTransitionPlaying)
            {
                if (Time.realtimeSinceStartupAsDouble > deadline)
                    throw new TimeoutException("An official character creation animation did not finish.");
                yield return null;
            }
        }

        private static IEnumerator WaitUntil(Func<bool> condition, string error)
        {
            double deadline = Time.realtimeSinceStartupAsDouble + 15.0;
            while (!condition())
            {
                if (Time.realtimeSinceStartupAsDouble > deadline) throw new TimeoutException(error);
                yield return null;
            }
        }

        private static void ClickField(CharacterCreationFlowController controller, string groupName, int index)
        {
            Transform group = Deep(Deep(Deep(Panel(controller).transform, "DIYContent"), groupName), "TabGroup");
            Require(group != null && index >= 0 && index < group.childCount, "Official appearance field group is incomplete: " + groupName);
            Click(group.GetChild(index));
        }

        private static Transform[] OfficialTabItems(Transform group)
        {
            if (group == null) return Array.Empty<Transform>();
            var items = new List<Transform>();
            foreach (Transform child in group)
                if (child.name.StartsWith("CreatePlayerPanelTabGroupItem", StringComparison.Ordinal)
                    || child.GetComponent<Button>() != null || child.GetComponentInChildren<Button>(true) != null)
                    items.Add(child);
            return items.ToArray();
        }

        private static string SelectDifferentOption(CharacterCreationFlowController controller, string current)
        {
            IDictionary items = (IDictionary)Field(controller, "optionItems").GetValue(controller);
            foreach (DictionaryEntry item in items)
            {
                string id = item.Key as string;
                if (id == current) continue;
                Transform target = item.Value as Transform;
                Toggle toggle = target == null ? null : target.GetComponentInChildren<Toggle>(true);
                if (toggle != null) ClickAt(toggle.gameObject);
                else Click(target);
                return id;
            }
            throw new InvalidOperationException("No alternate official appearance option was available for " + current + ".");
        }

        private static void SelectDifferentDye(CharacterCreationFlowController controller)
        {
            IDictionary items = (IDictionary)Field(controller, "dyeItems").GetValue(controller);
            int current = (int)Field(controller, "dyeColorId").GetValue(controller);
            foreach (DictionaryEntry item in items)
            {
                int id = (int)item.Key;
                if (id == current) continue;
                Transform target = item.Value as Transform;
                Toggle toggle = target == null ? null : target.GetComponentInChildren<Toggle>(true);
                if (toggle != null) ClickAt(toggle.gameObject);
                else Click(target);
                return;
            }
            throw new InvalidOperationException("No alternate official dye color was available.");
        }

        private static void OpenCustomColorAndChangeHue(CharacterCreationFlowController controller)
        {
            string initialColor = ActiveAppearance(controller).hair_color;
            Transform colorRoot = Deep(Deep(Panel(controller).transform, "DIYContent"), "ColorGo");
            Transform custom = Deep(colorRoot, "CustomColorItem");
            Toggle toggle = custom == null ? null : custom.GetComponentInChildren<Toggle>(true);
            if (toggle != null) ClickAt(toggle.gameObject);
            else Click(custom);

            Transform sliderNode = Deep(colorRoot, "HSlider");
            Slider slider = sliderNode == null ? null : sliderNode.GetComponent<Slider>();
            Require(slider != null && slider.maxValue > slider.minValue, "Official custom hue slider is unavailable.");
            float value = slider.value >= slider.maxValue ? slider.minValue : slider.value + 1f;
            slider.value = value;
            Require(ActiveAppearance(controller).hair_color != initialColor,
                "Changing the custom hue did not update the selected hair color.");
            foreach (string axis in new[] { "SSlider", "VSlider" })
            {
                Slider channel = Deep(colorRoot, axis).GetComponent<Slider>();
                channel.value = channel.value > channel.minValue ? channel.minValue : channel.maxValue;
                Require(channel.value >= channel.minValue && channel.value <= channel.maxValue,
                    "The custom dye channel is outside the official range: " + axis);
            }
        }

        private static IEnumerator VerifyBodySelection(CharacterCreationFlowController controller,
            CharacterCreationOfflineService service)
        {
            yield return WaitForTransition(controller);
            yield return Capture(controller, "body-male");
            string slotId = (string)Field(controller, "slotId").GetValue(controller);
            var performance = (CharacterCreationPerformancePlayer)Field(controller, "performancePlayer").GetValue(controller);
            foreach (string body in new[] { "female", "male", "female" })
            {
                bool female = body == "female";
                string previewField = female ? "femalePreview" : "malePreview";
                object preview = Field(controller, previewField).GetValue(controller);
                var framePlayer = (CharacterCreationMeshFramePlayer)Field(preview, "framePlayer").GetValue(preview);
                int[] MeshIds() => framePlayer.GetComponentsInChildren<MeshFilter>(true)
                    .Where(filter => filter.gameObject.activeSelf)
                    .Select(filter => filter.sharedMesh.GetInstanceID()).ToArray();
                int[] prepared = MeshIds();
                var clickTime = System.Diagnostics.Stopwatch.StartNew();
                ClickOfficial(controller, female ? "FemaleBtn" : "MaleBtn");
                clickTime.Stop();
                Debug.Log($"Body selection {body} took {clickTime.Elapsed.TotalMilliseconds:F2} ms.");
                Require(prepared.Length > 10 && prepared.SequenceEqual(MeshIds()),
                    "Body selection rebuilt the prepared preview meshes: " + body);
                Require(framePlayer.CurrentFrame == 0, "The prepared preview did not rewind: " + body);
                Require(performance.IsSelectionPlaying(female ? "SelFemale" : "SelMale"),
                    "The original body selection animation did not start: " + body);
                RequireNativePreview(controller, previewField, true);
                RequireNativePreview(controller, female ? "malePreview" : "femalePreview", false);
                yield return WaitUntil(() => framePlayer.CurrentFrame > 0 && service.OpenDraft(slotId).body_type == body,
                    "The body preview did not animate or the draft was not saved: " + body);
                yield return Capture(controller, "body-selected-" + body);
            }

            ClickOfficial(controller, "NextBtn");
            yield return WaitForPage(controller, "appearance");
            yield return WaitForTransition(controller);
            RequireNativePreview(controller, "femalePreview", true);
            yield return Capture(controller, "body-next-appearance");
            Debug.Log("Body selection Play Mode acceptance passed.");
        }

        private static void RequireNativePreview(CharacterCreationFlowController controller,
            string previewField, bool expectedVisible)
        {
            object preview = Field(controller, previewField).GetValue(controller);
            Require(preview != null, "The native character preview was not initialized: " + previewField);
            GameObject modelRoot = (GameObject)Field(preview, "modelRoot").GetValue(preview);
            Require(modelRoot != null && modelRoot.activeInHierarchy == expectedVisible,
                "The native character preview visibility is incorrect: " + previewField);
            if (!expectedVisible) return;
            CharacterCreationMeshFramePlayer player = modelRoot.GetComponent<CharacterCreationMeshFramePlayer>();
            Require(player != null && player.VisiblePartCount > 10,
                "The native character preview is missing official mesh parts: " + previewField);
            foreach (Renderer renderer in modelRoot.GetComponentsInChildren<Renderer>(false))
                if (renderer.enabled && renderer.sharedMaterial != null)
                    return;
            throw new InvalidOperationException("The selected native character preview has no active renderer: " + previewField);
        }

        private static CharacterAppearanceDraft ActiveAppearance(CharacterCreationFlowController controller)
        {
            CharacterCreationDraft draft = (CharacterCreationDraft)Field(controller, "draft").GetValue(controller);
            return draft.body_type == "female" ? draft.bodies.female : draft.bodies.male;
        }

        private static void ClickOfficial(CharacterCreationFlowController controller, string nodeName)
        {
            GameObject panel = Panel(controller);
            Require(panel != null, "Official creation panel is unavailable. " + CurrentStatus(controller));
            Transform node = null;
            foreach (Transform candidate in panel.GetComponentsInChildren<Transform>(false))
                if (candidate.name == nodeName) { node = candidate; break; }
            Require(node != null, "Official character creation control is missing: " + nodeName);
            Click(node);
        }

        private static string CurrentStatus(CharacterCreationFlowController controller)
        {
            Component status = (Component)Field(controller, "status").GetValue(controller);
            if (status is TMP_Text tmp) return tmp.text;
            if (status is Text text) return text.text;
            return "screen=" + (Screen(controller) == null ? "null" : Screen(controller).name);
        }

        private static void Click(Transform target)
        {
            Require(target != null, "Character creation interaction target is missing.");
            Button button = target.GetComponent<Button>() ?? target.GetComponentInChildren<Button>(true);
            Require(button != null && button.interactable, "Character creation control has no active Button: " + target.name);
            ClickAt(button.gameObject);
        }

        private static void ClickAt(GameObject control)
        {
            Canvas.ForceUpdateCanvases();
            RectTransform rect = control.GetComponent<RectTransform>();
            Vector2[] samples =
            {
                new Vector2(0.5f, 0.5f), new Vector2(0.25f, 0.5f), new Vector2(0.75f, 0.5f),
                new Vector2(0.5f, 0.25f), new Vector2(0.5f, 0.75f), new Vector2(0.25f, 0.25f),
                new Vector2(0.75f, 0.25f), new Vector2(0.25f, 0.75f), new Vector2(0.75f, 0.75f)
            };
            foreach (Vector2 sample in samples)
            {
                Vector3 local = rect.rect.min + Vector2.Scale(rect.rect.size, sample);
                var pointer = new PointerEventData(EventSystem.current)
                {
                    button = PointerEventData.InputButton.Left,
                    position = RectTransformUtility.WorldToScreenPoint(null, rect.TransformPoint(local))
                };
                var hits = new List<RaycastResult>();
                EventSystem.current.RaycastAll(pointer, hits);
                foreach (RaycastResult hit in hits)
                {
                    GameObject receiver = ExecuteEvents.GetEventHandler<IPointerClickHandler>(hit.gameObject);
                    if (receiver != control && (receiver == null || !receiver.transform.IsChildOf(control.transform)))
                        continue;
                    ExecuteEvents.Execute(receiver, pointer, ExecuteEvents.pointerClickHandler);
                    return;
                }
            }
            Vector2 center = RectTransformUtility.WorldToScreenPoint(null, rect.TransformPoint(rect.rect.center));
            var fallback = new PointerEventData(EventSystem.current)
            {
                button = PointerEventData.InputButton.Left,
                position = center,
                pressPosition = center,
                pointerPress = control,
                rawPointerPress = control
            };
            Require(ExecuteEvents.Execute(control, fallback, ExecuteEvents.pointerClickHandler),
                "The simulated UI control has no pointer-click handler: " + HierarchyPath(control.transform));
        }

        private static Button FindButtonByHierarchySuffix(string suffix)
        {
            Button button = UnityEngine.Object.FindObjectsOfType<Button>(true).SingleOrDefault(value =>
                value.gameObject.activeInHierarchy && value.interactable
                && HierarchyPath(value.transform).EndsWith(suffix, StringComparison.Ordinal));
            Require(button != null, "The simulated navigation button is missing: " + suffix);
            return button;
        }

        private static Selectable FindSelectableByHierarchySuffix(string suffix)
        {
            Selectable selectable = UnityEngine.Object.FindObjectsOfType<Selectable>(true).SingleOrDefault(value =>
                value.gameObject.activeInHierarchy && value.interactable
                && HierarchyPath(value.transform).EndsWith(suffix, StringComparison.Ordinal));
            Require(selectable != null, "The simulated navigation control is missing: " + suffix);
            return selectable;
        }

        private static string HierarchyPath(Transform transform)
        {
            var names = new Stack<string>();
            for (Transform current = transform; current != null; current = current.parent) names.Push(current.name);
            return "/" + string.Join("/", names.ToArray());
        }

        private static bool TryGetDesktopPoint(GameObject control, out Vector2 desktopPoint)
        {
            desktopPoint = default;
            Canvas.ForceUpdateCanvases();
            RectTransform rect = control.GetComponent<RectTransform>();
            Vector2 screenPoint = RectTransformUtility.WorldToScreenPoint(null, rect.TransformPoint(rect.rect.center));
            Rect window = GameViewContent();
            if (window.width <= 1f || window.height <= 1f) return false;
            float scale = Mathf.Min(window.width / Mathf.Max(1, UnityEngine.Screen.width),
                window.height / Mathf.Max(1, UnityEngine.Screen.height));
            float viewportWidth = UnityEngine.Screen.width * scale;
            float viewportHeight = UnityEngine.Screen.height * scale;
            float viewportX = window.x + (window.width - viewportWidth) * 0.5f;
            float viewportY = window.y + (window.height - viewportHeight) * 0.5f;
            float x = viewportX + screenPoint.x * scale;
            float y = viewportY + (UnityEngine.Screen.height - screenPoint.y) * scale;
            if (x < 0 || y < 0 || x >= UnityEngine.Screen.currentResolution.width
                || y >= UnityEngine.Screen.currentResolution.height)
                return false;
            desktopPoint = new Vector2(x, y);
            return true;
        }

        private static bool MoveCursorWithOs(Vector2 desktopPoint)
        {
            if (desktopPoint.x < 0 || desktopPoint.y < 0
                || desktopPoint.x >= UnityEngine.Screen.currentResolution.width
                || desktopPoint.y >= UnityEngine.Screen.currentResolution.height) return false;
            return SetCursorPos(Mathf.RoundToInt(desktopPoint.x), Mathf.RoundToInt(desktopPoint.y));
        }

        private static Rect GameViewContent()
        {
            Type type = typeof(EditorWindow).Assembly.GetType("UnityEditor.GameView");
            if (type == null) return new Rect(0, 0, 0, 0);
            foreach (EditorWindow window in Resources.FindObjectsOfTypeAll(type))
            {
                Rect position = window.position;
                const float toolbar = 21f;
                return new Rect(position.x + 1f, position.y + toolbar, position.width - 2f,
                    Mathf.Max(1f, position.height - toolbar - 1f));
            }
            return new Rect(0, 0, 0, 0);
        }

        private static void FocusGameView()
        {
            Type type = typeof(EditorWindow).Assembly.GetType("UnityEditor.GameView");
            if (type == null) return;
            foreach (EditorWindow window in Resources.FindObjectsOfTypeAll(type))
            {
                window.Focus();
                window.Repaint();
                IntPtr editorWindow = Process.GetCurrentProcess().MainWindowHandle;
                bool activated = editorWindow != IntPtr.Zero && SetForegroundWindow(editorWindow);
                window.Focus();
                uint foregroundProcess;
                GetWindowThreadProcessId(GetForegroundWindow(), out foregroundProcess);
                Debug.Log("Focus GameView nativeWindow=" + editorWindow + " activated=" + activated
                    + " foregroundProcess=" + foregroundProcess + " editorProcess=" + Process.GetCurrentProcess().Id);
                return;
            }
        }

        private static bool IsEditorForeground()
        {
            GetWindowThreadProcessId(GetForegroundWindow(), out uint foregroundProcess);
            return foregroundProcess == Process.GetCurrentProcess().Id;
        }

        private static CharacterCreationMeshFramePlayer PreviewMeshPlayer(
            CharacterCreationFlowController controller, string previewField)
        {
            object preview = Field(controller, previewField).GetValue(controller);
            GameObject modelRoot = (GameObject)Field(preview, "modelRoot").GetValue(preview);
            CharacterCreationMeshFramePlayer player = modelRoot == null
                ? null : modelRoot.GetComponent<CharacterCreationMeshFramePlayer>();
            Require(player != null, "The native mesh player is unavailable: " + previewField);
            return player;
        }

        private const int MouseEventLeftDown = 0x0002;
        private const int MouseEventLeftUp = 0x0004;

        [DllImport("user32.dll")]
        private static extern bool SetCursorPos(int x, int y);

        [DllImport("user32.dll")]
        private static extern void mouse_event(int flags, int dx, int dy, int data, UIntPtr extraInfo);

        [DllImport("user32.dll")]
        private static extern bool SetForegroundWindow(IntPtr window);

        [DllImport("user32.dll")]
        private static extern IntPtr GetForegroundWindow();

        [DllImport("user32.dll")]
        private static extern uint GetWindowThreadProcessId(IntPtr window, out uint processId);

        private static void ClickByLabel(GameObject root, string label)
        {
            foreach (Button button in root.GetComponentsInChildren<Button>(true))
            {
                if (!button.gameObject.activeInHierarchy || !button.interactable) continue;
                foreach (TMP_Text text in button.GetComponentsInChildren<TMP_Text>(true))
                    if (text.text == label)
                    {
                        ExecuteEvents.Execute(button.gameObject, new PointerEventData(EventSystem.current) { button = PointerEventData.InputButton.Left }, ExecuteEvents.pointerClickHandler);
                        return;
                    }
                foreach (Text text in button.GetComponentsInChildren<Text>(true))
                    if (text.text == label)
                    {
                        ExecuteEvents.Execute(button.gameObject, new PointerEventData(EventSystem.current) { button = PointerEventData.InputButton.Left }, ExecuteEvents.pointerClickHandler);
                        return;
                    }
            }
            throw new InvalidOperationException("Character creation button was not found: " + label);
        }

        private static void ClickLastButtonByLabel(GameObject root, string label)
        {
            Button[] matches = root.GetComponentsInChildren<Button>(true).Where(button =>
                button.gameObject.activeInHierarchy && button.interactable
                && button.GetComponentsInChildren<TMP_Text>(true).Any(text => text.text == label)).ToArray();
            Require(matches.Length > 0, "Character creation button was not found: " + label);
            ClickAt(matches[matches.Length - 1].gameObject);
        }

        private static GameObject Screen(CharacterCreationFlowController controller)
        {
            return (GameObject)Field(controller, "screen").GetValue(controller);
        }

        private static GameObject Panel(CharacterCreationFlowController controller)
        {
            return (GameObject)Field(controller, "officialPanel").GetValue(controller);
        }

        private static Transform Deep(Transform root, string name)
        {
            if (root == null) return null;
            if (root.name == name) return root;
            for (int i = 0; i < root.childCount; i++)
            {
                Transform found = Deep(root.GetChild(i), name);
                if (found != null) return found;
            }
            return null;
        }

        private static FieldInfo Field(object target, string name)
        {
            FieldInfo field = target.GetType().GetField(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
            if (field == null) throw new MissingFieldException(target.GetType().FullName, name);
            return field;
        }

        private static void Require(bool condition, string message)
        {
            if (!condition) throw new InvalidOperationException(message);
        }

        private static void Finish(bool passed, Exception error)
        {
            SessionState.SetInt(ResultKey, passed ? 0 : 1);
            if (error != null) Debug.LogException(error);
            if (EditorApplication.isPlaying) EditorApplication.isPlaying = false;
        }
    }
}
