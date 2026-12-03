using System;
using System.IO;
using System.Linq;
using UnityEngine;

namespace Zjcs.Official.World.NativeLabelUI
{
    [Serializable]
    public class MainlineRegionGridData
    {
        public string manifest;
        public int mapClassId, width, height;
        public float[] origin;
        public int[] regionGrid, maxProgress;

        public static T Load<T>(string resource, int mapId, string sourceManifest = null, int expectedRegions = 0)
            where T : MainlineRegionGridData
        {
            TextAsset source = Resources.Load<TextAsset>(resource);
            T data = source ? JsonUtility.FromJson<T>(source.text) : null;
            if (data == null || data.mapClassId != mapId || (sourceManifest != null && data.manifest != sourceManifest)
                || data.width <= 0 || data.height <= 0 || data.origin?.Length != 3
                || data.regionGrid?.LongLength != (long)data.width * data.height
                || (expectedRegions > 0 && data.maxProgress?.Length != expectedRegions))
                throw new InvalidDataException("Original region grid is not bound: " + resource);
            return data;
        }

        public int[] ReadRegions<T>(T[] rows, Func<T, int> mapId, Func<T, int> regionId) where T : class
        {
            if (mapClassId <= 0 || width <= 0 || height <= 0 || origin?.Length != 3
                || regionGrid?.LongLength != (long)width * height || rows == null
                || maxProgress?.Length != rows.Length || rows.Any(row => row == null
                    || mapId(row) != mapClassId || regionId(row) < 0 || regionId(row) >= rows.Length)
                || rows.Select(regionId).Distinct().Count() != rows.Length)
                throw new InvalidDataException("Original region identities or dimensions are malformed for Map" + mapClassId);
            return rows.Select(regionId).ToArray();
        }

        // Original GridGroundComponentInfo.PosToGrid -> EntityHandler.DirToGrid casts.
        public Vector2Int WorldToGrid(Vector3 position) =>
            new Vector2Int((int)(position.x - origin[0] + 0.5f), (int)(position.y - origin[1] + 0.5f));

        public int QueryRegion(Vector3 position)
        {
            Vector2Int cell = WorldToGrid(position);
            return QueryRegion(cell.x, cell.y);
        }

        public int QueryRegion(int x, int y) =>
            x < 0 || x >= width || y < 0 || y >= height ? -1 : regionGrid[y * width + x];

        // Original FormulaHandler uses float division before the double multiplication.
        public int CalcWorldMapRegionProgress(int map, int region, int progress)
        {
            int max = map == mapClassId && region >= 0 && region < maxProgress.Length ? maxProgress[region] : 0;
            return max == 0 ? 0 : (int)((double)((float)progress / max) * 10000.0);
        }
    }
}
