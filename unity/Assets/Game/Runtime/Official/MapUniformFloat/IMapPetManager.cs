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
public interface IMapPetManager
{
	bool TryGetPet(long playerId, out IUniformFloatPet mapPet);
}
}
