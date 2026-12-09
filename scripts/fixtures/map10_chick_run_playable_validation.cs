using System;
using System.Collections;
using UnityEditor.Animations;
using UnityEngine;
using Zjcs.Offline.World.MainlineStoryPlayables;
using Zjcs.Official.StoryAnimation;
using Zjcs.Official.StoryPlayables;

public static class Map10ChickRunPlayableValidation
{
    static void Require(bool value, string reason) { if (!value) throw new InvalidOperationException(reason); }
    public static IEnumerator Check()
    {
        var prefab = Resources.Load<GameObject>("Map10/NativeStoryPlayables/8417_run");
        Require(prefab && prefab.GetComponentsInChildren<Transform>(true).Length == 2,
            "The complete original chick-run hierarchy imports");
        var sequence = prefab.GetComponent<MyPlayableSequence>();
        var animation = prefab.GetComponentInChildren<MyPlayableAnimator>(true);
        Require(sequence && sequence.myPlayables.Count == 1 && sequence.myPlayables[0].myTime == 0
            && sequence.myPlayables[0].myPlayable == animation && animation.GetComponent<ApplyBySource>(),
            "The original sequence retains its timed component and source binding");
        Require(animation.myBoolParam == "run" && animation.myBoolValue && animation.myDuration == -1
            && animation.myEndResumeParam, "The source run parameter and indefinite duration are retained");
        // Exercise original playback over a controlled Animator port. This does
        // not certify the chick's model, route or complete rescue graph.
        var owner = new GameObject("Original chick-run manager fixture");
        var actor = new GameObject("Controlled Animator target");
        var controller = new AnimatorController();
        controller.AddParameter("run", AnimatorControllerParameterType.Bool);
        controller.AddLayer("Base Layer");
        controller.layers[0].stateMachine.AddState("Idle");
        var animator = actor.AddComponent<Animator>();
        animator.runtimeAnimatorController = controller;
        var scope = MainlineStoryPlayableScope.AttachTo(owner);
        foreach (bool previous in new[] { false, true })
        {
            animator.SetBool("run", previous);
            var instance = scope.Play(prefab, actor, actor);
            yield return null;
            Require(instance && instance.myStatus != MyPlayable.PlayableStatus.Stop && animator.GetBool("run"),
                "The original nested animator starts through the actual manager and center");
            yield return new WaitForSeconds(.15f);
            Require(instance.myStatus != MyPlayable.PlayableStatus.Stop,
                "The source indefinite animation waits for the movement owner to stop it");
            instance.Stop(true);
            yield return null;
            Require(animator.GetBool("run") == previous,
                "Stopping the actual pooled sequence restores the previous run parameter");
        }
        animator.SetBool("run", false);
        scope.Play(prefab, actor, actor);
        yield return null;
        Require(animator.GetBool("run"), "The pooled sequence starts again before map-scope disposal");
        scope.Dispose();
        Require(!animator.GetBool("run"), "Disposing the map scope restores the target before releasing the pool");
        UnityEngine.Object.Destroy(actor); UnityEngine.Object.Destroy(owner); UnityEngine.Object.Destroy(controller);
        yield return null;
        Debug.Log("MAP10_CHICK_RUN_ORIGINAL_PLAYABLE_PASSED");
    }
}
