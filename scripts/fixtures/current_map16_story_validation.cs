using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Presentation.World;

public static class CurrentMap16StoryValidation
{
    const string Key = "Zjcs.CurrentMap16Story";
    [InitializeOnLoadMethod] static void Hook()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Map16 story data validation").AddComponent<CurrentMap16StoryRunner>();
        };
    }
    public static void Run()
    {
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Key, true);
        EditorApplication.isPlaying = true;
    }
    internal static void Finish(string error)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "map16-story-result.json"),
            new JObject { ["passed"] = error == null, ["error"] = error,
                ["graphs"] = 7, ["nodes"] = 94, ["options"] = 6 }.ToString());
        SessionState.SetBool(Key, false);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

public sealed class CurrentMap16StoryRunner : MonoBehaviour
{
    static void Require(bool value, string reason) { if (!value) throw new InvalidDataException(reason); }
    void Start()
    {
        try { Check(); CurrentMap16StoryValidation.Finish(null); }
        catch (Exception error) { Debug.LogException(error); CurrentMap16StoryValidation.Finish(error.ToString()); }
    }
    static void Check()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        foreach (var row in JObject.Parse(File.ReadAllText(Path.Combine(work, "map16-story-validation-fixture.json")))["files"])
        {
            var asset = AssetDatabase.LoadAssetAtPath<TextAsset>((string)row["path"]);
            using (var sha = SHA256.Create())
                Require(asset && BitConverter.ToString(sha.ComputeHash(asset.bytes)).Replace("-", "").ToLowerInvariant() == (string)row["sha256"],
                    "Unity must import the exact selected candidate bytes");
        }
        var raw = JObject.Parse(Resources.Load<TextAsset>("Map16/story-source").text);
        var data = JsonUtility.FromJson<Map10RuntimeStoryData>(Resources.Load<TextAsset>("Map16/stories").text);
        Require(!string.IsNullOrEmpty(data.manifest) && data.mapClassId == 16, "Production story DTO source gate");
        var graphs = data.stories.Concat(data.subgraphs).ToArray();
        Require(data.stories.Length == 6 && data.subgraphs.Length == 1 && graphs.Sum(g => g.nodes.Length) == 94, "Installed graph closure");
        foreach (var graph in graphs)
        {
            var original = raw["graphs"][graph.key]["nodes"];
            Require(original.Count() == graph.nodes.Length, "Every installed original node must load");
            foreach (var node in graph.nodes)
            {
                Require(JToken.DeepEquals(original[node.id.ToString()], JObject.Parse(node.sourceJson)), "Original node fields must survive normalization");
                foreach (var port in node.ports)
                foreach (var connection in port.connections)
                    Require(graph.nodes.Any(n => n.id == connection.nodeId && n.ports.Any(p => p.name == connection.port)), "Graph connections must resolve");
            }
        }
        Require(data.storyOptions.Length == 6, "All installed choices must load");
        foreach (var option in data.storyOptions)
        {
            var source = raw["storyOptions"].Single(row => (int)row["Id"] == option.Id && (string)row["StoryName"] == option.StoryName);
            Require(source["Text"] == null && !string.IsNullOrEmpty(option.Text)
                && option.Text == (string)raw["localization"]["story_" + option.StoryName + "_" + option.Id + "_option"],
                "Removed source Text must resolve through the current original localization");
        }
        var submit = data.subgraphs.Single(g => g.key == "SubmitRopes");
        var invoke = JObject.Parse(submit.nodes.Single(n => n.id == 97).sourceJson);
        Require((int)invoke["DisableStoryShadyBegin"] == 1 && (int)invoke["EnableStoryShadyBegin"] == 0,
            "Preserve the new flag and its original disabled entry-shady condition in the subgraph");
        Require(graphs.Sum(g => g.dialogueGroups.Sum(d => d.Lines.Length)) == 45 && data.dialogRoles.Length == 2, "All installed dialogues and roles");
        Require(data.handInItems.Length == 1 && data.handInItems[0].Items.Single().ItemId == 43039
            && data.handInItems[0].Items[0].Count == 5, "Original five-rope hand-in binding");
    }
}
