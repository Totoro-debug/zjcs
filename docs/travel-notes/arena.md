# 竞技场

[游记索引](README.md) · [总索引](../README.md)

状态：未完成

## 单机规则

- 竞技场以本地守卫和个人名次代替在线玩家；主动退出判负，已扣挑战票不退、不重复扣，清除本场可续挑战。战斗中取消退出则继续当前战斗。
- 竞技场奖励赛季号优先读取本地赛季的季号；尚未实现本地赛季功能时，使用人物位阶的官方赛季映射。该字段用于限定古遗物来源与奖励档位，不从对战赛季号或日期推算。

竞技场[结算窗口](../../assets/reference/current-arena-result-panel-prefab-source-manifest.json)按当前组件结构更新，保留原生角色、排名和奖励绑定；[结算文字与时序](../../assets/reference/current-arena-result-bindings-source-manifest.json)使用当前官方配置。

[结算资源与音频目录](../../assets/reference/current-result-asset-catalogs-source-manifest.json)关联当前窗口、字体、文案及实际音频，逐项保留音效事件、停止目标、淡入淡出和曲线；只停止声音的事件沿同一完整原生音频库核对。目录内容、格式和资源身份保持原样。

战力信息控件采用固定来源的原生层级与文字绑定，按客户端的紧凑数字格式刷新；竞技场主窗口的迁移仍单独核验。
