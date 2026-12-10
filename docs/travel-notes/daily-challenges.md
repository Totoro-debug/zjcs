# 圣兽试炼与双影幻境

[游记索引](README.md) · [总索引](../README.md)

状态：未完成

## 功能简介

圣兽试炼与双影幻境使用本地战斗和各自官方活动配置。

既有活动数据按[当前官方来源](../../assets/reference/daily-challenges/current-activity-data-source-manifest.json)维护，保留已有活动及关联条目的范围；活动期次字段变化由共用本地期次规则处理。

既有关卡、战斗场景和编队按[当前战斗数据来源](../../assets/reference/daily-challenges/current-battle-stages-source-manifest.json)维护，保留原有加载格式及关卡范围。

活动页与排行榜的既有原生图片依赖使用固定官方来源，保留原有 GUID、加载入口和序列化格式；来源分别见[活动页图片](../../assets/reference/daily-challenges/current-activity-images-source-manifest.json)与[排行榜图片](../../assets/reference/daily-challenges/current-rank-images-source-manifest.json)。此绑定仅覆盖图片，不表示页面控制逻辑和完整玩法已迁移。

活动的[队伍](../../assets/reference/daily-challenges/current-activity-team-images-source-manifest.json)、[血条](../../assets/reference/daily-challenges/current-activity-health-images-source-manifest.json)、[选择器](../../assets/reference/daily-challenges/current-activity-selector-images-source-manifest.json)、[倒计时](../../assets/reference/daily-challenges/current-activity-countdown-images-source-manifest.json)及[结算操作](../../assets/reference/daily-challenges/current-battle-result-actions-images-source-manifest.json)图片依赖沿用相同替换约定。

既有队伍、血条及选择器的文本按[当前纯文本来源](../../assets/reference/current-existing-pure-texts-source-manifest.json)维护；[倒计时文本](../../assets/reference/daily-challenges/current-activity-countdown-texts-source-manifest.json)保留经当前原生对象确认的格式占位符。仅同步原有键和条目，保留 JSON 结构及加载身份。

既有活动页与排行榜文案按[当前文本来源](../../assets/reference/current-existing-fallback-text-catalogs-source-manifest.json)维护；内容相同时保留既有载荷与目录结构，缺省键遵循[共用文字约定](../common/shared-ui.md)。

既有怪物图标的[加载目录](../../assets/reference/current-image-resource-catalogs-source-manifest.json)已关联当前官方资源及各自载荷来源，保留原有条目、引用和加载别名。

活动界面已有怪物骨骼包按[当前完整数据来源](../../assets/reference/battle-animation/current-remaining-monster-packets-source-manifest.json)维护，核对原生骨骼、全部动画、图集区域和缩放，保留相同载荷及读取兼容标签，其他显示配置和素材分别维护。

活动页与排行榜已有的 NPC、武器骨骼包按[当前界面骨骼来源](../../assets/reference/current-existing-ui-skeleton-packets-source-manifest.json)同步完整主骨骼、图集及既有动画；新增路径约束、点附件与附件切换字段由共用原生解析和渲染模块处理。保留原有 GUID、角色选择及读取兼容标签，不随主骨骼扩展转换未使用的拆分动画或纹理；页面控制和玩法完成范围仍独立维护。

活动页与排行榜的中型 NPC 材质列表按当前原生图集顺序绑定，复用固定来源的共享资料并保留各自既有材质实例。[共享资料来源](../../assets/reference/dungeon-ui/current-middle-source-carriers-source-manifest.json)

## 自定义实现

- 期次从首次进入功能起算，最后一小时为结算期；回拨不降低期次或逻辑日。日界见[06:00 约定](../common/refresh-time.md)。
- 圣兽只记录当前角色本期真实战绩，失败伤害不跨场累计；双影采用实际伤害与护盾吸收，击杀次数按原每日上限处理。
- 不生成服务器榜单或匹配结果。

既有活动怪物图标骨骼包按[当前完整内容来源](../../assets/reference/daily-challenges/current-activity-monster-skeleton-packets-source-manifest.json)核对完整骨骼、图集区域及原生缩放，同时保留原有数据资产到载荷的 GUID 绑定。内容和格式相同时保留原载荷及消费者兼容标签，实际当前来源单独记录；其他渲染依赖沿各自来源维护。

活动页与排行榜的既有武器图集和高清加载器按[当前加载器来源](../../assets/reference/daily-challenges/current-weapon-loaders-source-manifest.json)同步完整原生顺序与映射。保留各自原有材质、占位纹理、提取别名及资源标识；新增映射仅复用已安装的当前素材，材质和加载器须指向同一占位对象，不扩展实际高清贴图范围。

已有活动怪物图标的[完整资源目录](../../assets/reference/daily-challenges/current-activity-monster-catalog-source-manifest.json)逐项关联当前配置、加载器、预制体、图集与实际贴图 GUID，动态 Resources 地址同样核对到完整当前输出凭据。保留六个既有怪物、独立素材引用、提取别名与目录格式，不扩展未接入模型。

既有 3706 RT 怪物预览清单及目录按[当前来源](../../assets/reference/battle-animation/current-rt-monster-catalogs-source-manifest.json)关联完整当前骨骼包、动画、材质、贴图和实际低清加载路径；保留已用字段、素材实例、GUID 及历史读取兼容标签，格式一致时直接沿用。

活动与排行榜既有 TipInfo1 副本按[当前共享提示来源](../../assets/reference/npc-assistance/current-shared-tip-info-prefabs-source-manifest.json)关联原生层级、字段和实际引用，保留各自字体实例及 GUID，格式一致时直接沿用。

活动和排行榜的武器骨骼包装按[当前包装来源](../../assets/reference/daily-challenges/current-activity-actor-wrappers-source-manifest.json)补齐当前页面引用，复用已迁移的占位素材并保留原有私有实例。NPC 包装保留现有页面范围和选定动画，按当前骨骼、图集及实际占位引用维护，不转换其他 NPC 的新增页面；格式一致时直接替换。
