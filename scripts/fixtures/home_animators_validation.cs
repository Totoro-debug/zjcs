using System;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;

public static class HomeAnimatorsValidation
{
    public static void Run()
    {
        try
        {
            JObject source = JObject.Parse(Resources.Load<TextAsset>("Home/HomeAnimatorValidation").text);
            JProperty[] roots = ((JObject)source["controllers"]).Properties()
                .Where(value => value.Name.StartsWith("AnimatorOverrideController:", StringComparison.Ordinal)
                    && ((string)value.Value["resource"]).Contains("/Anim/Home/")).ToArray();
            Require(roots.Length == 4, "Both sexes and source weapon families have their original Home controllers");
            foreach (JProperty row in roots)
            {
                var original = Resources.Load<RuntimeAnimatorController>((string)row.Value["resource"]);
                Require(original, "Original Home controller imports: " + row.Name);
                var owner = new GameObject("HomeAnimatorValidation");
                var animator = owner.AddComponent<Animator>();
                var controller = new AnimatorOverrideController(original);
                animator.runtimeAnimatorController = controller;
                animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                animator.Update(0);
                try
                {
                    foreach (JProperty motion in ((JObject)source["forced_motions"]).Properties())
                    {
                        var clip = Resources.Load<AnimationClip>((string)motion.Value["resource"]);
                        Require(clip && clip.name == motion.Name, "Forced action imports its original clip object");
                        Require(clip.isLooping == (bool)motion.Value["loop"]
                            && Mathf.Abs(clip.length - (float)motion.Value["duration"]) < .00001f,
                            "Forced action retains the original clip duration and loop setting");
                        string key = clip.isLooping ? "HomeLoop" : "HomeOnce";
                        controller[key] = clip;
                        animator.ResetTrigger("HomeLoop");
                        animator.ResetTrigger("HomeOnce");
                        animator.SetTrigger(key);
                        animator.Update(0);
                        animator.Update(.05f);
                        Require(animator.GetCurrentAnimatorClipInfo(0).Concat(animator.GetNextAnimatorClipInfo(0))
                            .Any(value => value.clip == clip), "Original Home state machine plays " + motion.Name + " in " + row.Name);
                    }
                }
                finally
                {
                    UnityEngine.Object.DestroyImmediate(owner);
                    UnityEngine.Object.DestroyImmediate(controller);
                }
            }
            Debug.Log("HOME_ANIMATORS_PASSED: all four original Home controllers import and play both forced motion objects through their original HomeLoop/HomeOnce triggers.");
            EditorApplication.Exit(0);
        }
        catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
    }

    private static void Require(bool value, string message)
    { if (!value) throw new InvalidOperationException(message); }
}
