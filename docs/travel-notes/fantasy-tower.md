# 幻想阶梯与历程回响

[游记索引](README.md) · [总索引](../README.md)

状态：未完成

## 功能简介

维护幻想阶梯和历程回响的闯关、自动推关与待领取结果。

既有 PNG 界面精灵按官方对象身份接入当前来源，保留原有尺寸、颜色通道和加载路径；具体范围见[PNG 精灵绑定](../../assets/reference/current-png-sprites-source-manifest.json)与[当前界面实际引用](../../assets/reference/tower-push/current-ui-sprites-source-manifest.json)的本模块输出。动态组件沿独立预制体核对组件类型、完整子路径与精灵身份；裁切后图片坐标中的锚点保持既有约定。图片来源不覆盖面板其他字段的来源。

光效图片的官方尺寸变化同步到既有配置中的尺寸、裁剪和锚点字段，图片 URI、GUID 及导入设置保持原入口；见[光效图片与元数据来源](../../assets/reference/tower-push/current-light-sprite-source-manifest.json)。

## 自定义实现

自动推关需所选入口已通关三层，关游戏后暂停，不按离线时长补算。主动退出放弃本层，不推进或发胜利奖励，并关闭自动推关；独立后台挂机继续真实战斗直至失败，保留既有进度和待领奖励。

没有服务器榜首身份时不播放榜首专属表现。
