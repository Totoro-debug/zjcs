using System;
using System.Collections;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.Story;
using Zjcs.Presentation.Combat;

[InitializeOnLoad]
public static class StoryStateWaitRuntimeValidation
{
    const string Active = "Zjcs.StoryStateWaitValidation.Active";
    static StoryStateWaitRuntimeValidation()
    {
        EditorApplication.playModeStateChanged += state =>
        {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
            {
                AudioListener.volume = 0;
                Application.runInBackground = true;
                new GameObject("Isolated story state waits").AddComponent<Runner>();
            }
        };
    }

    public static void Run()
    {
        SessionState.SetBool(Active, true);
        EditorApplication.EnterPlaymode();
    }

    static void Require(bool condition, string message)
    { if (!condition) throw new InvalidOperationException(message); }

    public sealed class Runner : MonoBehaviour
    {
        IEnumerator Start()
        {
            IEnumerator test = Check();
            while (true)
            {
                bool more;
                try { more = test.MoveNext(); }
                catch (Exception error)
                {
                    Debug.LogException(error);
                    SessionState.SetBool(Active, false);
                    EditorApplication.Exit(1);
                    yield break;
                }
                if (!more) break;
                yield return test.Current;
            }
            SessionState.SetBool(Active, false);
            Debug.Log("STORY_STATE_WAIT_RUNTIME_PASSED");
            EditorApplication.Exit(0);
        }

        IEnumerator Check()
        {
            Time.timeScale = 1;
            bool ready = false, masked = false;
            int resets = 0;
            var entry = StoryStateWaits.EnterGame(() => ready, () => Time.timeAsDouble,
                () => resets++, value => masked = value, true);
            Require(entry.MoveNext() && masked && resets == 1, "Entry waits with the requested mask");
            yield return null;
            Require(entry.MoveNext(), "No entry completion without an initialized battle");
            ready = true;
            int readyFrame = Time.frameCount;
            Require(entry.MoveNext() && masked, "Readiness requires another frame");
            yield return null;
            Require(Time.frameCount > readyFrame && !entry.MoveNext() && !masked, "Complete after the next frame and clear the mask");

            bool moving = true;
            double began = Time.timeAsDouble;
            var move = StoryStateWaits.PlayerAction(() => moving, true, () => Time.timeAsDouble,
                () => resets++, value => masked = value, true);
            Require(move.MoveNext() && masked, "Movement waits while the player is moving");
            while (Time.timeAsDouble - began < .21)
            {
                Require(move.MoveNext(), "Movement cannot complete while its action remains active");
                yield return null;
            }
            moving = false;
            Require(!move.MoveNext() && !masked, "The current movement state completes the wait after its initial delay");
            began = Time.timeAsDouble;
            move = StoryStateWaits.PlayerAction(() => false, true, () => Time.timeAsDouble,
                () => resets++, value => masked = value, true);
            while (move.MoveNext()) yield return null;
            Require(Time.timeAsDouble - began >= .2 && !masked, "An already stopped player also waits the original 0.2 seconds");
            var controller = new GameObject("Empty shared battle lifecycle").AddComponent<OfficialBattleRuntimeController>();
            Require(!controller.IsInitialized, "An allocated battle controller is not initialized");
            controller.DisposeSession();
            Require(!controller.IsInitialized, "A disposed controller cannot satisfy battle entry");
            Destroy(controller.gameObject);
        }
    }
}
