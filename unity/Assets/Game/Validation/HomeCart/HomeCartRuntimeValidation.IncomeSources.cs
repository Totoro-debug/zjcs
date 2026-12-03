using System.Collections;
using System.Linq;
using Zjcs.Offline.Progression;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Presentation.Home;

public static partial class HomeCartRuntimeValidation
{
    private static IEnumerator CheckIncomeSources()
    {
        // Exercise the complete working native reward-detail flow as well as
        // the source-readiness contract; a placeholder must never pass it.
        yield return WaitFrames(6);
        yield return EnsureCartRepaired();
        yield return CheckBedIncomeItemDetails();
    }

    private static void CheckIncomeSourceReadiness(OfflineHomeBedAwards catalog)
    {
        int originalLevel = home.Profile.Save.Player.Level;
        long originalExperience = home.Profile.Save.Player.Experience;
        var progression = OfficialCharacterAssetCatalog.LoadDefault().Load();
        try {
            foreach (int level in new[] { 37, 38 }) {
                Require(home.Profile.ApplyCharacterMutation(player => {
                    player.Level = level; player.Experience = progression.CumulativeLevelExperience[level];
                },
                    "source-readiness:" + System.Guid.NewGuid().ToString("N")).IsApplied,
                    "Set isolated actor on either side of the original delegate level gate");
                Require(home.Profile.Save.Player.Level == level, "Use the actual committed actor level");
                foreach (int id in new[] { 42000, 42001 }) {
                    var rows = catalog.IncomeDetails.SourceRows(id);
                    Require(rows.Select(row => row.Type).SequenceEqual(new[] {
                        (int)ItemSourceType.FurnitureHangUp, (int)ItemSourceType.DelegateTask }),
                        "Material keeps every original source in its authored order: " + id);
                    Require(Invoke(home.Hud, "BindIncomeItemSource", catalog, rows[0]) != null,
                        "The actual Cart source has its live native window owner: " + id);
                    Require(Invoke(home.Hud, "BindIncomeItemSource", catalog, rows[1]) == null,
                        "A legacy delegate placeholder is never a source owner, regardless of level: " + id);
                    Require(!catalog.IncomeDetails.CanOpen(id),
                        "A bound Cart source cannot hide the unbound delegate source: " + id);
                }
            }
        }
        finally {
            Require(home.Profile.ApplyCharacterMutation(player => {
                player.Level = originalLevel; player.Experience = originalExperience;
            },
                "source-readiness:restore:" + System.Guid.NewGuid().ToString("N")).IsApplied,
                "Restore isolated actor level after source gate checks");
        }
    }
}
