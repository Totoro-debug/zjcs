using System;
using System.Collections;
using System.IO;
using UnityEngine;
using Zjcs.Offline.BattleNativePlayables;
using Zjcs.Official.BattleBgm;

public sealed class CurrentBattleSoundPackagesRunner : MonoBehaviour
{
    [Serializable] sealed class Fixture { public Entry[] events; }
    [Serializable] sealed class Entry { public uint id; public string name, package; }
    public Action<string> Completed;
    int errors;
    void OnEnable() => Application.logMessageReceived += Observe;
    void OnDisable() => Application.logMessageReceived -= Observe;
    void Observe(string message, string stack, LogType type)
    { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    static void Require(bool value, string reason)
    { if (!value) throw new InvalidOperationException("Current native sound packages: " + reason); }
    IEnumerator Start()
    {
        var checks = Check();
        while (true)
        {
            bool next;
            try { next = checks.MoveNext(); }
            catch (Exception error) { Debug.LogException(error); Completed?.Invoke(error.ToString()); yield break; }
            if (!next) break;
            yield return checks.Current;
        }
        Completed?.Invoke(errors == 0 ? null : "Unity/native errors: " + errors);
    }
    IEnumerator Check()
    {
        var fixture = JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(
            Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "current-battle-sound-events.json")));
        var camera = new GameObject("Current complete native package camera").AddComponent<Camera>();
        using (var lease = OfflineBattleWwiseRuntime.Acquire(camera.transform, 1000))
        {
            OfflineBattleWwiseRuntime.WindowMusicManager();
            var emitter = FindObjectOfType<BgmGameObject>().gameObject;
            foreach (var entry in fixture.events)
            {
                uint playing = AkSoundEngine.PostEvent(entry.id, emitter);
                Require(playing != 0, "native event post: " + entry.package + "/" + entry.name);
                yield return new WaitForSecondsRealtime(.4f);
                Require(AkSoundEngine.GetEventIDFromPlayingID(playing) == entry.id,
                    "native event is playing: " + entry.package + "/" + entry.name);
                AkSoundEngine.StopPlayingID(playing);
                yield return new WaitForSecondsRealtime(.1f);
                Require(errors == 0, "native dependencies resolved: " + entry.name);
            }
        }
        Destroy(camera.gameObject);
        var owner = FindObjectOfType<OfflineBattleWwiseRuntime>(); if (owner) Destroy(owner.gameObject);
        yield return null;
        Require(errors == 0, "complete bank loading, playback and engine disposal");
        Debug.Log("CURRENT_BATTLE_SOUND_PACKAGES_PASSED all current configured packages loaded, representative source events played through each changed bank, stopped and disposed without native errors.");
    }
}
