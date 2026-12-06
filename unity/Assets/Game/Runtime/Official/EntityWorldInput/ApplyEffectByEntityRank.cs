// Migrated current application source; local table/resource access replaces the source loaders.
using System;
using UnityEngine;
using Zjcs.Official.EntityLifecycle;

namespace Zjcs.Official.EntityWorldInput
{
    public class ApplyEffectByEntityRank : ApplyEffectByKey
    {
        [Serializable] private sealed class Template { public int EntityClassId; public string Quality; }
        [Serializable] private sealed class Data { public Template[] templates; }
        private static Data catalog;
        protected override string GetEffectKey(GameObject applyGo)
        {
            var component = applyGo.GetComponent<MyEntity>();
            if (catalog == null)
                catalog = JsonUtility.FromJson<Data>(Resources.Load<TextAsset>("World/MapModules/gathering").text);
            var info = Array.Find(catalog.templates, value => value.EntityClassId == component.ClassId);
            if (info == null) throw new InvalidOperationException("Original gathering entity quality is unbound.");
            return info.Quality;
        }
    }
}
