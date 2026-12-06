# 幻兽编队、养成与改名

[总索引](../README.md)

状态：未完成

## 功能简介

维护幻兽编队、随行、喂养、技能、潜力、进化、能力树及改名。

各幻兽的名称、品质、类型、援护／实体化／战斗技能、获取方式及逐只迁移详情见[幻兽资料](pet-catalog.md)；技能引用的共用解释见[特殊词条](../skills/skills-glossary.md)。

已接入的幻兽技能界面 PNG 精灵采用当前官方来源，保留原有尺寸、颜色通道、GUID 和导入设置；具体范围见[PNG 精灵绑定](../../assets/reference/current-png-sprites-source-manifest.json)的幻兽技能界面输出。资源校验同时核对历史清单与当前图片凭据，其余界面资源与控制逻辑分别维护来源。

既有幻兽跟随演出图及其实际依赖按[当前跟随图来源](../../assets/reference/battle-animation/current-pet-follower-graphs-source-manifest.json)维护，保留原加载路径、GUID、序列及格式；幻兽视图和随行规则分别维护来源，不扩展未使用图。

既有幻兽收回演出图按[当前收回图来源](../../assets/reference/battle-animation/current-pet-transfer-graphs-source-manifest.json)维护完整图及实际依赖；没有独立包标签的子图从其当前所属官方包定位并核对真实对象，保持既有条目、资源身份和格式，成年视图及转移规则分别维护来源。

演出图与模型视图配置按各自已迁移来源独立校验版本，[图加载绑定](../../assets/reference/battle-animation/current-pet-graph-loader-bindings-source-manifest.json)同步当前图的来源门禁；不因图已更新而改写尚未迁移的视图配置来源。

既有幼年幻兽的跟随参数、模型路径、收回分组及播放引用按[当前视图字段来源](../../assets/reference/battle-animation/current-pet-view-configurations-source-manifest.json)维护，从实际组件和已注册视图读取，与当前幻兽表及演出图对象对应核对；保持原模型选择、字段、格式和资源身份，运行实现分别维护来源。

战斗计算的已有幻兽、进化、能力树、技能、物品及属性组按[当前战斗配置来源](../../assets/reference/battle-rules/current-pet-battle-tables-source-manifest.json)维护；仅选取既有表行、字段与属性组，目录来源、配套校验和及加载版本门禁一并同步，保留原数据格式与运行公式。

## 自定义实现

- 本地保存各项培养及赛季祝福；切季冻结历史，不编造官方未配置的赛季曲线。取得见[幻兽结缘](../city-and-home/functions/pet-gacha.md)。
- 喂养成就取所有幻兽当前投入总经验的历史最高值，重置不清最高值或领奖记录；重新喂养未超过旧最高值不重复累计，不反推丢失历史。
- 自定义改名消耗一次每日次数，UTC 零点重记；恢复默认名不返还次数。跳过外部文字审核，不增费用。
- 用户已确认无法取得的 `pet_1619` 幼年列表图继续无图、保留名称，不绘替代图；详情、随行及战斗仍保留原模型。

战斗 HUD 中已有的幻兽头像和援护技能图标按[当前头像来源](../../assets/reference/battle-hud/current-pet-hud-portraits-source-manifest.json)核对，保留原路径和导入设置，裁切及 UV 与当前图集对象一致；头像来源与 HUD 层级、动画来源分别记录，不扩展未使用图标的转换范围。
