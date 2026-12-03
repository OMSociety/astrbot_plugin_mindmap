# Changelog

本项目的更改记录在此文件。

All notable changes to this project are documented in this file.

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)；
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.2] - 2026-12-04

### 变更

- 绘图技能按任务描述适用场景，包括整理概念关系、比较材料和梳理事件先后。正文说明如何选择图表、组织输入，以及如何在回复中自然承接图意。

### Changed

- The drawing skill describes when it applies in terms of tasks such as mapping concepts, comparing material, and ordering events. Its instructions cover chart selection, input structure, and how to discuss the chart naturally in a reply.

### 修复

- 流程节点文字可以包含 `->`；以二级标题开头的大纲保留标题与子项的层级。
- 流程图的分支与汇合使用独立连线端点；纵向和横向布局均为条件标签预留空间。
- 大纲按每个制表符两个空格计算缩进；含子层的日期大纲在自动布局下使用树状图。
- 树状图为多行父节点预留高度，长单词按可用行宽折行。
- 极浅主色下保留指定填充色，并为节点文字、轮廓与连线选用可辨认的颜色。
- 过期图片目录清理失败时记录日志，计数只包含实际删除的目录。

### Fixed

- Flowchart node text can contain `->`. Outlines starting with a second-level heading preserve the heading hierarchy.
- Branching and merging edges use separate connection points. Both flowchart directions reserve space for condition labels.
- Each tab counts as two spaces in outline indentation. Automatic layout uses a tree for nested dated events.
- Trees reserve enough space for multiline parent nodes. Long words wrap to the available width.
- Very light palettes retain the chosen fill color and use contrasting text, outlines, and connectors.
- Cleanup logs failed deletions and counts only directories removed successfully.

## [1.1.1] - 2026-12-02

### 变更

- 框架基线为 AstrBot 4.30.0：`metadata.yaml` 以 `astrbot_version: ">=4.30.0"` 声明，插件归类为 `productivity`。
- 发图失败时工具只返回图片文件名，本地绝对路径只写日志，不进模型上下文。
- 依赖下限提高到 `Pillow>=10.1`，匹配 `ImageFont.load_default(size)` 的接口要求。
- 配置默认值只由 `_conf_schema.json` 提供，插件读取宿主合并后的配置项。
- 生成图的保留期固定 3 天，不再由配置项控制。
- 生成图的宽度只由 `output_scale` 决定：`output_scale=1` 的像素等于布局坐标像素，取小数即按倍数放大，不再有宽度上限与等比压缩。

### Changed

- Framework baseline is AstrBot 4.30.0, declared as `astrbot_version: ">=4.30.0"` in `metadata.yaml`, and the plugin is categorized as `productivity`.
- When posting fails, tools return only the image file name; absolute paths stay in the log instead of the model context.
- Dependency floor raised to `Pillow>=10.1`, matching the `ImageFont.load_default(size)` API.
- Configuration defaults come solely from `_conf_schema.json`; the plugin reads the config the host has merged.
- Rendered images are kept for a fixed 3 days.
- Image width is set only by `output_scale`: at `1` the pixels equal the layout coordinates, and a fraction scales by that factor, with no width cap or proportional downscale.

## [1.1.0] - 2026-10-30

### 新增

- 新增 `draw_table` 工具，将标准 Markdown 表格渲染为带主题配色的 PNG，支持自动列宽与中文折行。
- 新增 `draw_flowchart` 工具，支持纵向或横向绘制顺序、判断分支与汇合关系，并校验回环、跨层连线与不可达节点。
- 思维导图、时间线、表格与流程图共用主题、高清输出与文件留存机制；`auto_send` 可控制未指定 `send` 时的默认发送行为。

### 修复

- 字体告警改经 `astrbot.api` 的宿主 logger 输出，core 层不再直接使用内置 logging 模块。

### 移除

- 移除 `/mindmap` 手工指令，图表统一通过 LLM 工具生成。
- 移除指令专用的 `echo_outline` 与 `enable_command` 配置项，宿主重载时会清理这两个旧配置键。

### Added

- Added `draw_table` to render standard Markdown tables as themed PNGs with automatic column widths and CJK line wrapping.
- Added `draw_flowchart` for vertical or horizontal sequences, decision branches and merges, with validation for cycles, cross-level edges and unreachable nodes.
- Mind maps, timelines, tables and flowcharts now share palettes, high-resolution output and file retention; `auto_send` controls delivery when `send` is unset.

### Fixed

- Font fallback warnings now go through the host logger from `astrbot.api`; the core layer no longer uses the built-in logging module.

### Removed

- Removed the `/mindmap` manual command; diagrams are generated through LLM tools.
- Removed the command-specific `echo_outline` and `enable_command` fields; the host deletes these legacy keys when reloading the configuration.
