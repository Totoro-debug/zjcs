using System;
using System.Linq;
using UnityEngine;
using Zjcs.Official.World.NativeEnvironment;
using Zjcs.Official.World.NativeMap13Labels;

namespace Zjcs.Presentation.World.NativeMap13
{
    internal sealed class Map13WorldEnvironment : MainlineWorldEnvironment
    {
        internal Map13LabelData Data { get; }

        public Map13WorldEnvironment(MapGroundRoot root, MapEnvData config, IMap13NativeWorldState state)
            : this(root, config, state, LoadData())
        {
        }

        private Map13WorldEnvironment(MapGroundRoot root, MapEnvData config, IMap13NativeWorldState state, Map13LabelData data)
            : base(root, config, state, 13, data.origin, data.width, data.height, data.regionGrid,
                data.maxProgress, data.regions.Select(region => region.Region).ToArray(), progressBeforeActivation: false)
        {
            Data = data;
        }

        private static Map13LabelData LoadData()
        {
            var source = Resources.Load<TextAsset>("Map13/Native/region-label-data");
            var data = source ? JsonUtility.FromJson<Map13LabelData>(source.text) : null;
            if (data?.manifest != "871_156598" || data.regions?.Length != 106)
                throw new InvalidOperationException("Unbound Map13 region configuration.");
            return data;
        }
    }
}
