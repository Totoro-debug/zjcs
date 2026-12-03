using System;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.ProfessionUI;
using Zjcs.Presentation.Character;

// Animation-only 24269 and skeleton-following 24299 use the native player.
// Other captures retain an empty owner; 24299 excludes body renderer samples.
public sealed class CurrentFirstPromotionStatusAnimationOwner : IDisposable
{
    readonly OfflineProfessionBattlePlayerResources resources;
    readonly OfflineProfessionBattlePlayerResources.Player player;
    Vector3[] floatingPose;
    public bool Floating { get; private set; }
    public bool PoseAdvanced { get; private set; }
    public GameObject Root => player.Actor.Root;
    public Renderer[] OriginalRenderers { get; private set; }
    public CurrentFirstPromotionStatusAnimationOwner(string work)
    {
        string saves = Path.Combine(work, "animation-owner-" + Guid.NewGuid().ToString("N"));
        var creation = CharacterCreationOfflineService.OpenDefault(saves);
        string slot = creation.CreateSlot();
        var draft = creation.OpenDraft(slot); draft.name = "资源测试";
        if (!creation.TryCreateCharacter(slot, draft, out string error)) throw new Exception(error);
        var profile = OfflineMainlineProgressSession.OpenCharacter(new ProfileSlotCatalog(saves), slot);
        var data = OfficialCharacterAssetCatalog.LoadDefault().Load();
        resources = new OfflineProfessionBattlePlayerResources();
        player = resources.Create(null, 10001, () => { profile.Reload(); return profile.Save.Player; }, item => data.ItemType(item));
        OriginalRenderers = Root.GetComponentsInChildren<Renderer>(true);
    }
    public void Observe()
    {
        resources.Update();
        var animator = player.Actor.Animator;
        bool floating = animator.GetCurrentAnimatorClipInfo(0).Any(c => c.clip && c.clip.name.Contains("floating"))
            || animator.GetNextAnimatorClipInfo(0).Any(c => c.clip && c.clip.name.Contains("floating"));
        if (!floating) return;
        var vertices = Root.GetComponentsInChildren<MeshFilter>().Where(f => f.sharedMesh)
            .SelectMany(f => f.sharedMesh.vertices).ToArray();
        if (vertices.Length == 0) throw new Exception("Native floating player has no actual mesh");
        if (vertices.Any(v => !float.IsFinite(v.x) || !float.IsFinite(v.y) || !float.IsFinite(v.z)))
            throw new Exception("Native floating geometry is nonfinite");
        Floating = true;
        if (floatingPose == null) floatingPose = vertices;
        else PoseAdvanced |= vertices.Length != floatingPose.Length
            || vertices.Where((v, i) => (v - floatingPose[i]).sqrMagnitude > 1e-10f).Any();
    }
    public void RequireAnimation()
    {
        if (!Floating || !PoseAdvanced) throw new Exception("Native status did not animate the actual floating player mesh");
    }
    public void Dispose() { player.Dispose(); resources.Dispose(); }
}
