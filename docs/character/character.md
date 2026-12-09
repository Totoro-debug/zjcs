# 人物属性、经验、位阶与衣柜

[总索引](../README.md)

状态：未完成

## 功能简介

维护人物属性、成长、装备、技能、幻兽装配和衣柜。逐件装扮及衣柜规则见人物装扮目录。[人物装扮索引](../wardrobe/README.md)

既有经验及等级上限按[当前经验配置](../../assets/reference/current-home-experience-rules-source-manifest.json)维护，未赐福计算使用[当前属性配置](../../assets/reference/current-home-no-bless-properties-source-manifest.json)中的已选上限、共鸣和赛季条目；保留原行选择与字段格式，不随本批扩展未使用表行，运行公式来源分别维护。

未赐福的既有属性分块按[当前分块来源](../../assets/reference/current-home-property-chunks-source-manifest.json)维护，保留已选表行及字段投影，嵌套设置采用新版完整内容，补齐这些条目直接引用的必要属性组；资源与校验文件同步更新。

## 古遗物属性

人物属性计算分别汇总单件古遗物和套装的属性。单件按激活状态、星级、槽位等级和效果计数计算，装配提供额外的槽位加成，赐福等级按世界阶段条件计入。套装读取各成员的激活状态和星级，累加满足条件的档位。战斗方案与完整生效的验证范围见古遗物功能页。[古遗物收藏、任务与培养](../city-and-home/functions/relics.md#完成概要)

## 升级基础属性

**升级提示的基础属性计算：完成规则范围。** 按固定来源读取人物等级、境界、职业等级与当前职业特性，沿用原生公式的追加顺序、缺省补值、等级上限回退及缓存规则。公式、配套配置与共享属性二进制须来自相同来源，并校验二进制内容后加载。等级、职业及境界组合已与独立解码结果逐项核对。[公式与配置来源](../../assets/reference/home-level-up-properties-source-manifest.json)

升级提示的既有原生窗口按[当前预制体来源](../../assets/reference/current-home-level-up-notification-prefab-source-manifest.json)更新组件结构，保留原布局、动画与资源绑定。

升级提示的[既有图片目录](../../assets/reference/current-image-resource-catalogs-source-manifest.json)关联当前官方资源及载荷来源，保留原加载键、本地 GUID 与序列化格式。

升级提示的[本地资源目录](../../assets/reference/current-reference-only-catalogs-source-manifest.json)同步关联当前窗口、文字、图片目录及音效，保留原字段、对象编号与 GUID。

## 自定义实现

- 所有属性来源、战力和显示共用官方计算规则，变化须同步人物、比较、详情及实战，不另算一套展示数值。
- 用户补证：普通经验超过当季基础上限后继续提升显示等级，超出部分为当季赐福，赛末回到当季基础上限并保留赛季记录。
- 新宝具初始化为有效、未入槽、零星，初始命中数按官方效果类型；装备图鉴在本季穿戴和卸下时同步评分快照。
- 同一幻兽实例允许存在于多个技能方案，人物随行与方案装配分别管理。
- 角色表现采用[免费原生动画方案](character-creation.md#spine-迁移决策)，不以近似表现代替未恢复内容。
