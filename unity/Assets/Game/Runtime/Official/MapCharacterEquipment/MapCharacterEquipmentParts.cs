using System;
using UnityEngine;

namespace Zjcs.Official.MapCharacterEquipment
{
    public class EquipPart : MonoBehaviour
    {
        public PlayerViewPart ViewPart;
        protected MyEquipAgent Agent;
        public virtual void Wear(MyEquipAgent agent) { Agent = agent; }
        public virtual void Takeoff() { Destroy(gameObject); }
        public virtual void Attach() { }
        public virtual void Detach() { transform.SetParent(null, true); }
    }
    public sealed class EquipPartCombine : EquipPart
    {
        public SkinnedMeshRenderer Renderer;
        public override void Wear(MyEquipAgent agent) { base.Wear(agent); transform.SetParent(agent.transform, false); }
    }
    public sealed class EquipPartAttach : EquipPart
    {
        public string AttachBone;
        public Vector3 Offset;
        public Vector3 Rotation;
        public override void Wear(MyEquipAgent agent)
        {
            base.Wear(agent); var bone = agent.AttachAgent?.GetBone(AttachBone);
            if (!bone) { Debug.LogError("Original equip bone is not bound: " + AttachBone); return; }
            transform.SetParent(bone); transform.localPosition = Offset; transform.localRotation = Quaternion.Euler(Rotation); transform.localScale = Vector3.one;
        }
        public override void Attach() => Wear(Agent);
    }
    public sealed class Equip : MonoBehaviour
    {
        public System.Collections.Generic.List<EquipPart> PartList = new System.Collections.Generic.List<EquipPart>();
        public System.Collections.Generic.List<EquipPart> Attach(MyEquipAgent agent, PlayerViewPart part = PlayerViewPart.None)
        {
            var result = new System.Collections.Generic.List<EquipPart>();
            foreach (var item in PartList) if (item && (part == PlayerViewPart.None || item.ViewPart == part)) { item.gameObject.SetActive(true); item.Wear(agent); result.Add(item); }
            return result;
        }
    }
}
