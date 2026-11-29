# 主城与建筑索引

[总索引](../README.md)

状态：部分完成

主城场景和共用交互见主城页，设施本体与管理见建筑页，独立玩法及跨设施规则见功能页。

## 主城

| 名称 | 状态 |
| --- | --- |
| [主城场景、环境与角色](city/scene.md) | 部分完成 |
| [主城界面与功能入口](city/interface.md) | 部分完成 |

## 建筑

| 名称 | 状态 |
| --- | --- |
| [建筑修复、解锁、升级与装潢](buildings/management.md) | 部分完成 |
| [床](buildings/bed.md) | 部分完成 |
| [工作台](buildings/workbench.md) | 部分完成 |
| [餐桌电话](buildings/dining-table.md) | 部分完成 |
| [炼金炉料理](buildings/cooking.md) | 部分完成 |
| [命运之树：生产与领取](buildings/fruit-tree.md) | 部分完成 |
| [女神像](buildings/goddess-statue.md) | 部分完成 |
| [邮箱](buildings/mailbox.md) | 部分完成 |
| [储物箱](buildings/storage-box.md) | 部分完成 |
| [售货车与馈赠](buildings/home-shop.md) | 部分完成 |
| [时光扭蛋机](buildings/gacha-chest.md) | 部分完成 |
| [小推车](buildings/cart.md) | 部分完成 |
| [命运之树·结缘](buildings/pet-tree.md) | 部分完成 |
| [命运星象](buildings/astrological.md) | 部分完成 |
| [飞艇](buildings/airship.md) | 未完成 |

## 功能

| 名称 | 状态 |
| --- | --- |
| [宝石合成与机械师熔炉](buildings/gem-forge.md) | 部分完成 |
| [离线产出、领取与时间结晶](functions/offline-income.md) | 部分完成 |
| [动物与落叶拾取](functions/random-rewards.md) | 部分完成 |
| [邮箱与附件](functions/mail.md) | 部分完成 |
| [技能祈愿、材料购买与兑换](functions/wishes.md) | 部分完成 |
| [幻兽结缘与兑换](functions/pet-gacha.md) | 部分完成 |
| [古遗物收藏、任务与培养](functions/relics.md) | 部分完成 |
| [古遗物扭蛋与女神牌](functions/treasure-gacha.md) | 部分完成 |
| [NPC伙伴、好感与餐桌通话](functions/partners.md) | 部分完成 |

## 状态口径与共用约定

本会话主城功能在独立 Unity 源码复制工程和隔离存档中验证；建筑验证入口共用工程路径检查，拒绝主工程、Git worktree 和目录链接。共用主工程留给其他会话使用。构建输入与发布方式遵守[工程约定](../common/unity-project.md)。

各建筑页分别记录原始功能描述、完成概要和单机适配实现；共用口径见[建筑管理](buildings/management.md#原始描述与完成口径)。主城、本地产出及多项设施玩法已有实现，整体仍有界面、入口和规则待补齐。完整可玩与交付按工程约定核实，包括真实运行、渲染、存档恢复和 Windows Player 验证。见[工程验证和发布约定](../common/unity-project.md)。

[全模块刷新时刻](../common/refresh-time.md) · [离线开放与社交范围](../common/offline-access.md) · [本地存档](../settings/settings-and-save.md) · [世界阶段推进](../maps/manual-world-stage.md)。
