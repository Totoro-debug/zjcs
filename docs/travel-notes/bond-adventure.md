# 羁绊冒险

[游记索引](README.md) · [总索引](../README.md)

状态：部分完成

## 功能简介

从游记进入 NPC 羁绊冒险，按用户指定范围开放。

## 自定义实现

第 19 国因专用官方地图未取得而暂不开放，其余开放至第 17 国；保留配置和已有通过记录，取得真实地图后再恢复，不绘制替代地图。已有旅行仍按派遣快照领取。

战斗开始立即扣一次，胜利按所挑战关卡的原奖励发放，失败或退出无奖励、不返次数；中断恢复同场不重复扣次，启动挂载失败回滚。首关手动挑战，通过后的一键碾压仅处理当前下一关，共用每日次数，不再检查联网赛季段位。

既有关卡战斗数据和奖励等级倍率采用[当前来源](../../assets/reference/npc-adventure/current-battle-stages-source-manifest.json)，保留已确认的开放范围。

探索首领、节庆首领和联合行动三个助战入口按用户决定保留未完成，未经确认不扩大范围。

节点奖励说明使用固定来源的原生控件、图像和文字绑定，属性名称从官方语言资源解析，再填入本地奖励数值。[节点奖励控件来源](../../assets/reference/dungeon-ui/current-node-reward-source-manifest.json)

原生技能槽保留序列化挂点及图标借用、换位和回收顺序；所属窗口须在启用前绑定图标服务。[技能槽控制器来源](../../assets/reference/dungeon-ui/current-skill-grid-controller-source-manifest.json)

选择窗口控制器保留原生的数量上限、选择顺序与技能适配红点判断；本地保存成功后才执行确认回调并关闭。窗口启用前须显式绑定玩家事件、物品图标、语言及资源服务；完整窗口接入仍待完成。[选择控制器来源](../../assets/reference/dungeon-ui/current-selection-controller-source-manifest.json)

伙伴立绘、职业标记、技能图标及空槽使用固定来源的原生资源；技能等级、阶级、品质与星数从同一来源配置解析。资源操作和图标池按窗口生命周期释放。资源库提供明确的玩家与弹窗接口，生产窗口的存档及技能详情连接仍待完成。[选择资源库来源](../../assets/reference/dungeon-ui/current-selection-library-source-manifest.json)
