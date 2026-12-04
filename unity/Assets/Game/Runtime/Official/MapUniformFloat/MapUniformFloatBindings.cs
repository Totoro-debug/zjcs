using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;
namespace Zjcs.Official.MapUniformFloat
{
// Read projections and platform subscription leases over the owning map.
public interface IUniformFloatEntity { bool Ended { get; } }
public abstract class UniformFloatCharacterData : IEntityComponentInfoSource
{
    public abstract object ComponentInfo { get; }
    public abstract long PlayerId { get; }
    public abstract IUniformFloatEntity Entity { get; }
}
public interface IUniformFloatPet
{ UnityEngine.Object Owner { get; } Transform PetSlot { get; } }
public interface IUniformFloatPetUpdates
{ IDisposable Subscribe(Action<MapPetManagerPetUpdateInfo> callback); }
// The reference owns no pet state, object or transform; its getter addresses
// the actual pet's slot and Unity identity supplied by the owning pet manager.
public sealed class UniformFloatPetReference : IUniformFloatPet
{
    private readonly Component owner;
    private readonly Func<Transform> slot;
    public UniformFloatPetReference(Component owner,Func<Transform> slot)
    { this.owner=owner??throw new ArgumentNullException(nameof(owner));this.slot=slot??throw new ArgumentNullException(nameof(slot)); }
    public UnityEngine.Object Owner=>owner;
    public Transform PetSlot=>slot();
}
}
