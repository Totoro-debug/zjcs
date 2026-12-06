using System;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using Zjcs.Presentation.Home;

static class HomeLevelNoticeValidation
{
    static void Require(bool value, string message)
    {
        if (!value) throw new Exception(message);
    }

    static void Main(string[] args)
    {
        var root = args[0];
        var source = JObject.Parse(File.ReadAllText(Path.Combine(root, "assets/reference/home-level-notice-source-manifest.json")));
        var scene = JObject.Parse(File.ReadAllText(Path.Combine(root, "unity/Assets/StreamingAssets/Home/scene.json")));
        var texts = ((JArray)scene["strings"]).ToDictionary(row => (string)row["key"], row => (string)row["value"]);
        foreach (var key in new[] { "home_notice_Level_ui", "home_notice_Level_tip" })
            Require(texts[key] == (string)source["texts"][key], "Runtime language differs from selected original: " + key);

        int? level = 3;
        var notice = new HomeFurnitureConditionNotice(() => level, key => texts[key]);
        notice.Refresh(); // A native notice may refresh before attaching its text callback.
        string actualKey = null;
        object[] actualArgs = null;
        notice.OnNoticeTxtUpdate = (key, values) => { actualKey = key; actualArgs = values; };
        notice.Refresh();
        Require(actualKey == "home_notice_Level_ui" && actualArgs.Length == 1 && (int)actualArgs[0] == 3,
            "Native text control must receive the original language key and separate target argument");
        Require(notice.MessageTip() == "达到3级可解锁该功能", "Bed must use the original click notice");
        level = 30;
        notice.Refresh();
        Require((int)actualArgs[0] == 30 && notice.MessageTip() == "达到30级可解锁该功能",
            "Reused notice must resolve the current furniture target for both text and click feedback");
        Require(!notice.OnUpdate(1), "Level notices do not request timed refreshes");
        level = null;
        notice.Refresh();
        Require(actualArgs.Length == 0 && notice.MessageTip() == "尚未满足解锁条件",
            "Legacy non-level fallback is preserved until its separate original notice migration");
        Console.WriteLine("HOME_LEVEL_NOTICE_PASSED: selected runtime language, original key/argument binding, current target, click feedback and refresh lifecycle");
    }
}
