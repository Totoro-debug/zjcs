using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Cooking;
using Zjcs.Offline.CookingUI;
using Zjcs.Offline.Equipment;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.Cooking;
using Zjcs.Official.World.NativeLabelUI.Framework;
using R = CookingEffectReference;

[InitializeOnLoad]
public static class CookingEffectRulesValidation
{
    const string Active = "Zjcs.CookingEffectRules.Active";
    static string Work => Environment.GetEnvironmentVariable("ZJCS_COOKING_EFFECT_OUTPUT");
    static int checks, errors;
    static bool scopeMet;
    static Dictionary<string, object> reference;
    static CookingEffectRulesValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
                new GameObject("OriginalCookingEffectRulesRunner").AddComponent<Runner>();
        };
    }
    public static void Run()
    {
        string project = Environment.GetEnvironmentVariable("ZJCS_COOKING_EFFECT_PROJECT");
        if (string.IsNullOrEmpty(Work) || string.IsNullOrEmpty(project)
            || Path.GetFullPath(Application.dataPath) != Path.Combine(Path.GetFullPath(project), "Assets"))
            throw new InvalidOperationException("Use the owned isolated cooking source project.");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode();
    }
    sealed class Runner : MonoBehaviour
    {
        IEnumerator Start()
        {
            Application.logMessageReceived += Log;
            yield return null;
            try {
                reference = Map(OfficialEquipmentJson.Parse(File.ReadAllText(Path.Combine(Work, "cooking-effect-reference-inputs.json"))));
                InitializeReference();
                var effects = OfflineCookingEffectCatalog.LoadDefault();
                CheckNumbers(effects); CheckDescriptions(effects); CheckRole(effects); CheckInputIdentity();
                Require(errors == 0 && R.Log.Errors.Count == 0, "Current rules and actual role flows produce no Unity or original numeric diagnostics.");
                Finish(null);
            }
            catch (Exception exception) { Finish(exception); }
        }
    }
    static void Log(string message, string stack, LogType type)
    { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    static void Require(bool value, string detail) { checks++; if (!value) throw new InvalidOperationException(detail); }
    static Dictionary<string, object> Map(object value) => (Dictionary<string, object>)value;
    static IEnumerable<Dictionary<string, object>> Rows(Dictionary<string, object> value, string key)
        => ((List<object>)value[key]).Select(Map);
    static int Int(Dictionary<string, object> row, string key) => Convert.ToInt32(row[key], CultureInfo.InvariantCulture);
    static long Long(Dictionary<string, object> row, string key) => Convert.ToInt64(row[key], CultureInfo.InvariantCulture);
    static List<int> Ints(object value) => ((List<object>)value).Select(item => Convert.ToInt32(item, CultureInfo.InvariantCulture)).ToList();
    static Dictionary<R.PropType, long> Props(Dictionary<string, object> row)
        => row.ToDictionary(pair => (R.PropType)int.Parse(pair.Key, CultureInfo.InvariantCulture), pair => Convert.ToInt64(pair.Value, CultureInfo.InvariantCulture));
    static void InitializeReference()
    {
        var parser = R.Parsers.Instance;
        foreach (var row in Rows(reference, "Scopes"))
            parser.StatusEffectScopeInfoParser.Rows.Add(Int(row, "Id"), new R.StatusEffectScopeInfo {
                Condition = row["Condition"] == null ? null : new R.Condition { Met = () => scopeMet }
            });
        foreach (var row in Rows(reference, "Statuses"))
            parser.StatusEffectInfoParser.Rows.Add(Int(row, "ClassId"), new R.StatusEffectInfo {
                ClassId = Int(row, "ClassId"), MaxActivateTimes = Int(row, "MaxActivateTimes"),
                ActivateModeType = (R.StatusEffectActivateModeType)Int(row, "ActivateModeType"),
                IsReduceOncePerPlay = (bool)row["IsReduceOncePerPlay"], Scopes = Ints(row["Scopes"]), FightStatusIds = Ints(row["FightStatusIds"])
            });
        foreach (var row in Rows(reference, "Entities"))
            parser.EntityPropParser.Rows.Add(Int(row, "EntityId"), new R.EntityProp {
                RankPropId = Int(row, "RankPropId"), GroupLevelPropId = Int(row, "GroupLevelPropId"), PropFactors = Props(Map(row["PropFactors"]))
            });
        foreach (var row in Rows(reference, "Groups"))
            parser.EntityPropGroupLevelInfoParser.Rows.Add((Int(row, "GroupId"), Int(row, "SubRank")),
                new R.EntityPropGroupLevelInfo { LevelPropId = Int(row, "LevelPropId") });
        foreach (var pair in Map(reference["Properties"])) {
            int id = int.Parse(pair.Key, CultureInfo.InvariantCulture); var table = Map(pair.Value);
            parser.LevelPropParser.Rows.Add(id, Map(table["rows"]).ToDictionary(row => int.Parse(row.Key, CultureInfo.InvariantCulture), row => Props(Map(row.Value))));
            parser.LevelPropParser.Maximum.Add(id, Int(table, "max"));
        }
        foreach (var row in Rows(reference, "Defaults"))
            parser.LevelPropParser.Defaults.Add(Int(row, "ClassId"), (Ints(row["PropTypes"]).Select(id => (R.PropType)id).ToList(), Long(row, "DefaultValue")));
        parser.CookingPropEffectFullInfoParser.Initialize(Rows(reference, "Tiers").Select(row => new R.CookingPropEffectFullInfo {
            CookingId = Int(row, "CookingId"), Efficiency = Int(row, "Efficiency"), StartCount = Long(row, "StartCount")
        }).ToArray());
        var ranks = Rows(reference, "Items").ToDictionary(row => Int(row, "ClassId"), row => Int(row, "Rank"));
        foreach (var row in Rows(reference, "Cooking")) {
            int id = Int(row, "Id"); var recipe = new R.CookingInfo { Id = id, ItemInfo = new R.ItemInfo { Rank = ranks[id] } };
            foreach (var pair in Map(row["EffectInfos"])) {
                var effect = Map(pair.Value); R.CookingExtraInfoBase value;
                switch ((string)effect["_type"]) {
                    case "CookingExtraInfoRecovery": value = new R.CookingExtraInfoRecovery {
                        CurePercent = Convert.ToSingle(effect["CurePercent"], CultureInfo.InvariantCulture), CureValue = Convert.ToDouble(effect["CureValue"], CultureInfo.InvariantCulture) }; break;
                    case "CookingExtraInfoBuff": value = new R.CookingExtraInfoBuff { StatusEffectId = Int(effect, "StatusEffectId") }; break;
                    case "CookingExtraInfoProp": value = new R.CookingExtraInfoProp {
                        PropId = Int(effect, "PropId"), PropTypes = Ints(effect["PropTypes"]).Select(prop => (R.PropType)prop).ToList() }; break;
                    default: throw new InvalidOperationException("Unbound original cooking effect: " + effect["_type"]);
                }
                recipe.EffectInfos.Add((R.CookingEffectType)int.Parse(pair.Key, CultureInfo.InvariantCulture), value);
            }
            parser.CookingInfoParser.Rows.Add(id, recipe);
        }
    }
    static void Equal(IReadOnlyDictionary<R.PropType, long> expected, IReadOnlyDictionary<int, long> actual, string detail)
    {
        Require(expected.Select(pair => (int)pair.Key).SequenceEqual(actual.Keys)
            && expected.All(pair => actual[(int)pair.Key] == pair.Value), detail);
    }
    static void CheckNumbers(OfflineCookingEffectCatalog effects)
    {
        var parser = R.Parsers.Instance;
        var numericText = Resources.Load<TextAsset>("Cooking/cooking-skill-properties-current").text;
        string Digest(string text) { using var sha = System.Security.Cryptography.SHA256.Create(); return BitConverter.ToString(sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(text))).Replace("-", "").ToLowerInvariant(); }
        var numeric = FightOfficialCombatCatalog.LoadSkillPropertyInput(numericText, Digest(numericText), OfflineCookingEffectCatalog.Manifest);
        foreach (int id in parser.EntityPropParser.Rows.Keys) {
            Equal(R.BattleFormula.Instance.CalcSkillProps(parser.EntityPropParser.Get(id), 1, 1, R.SubRank.Norank), effects.SkillProperties(id),
                "Every actual cooking buff uses the original fixed-rank skill calculation and property order: " + id);
            foreach (int rank in new[] { 1, 2, 10 }) foreach (int level in new[] { 0, 1, 2, 500 })
                Equal(R.BattleFormula.Instance.CalcSkillProps(parser.EntityPropParser.Get(id), rank, level, R.SubRank.Norank),
                    numeric.CalculateSkillProps(id, rank, level, 1), "The shared calculator retains current explicit zeros, defaults, rank scaling and truncation: " + id + "/" + rank + "/" + level);
        }
        foreach (var recipe in parser.CookingInfoParser.Rows.Values.Where(row => row.HaveEffect(R.CookingEffectType.Prop))) {
            Require(parser.CookingPropEffectFullInfoParser.TryGetInfos(recipe.Id, out var tiers), "Every original permanent recipe retains its effect tiers.");
            var counts = new HashSet<long> { long.MinValue, -1, 0, 1, 2, 1000000, long.MaxValue };
            foreach (var tier in tiers) foreach (long value in new[] { tier.StartCount, tier.EndCount })
                foreach (long offset in new[] { -1L, 0L, 1L }) counts.Add(value + offset);
            foreach (long count in counts) {
                var expected = new Dictionary<R.PropType, long>(); R.BattleFormula.Instance.CalcCookingPropValue(recipe, count, ref expected);
                Equal(expected, effects.PermanentProperties(recipe.Id, count), "Permanent properties retain original tier boundaries, zero entries, float conversion and unchecked accumulation: " + recipe.Id + "/" + count);
            }
        }
    }
    static void CheckDescriptions(OfflineCookingEffectCatalog effects)
    {
        var cooking = OfficialCookingCatalog.LoadDefault();
        var rawTexts = Map(reference["Texts"]);
        string RawReference(string key) => (string)rawTexts[key];
        var originalReplacer = new WorldTextReplacer(RawReference);
        var actualReplacer = new WorldTextReplacer(key => effects.Texts[key]);
        string OriginalText(string key) => originalReplacer.ReplaceText(RawReference(key));
        string ActualText(string key) => actualReplacer.ReplaceText(effects.Texts[key]);
        R.LanguageManager.Instance.Text = OriginalText;
        R.LanguageManager.Instance.Format = (key, args) => string.Format(CultureInfo.CurrentCulture, OriginalText(key), args);
        CultureInfo previous = CultureInfo.CurrentCulture;
        try {
            foreach (string culture in new[] { "zh-CN", "en-US", "fr-FR" }) {
                CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo(culture);
                foreach (bool available in new[] { false, true }) foreach (bool met in new[] { false, true }) {
                    scopeMet = met; R.MeManager.MainPlayer = available ? new R.Player() : null;
                    var actual = new OfflineCookingDescriptions(cooking, effects, ActualText,
                        (key, args) => string.Format(CultureInfo.CurrentCulture, ActualText(key), args), () => available, condition => met);
                    foreach (var recipe in cooking.Recipes) {
                        var label = new R.MultiLanguageText(); R.LanguageUtils.SetCookingFormulaDesc(label, recipe.id);
                        Require(actual.TryGetDescription(recipe.id, out string description) && label.Key == "{0}" && description == (string)label.Args[0],
                            "Complete original cooking description, effect order, scope gating, names, grouping and formatting: " + recipe.id + "/" + culture + "/" + available + "/" + met);
                    }
                    Require(!actual.TryGetDescription(-1, out _), "An absent cooking configuration never replaces an existing label.");
                    foreach (var row in R.Parsers.Instance.StatusEffectInfoParser.Rows.Values)
                        Require(row.GetVaildShowScopes(R.MeManager.MainPlayer).SequenceEqual(effects.Status(row.ClassId).GetVaildShowScopes(actual.ScopeLimited)),
                            "Original visible scope filtering always includes its first configured scope: " + row.ClassId);
                }
            }
        }
        finally { CultureInfo.CurrentCulture = previous; }
    }
    static void CheckRole(OfflineCookingEffectCatalog effects)
    {
        string root = Path.Combine(Work, "isolated-saves");
        var creation = CharacterCreationOfflineService.OpenDefault(root); string slot = creation.CreateSlot();
        var draft = creation.OpenDraft(slot); draft.name = "料理效果";
        Require(creation.TryCreateCharacter(slot, draft, out string error)
            && creation.TrySetInitialWeapon(slot, CharacterCreationOfflineService.SwordInitialWeaponType, out error), "Create the isolated actual role: " + error);
        var profiles = new ProfileSlotCatalog(root); var profile = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
        var permanent = R.Parsers.Instance.CookingInfoParser.Rows.Values.Where(row => row.HaveEffect(R.CookingEffectType.Prop)).ToArray();
        Require(profile.ApplyInventoryTransaction("cooking-effect:uses", save => {
            save.Player.CharacterProperties.CookingUses.Clear();
            for (int index = 0; index < permanent.Length; index++)
                save.Player.CharacterProperties.CookingUses.Add(new OfflineCookingUse { CookingId = permanent[index].Id, UseTimes = new[] { 0, 1, 2, 10, 1000 }[index % 5] });
        }).IsApplied, "Commit actual role cooking-use records at different original effect tiers.");
        var original = new Dictionary<int, R.PlayerCookingDataWrap>();
        foreach (var use in profile.Save.Player.CharacterProperties.CookingUses)
            original.Add(use.CookingId, new R.PlayerCookingDataWrap { Info = R.Parsers.Instance.CookingInfoParser.Get(use.CookingId), UseTimes = use.UseTimes });
        var expected = R.BattleFormula.Instance.CalcAllCookingProps(original);
        var source = new OfflineCharacterConfiguredPropSource(OfficialCharacterAssetCatalog.LoadDefault().Load(), CharacterPropHandleType.Cooking);
        string saved = JsonUtility.ToJson(profile.Save);
        Equal(expected, source.CalculateProps(profile.Save.Player), "The actual character property source shares the same current original cooking effect implementation as descriptions.");
        Require(JsonUtility.ToJson(profile.Save) == saved, "Cooking property queries never modify the actual role.");
        var cold = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
        Equal(expected, source.CalculateProps(cold.Save.Player), "Separate disk reload restores actual use counts and recomputes the same original property chunk.");
        Require(JsonUtility.ToJson(cold.Save) == saved, "Cold use-count recovery preserves the complete saved role.");
    }
    static void CheckInputIdentity()
    {
        string effects = Resources.Load<TextAsset>("Cooking/cooking-effects-current").text;
        string numeric = Resources.Load<TextAsset>("Cooking/cooking-skill-properties-current").text;
        string hashes = Resources.Load<TextAsset>("Cooking/cooking-effects-current-hashes").text;
        foreach (bool alterEffects in new[] { false, true }) {
            bool rejected = false;
            try { OfflineCookingEffectCatalog.Load(effects + (alterEffects ? " " : ""), numeric + (alterEffects ? "" : " "), hashes); }
            catch (InvalidOperationException) { rejected = true; }
            Require(rejected, "Modified current effect or skill-property input is rejected before role/UI use.");
        }
    }
    static void Finish(Exception exception)
    {
        SessionState.SetBool(Active, false); Application.logMessageReceived -= Log;
        if (exception == null) {
            File.WriteAllText(Path.Combine(Work, "result.json"), "{\"success\":true,\"checks\":" + checks + "}");
            Debug.Log("COOKING_EFFECT_RULES_PASSED: " + checks);
        }
        else { File.WriteAllText(Path.Combine(Work, "failure.json"), JsonUtility.ToJson(new Failure { error = exception.ToString(), checks = checks })); Debug.LogException(exception); }
        EditorApplication.Exit(exception == null ? 0 : 1);
    }
    [Serializable] sealed class Failure { public string error; public int checks; }
}
