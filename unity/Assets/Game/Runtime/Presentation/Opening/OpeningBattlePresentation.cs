using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Presentation.Combat;

namespace Zjcs.Presentation.Opening
{
    /// <summary>Record-specific portrait and faction inputs for the shared battle HUD.</summary>
    public sealed class OpeningBattlePresentation : MonoBehaviour
    {
        private sealed class Unit
        {
            public FightBattleUnitState State;
        }
        private readonly Dictionary<int, Unit> units = new Dictionary<int, Unit>();
        private readonly Dictionary<int, Dictionary<string, object>> heads = new Dictionary<int, Dictionary<string, object>>();
        private readonly Dictionary<string, Sprite> sprites = new Dictionary<string, Sprite>();
        private List<object> factions;
        private OfficialBattleHudCatalog catalog;
        private OfficialBattleHudView bossHud;
        private OfficialCombatAssetCatalog.MonsterPresentation combatCatalog;
        private readonly FightBattleCheckpoint bossCheckpoint = new FightBattleCheckpoint();
        public void Initialize(Camera stageCamera)
        {
            catalog = OfficialBattleHudCatalog.LoadDefault();
            var ui = Read("unit-ui.json");
            factions = OpeningJson.Array(ui["factions"], "factions");
            foreach (object entry in OpeningJson.Array(ui["heads"], "heads"))
            {
                var head = OpeningJson.Object(entry, "head");
                heads.Add(OpeningJson.Int(head, "classId"), head);
            }

        }

        internal void MountBossHud(Transform parent)
        {
            bossHud = new OfficialBattleHudView(catalog);
            RectTransform rect = bossHud.MountBoss(parent);
            rect.anchorMin = rect.anchorMax = new Vector2(.5f, 1f);
            rect.pivot = new Vector2(.5f, 1f);
            rect.anchoredPosition = Vector2.zero;
            combatCatalog = OfficialCombatAssetCatalog.LoadDefault().LoadMonsterPresentation();
        }

        public void TrackRecordedUnit(int id, FightBattleCheckpoint checkpoint)
        {
            var state = checkpoint.Units.Find(value => value.Id == id);
            if (state == null) throw new InvalidOperationException("Recorded unit is unavailable.");
            units.Add(id, new Unit { State = state });
            if (OfficialBattleHudView.UsesBossHealthBar(state)) bossCheckpoint.Units.Add(state);
            RefreshBossHud();
        }

        public void RefreshRecordedHud() => RefreshBossHud();

        public void RemoveUnit(int id)
        {
            if (!units.TryGetValue(id, out Unit unit)) return;
            units.Remove(id);
            if (bossCheckpoint.Units.Remove(unit.State)) RefreshBossHud();
        }

        private void RefreshBossHud() => bossHud.RefreshBoss(bossCheckpoint,
            unit => combatCatalog.MonsterName(unit.MonsterId),
            unit => Portrait(unit.MonsterId));

        private Sprite Portrait(int classId) =>
            SpriteFile("UnitUI/" + OpeningJson.String(heads[classId], "file"));

        public Sprite RoundPortrait(FightBattleUnitState unit) => Portrait(unit.NpcClassId > 0 ? unit.NpcClassId : unit.MonsterId);
        public Sprite RoundFaction(FightBattleUnitState unit) => SpriteFile("UnitUI/" +
            OpeningJson.String(Faction(unit.Side == 1 ? 0 : 127), "roundBackground"));

        private void OnDestroy()
        {
            foreach (Sprite sprite in sprites.Values) { Destroy(sprite.texture); Destroy(sprite); }
        }
        private Sprite SpriteFile(string file)
        {
            if (sprites.TryGetValue(file,out Sprite result)) return result;
            var texture=new Texture2D(2,2,TextureFormat.RGBA32,false);
            if (!texture.LoadImage(File.ReadAllBytes(Path.Combine(OpeningAssets.Directory,file))))
                throw new InvalidDataException("Opening portrait failed: "+file);
            result=Sprite.Create(texture,new Rect(0,0,texture.width,texture.height),new Vector2(.5f,.5f),100);
            result.name = Path.GetFileNameWithoutExtension(file);
            sprites.Add(file,result); return result;
        }
        private Dictionary<string,object> Faction(int id)
        {
            // game_902 FactionInfoList/FactionForColorIndex: friendly 0, monsters 127.
            if (id != 0 && id != 127) throw new InvalidDataException("Unexpected opening faction: "+id);
            return OpeningJson.Object(factions[id == 0 ? 0 : 1], "faction");
        }
        private static Dictionary<string,object> Read(string file)
        {
            var data=OpeningJson.Object(OpeningJson.Parse(File.ReadAllBytes(Path.Combine(OpeningAssets.Directory,file))),file);
            return data;
        }
    }
}
