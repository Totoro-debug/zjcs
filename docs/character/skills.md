# 技能目录

[总索引](../README.md) · [战技与秘法特殊词条](../skills/skills-glossary.md) · [技能幻彩](../skills/skill-appearances.md)

一至四阶为当前迁移范围。各职业页记录逐技能完成状态，五至八阶提供既有技能资料。

一、二阶范围校验按表头读取各职业页与幻彩页的完成状态和实现要点；同一技能属于多个职业时，分别检查所属职业记录。配置与绑定校验通过不替代原生演出及实际游玩验证。

原生技能演出沿用官方的方向、位置与状态层数变体选择；连锁命中的下一段特效保留起点、偏移和镜像规则。[视图来源](../../assets/reference/battle-animation/current-battle-ec-views-source-manifest.json) · [分身渲染来源](../../assets/reference/battle-animation/current-spine-clone-settings-source-manifest.json) · [内嵌怪物骨骼来源](../../assets/reference/battle-animation/current-embedded-monster-skeletons-source-manifest.json)

共用的施法、命中、位移与伤害资源，以及演出显示配置，使用 `911_156995` 对应的 APK 与在线资源。[资源来源](../../assets/reference/battle-animation/skill-native-graph-assets-source-manifest.json) · [显示配置来源](../../assets/reference/battle-animation/current-native-view-fields-source-manifest.json)

已安装的技能规则包按 SHA-256、实体基线和配置结构校验；来源版本仅保留在迁移凭据，不参与运行时加载选择。

## 职业详情

- [战士（一阶）](../skills/skills-warrior.md)
- [法师（一阶）](../skills/skills-mage.md)
- [骑士路线（二至四阶）](../skills/skills-knight.md)
- [斗士路线（二至四阶）](../skills/skills-fighter.md)
- [术士路线（二至四阶）](../skills/skills-warlock.md)
- [贤者路线（二至四阶）](../skills/skills-sage.md)

## 培养与装配

合成、装配、升级、进阶与存档使用公共培养及界面流程，技能差异由官方配置驱动。

新版技能详情组件保留官方标签配色、职业标记与范围格子的顺序及布局，由共享物品详情模块统一提供。调用方须在启用前绑定配置、语言、图像与实例服务；原生子层级不替代完整详情窗口。[组件来源](../../assets/reference/dungeon-ui/current-skill-detail-widgets-source-manifest.json)

属性面板复用公共属性行、赐福按钮和效果组件，保留官方排序、行数限制及等级／阶级预览参数；计算服务须提供同来源数值，控件验证不能替代公式和数据核验。[属性面板来源](../../assets/reference/dungeon-ui/current-skill-property-panel-source-manifest.json)

装配仅使用已持有且职业可用的技能；空战技方案允许进入战斗，正常结算回合与被动，不自动补战技。

冷却以回合计，无法主动施放的秘法在冷却栏使用「—」。各技能列出官方描述、获取方式和适用词条。共用规则见[战斗执行](../combat/battle-execution.md)。
