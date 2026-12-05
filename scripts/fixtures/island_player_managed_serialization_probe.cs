using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.WorldUI;

public sealed class IslandPlayerManagedSerializationProbe:MonoBehaviour
{
    public Transform Slot;
    [SerializeReference] public List<ECViewBase> Views;
    [SerializeReference] public IWorldStateConfig State;
}
