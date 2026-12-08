# 人物装扮公共规则

[人物装扮索引](README.md)

## 目录范围

装扮 ID 取官方 `append_appearance.ClassId`，名称、品质和位置按同 ID 的 `item` 配置，男女皮肤及表现取 `spine_skin`。同名装扮保留各自的 ID、皮肤绑定和获取条件。称号与衣柜装扮沿用同一外观表，故一并收录。创角基础部件与技能幻彩详见所属功能页。[角色创建](../character/character-creation.md) · [技能目录](../character/skills.md)

套装以官方试穿组、幻装礼包系列、成套礼盒和星眷奖励关系为依据。由同系列道具配置补入的部件在套装页注明依据，逐件保留各自的领取条件。装扮品质使用官方品质枚举对应的颜色，位置使用衣柜归类。

## 获取与完成状态

已有装扮时效配置按[当前时效来源](../../assets/reference/character/current-timed-appearance-rules-source-manifest.json)维护，仅保留原有道具范围和表结构。

获取来源取固定来源 `911_156995` 的客户端配置。活动、商店、星眷、奖励组和礼盒均按配置中的实际发放条目追查。关联装备条目记录装备外观绑定，获得独立衣柜道具的条件以对应发放配置为准。部分外观只有试穿或表现配置，领取条件暂记待核实。[官方来源约定](../../assets/reference/SOURCES.md) · [外观表来源凭据](../../assets/reference/profession-ui/appearance-tables-source-manifest.json)

逐件完成需要验证其单机获取或生效条件、预览、穿脱、实际表现和存档恢复。现有本地衣柜数据可用于核对接入情况。官方活动来源的单机开放以已确认方案为准。[离线开放条件](../common/offline-access.md) · [商城规则](../settings/commerce/commerce.md) · [月卡与星眷](../settings/commerce/monthly-card.md)

## 穿脱与表现

共享外观管理配置按[当前官方来源](../../assets/reference/current-existing-appearance-config-source-manifest.json)同步已安装的配置副本及原始记录，保留完整预设、皮肤哈希和骨骼路径。新增预设字段使用原生读取类，经过 Unity 导入、完整字段比对及重新导入后的查询检查；实际模型、纹理和动画分别维护来源，不因配置记录扩展而转换未使用的素材。

已有独立特效预制体按[当前特效来源](../../assets/reference/battle-animation/current-player-effects-source-manifest.json)同步完整原生层级及实际依赖，保留既有装扮目录和资源身份。特效声明的绘制分界槽随加载生效，切换外观时重建分界。

- 按角色性别、职业可用范围和装扮位置选择皮肤。衣柜穿戴读取物品持有状态，副武器外观要求已装备副武器。创角试穿按试穿组以及对应试穿条件解析。
- 部件按官方皮肤配置处理遮挡、互斥、强制显示与绑定，按对应原生资源恢复染色、动画和特效。装备基础皮肤和衣柜装扮共同参与外观解析。称号沿称号展示及持有属性规则处理。[角色原生动画方案](../character/character-creation.md#spine-迁移决策)
- 限时装扮重复获得时，允许叠加的按配置时长累加并限制在最大剩余有效期。不允许叠加的按配置重设时长。到期卸下仍沿官方规则。
- `pWeapon_100_G_125`、`pWeapon_200_G_125`、`pWeapon_100_G_140`、`pWeapon_200_G_140` 的官方高、低精度纹理均为纯白占位。用户确认暂不开放这四个外观，保留原始资源及美术缺口。取得并核实真实官方素材后再恢复开放。主城武器架沿用同一限制。
