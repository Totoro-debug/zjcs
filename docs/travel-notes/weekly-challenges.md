# 虚空裂隙与混沌侵袭

[游记索引](README.md) · [总索引](../README.md)

状态：未完成

## 功能简介

维护虚空裂隙与混沌侵袭；魔王属于混沌战斗阶段。

既有周常关卡战斗数据按[当前来源](../../assets/reference/weekly-challenges/current-battle-stages-source-manifest.json)维护，保留原有关卡选择和格式。

魔王结算使用的[主窗口](../../assets/reference/current-demon-result-panel-prefab-source-manifest.json)和[道具详情窗口](../../assets/reference/current-demon-result-item-detail-prefab-source-manifest.json)按当前组件结构更新，保留原生奖励、物品绑定及资源标识；结算物品、文字和来源判断按[当前配置来源](../../assets/reference/current-demon-result-bindings-source-manifest.json)维护。

[结算资源与音频目录](../../assets/reference/current-result-asset-catalogs-source-manifest.json)逐项关联当前窗口、物品、字体、附件、文案及音频凭据，保留官方事件编号、目录顺序和既有资源身份；目录内容与格式一致时沿用载荷，挑战与存档流程分别验证。

魔王挑战奖励的已有配置按[当前奖励来源](../../assets/reference/battle-rules/current-demon-challenge-award-source-manifest.json)维护，核对当前官方资格次数与固定单物品奖励规则，保留原字段、数据格式和资源身份；加载版本门禁与配置同步，结算及存档规则沿下述单机约定。

## 自定义实现

- 每周日 06:00 开放，保留原阶段顺序和时长；混沌累计改为本人本期实际魔王生命伤害，原门槛取十分之一、奖励不变。计入本体、召唤物及幻兽，不生成真人贡献。
- 周期首次入场冻结等级与阶位，沿原世界阶段怪物等级；查看或领取旧期不补造历史。无原 NPC 邀请配置时不添加助战。
- 目标按已确认的合法地图点本地生成，每五秒维护并保存批次与截止时间；保底长期保存不按周清空，层间计时按本地持续推进。
- 混沌商店在本期结算开始时开放 24 小时。
- 中途退出正常结算已造成伤害，不伪造胜利或击杀；魔王每期首次结算即领取挑战奖励，零伤害退出也消耗资格，跨期恢复仍结算入场期，重复请求不重复发奖。
- 回合耗尽沿原回合限制提示，不冒充真实时间耗尽。刷新与时区见[06:00 约定](../common/refresh-time.md)。
