# 本地违背研究：Zotero归档回执

日期：2026-12-01。性质：实际条目、笔记与分类的回读记录；不替代设计、实施或验收。

目标为个人库的 `❤️_Project / 证据包与室内order / 本地违背`，分类键
`B2UFDFWS`，内部分类ID为427。实际归档并回读14条文献：新增11条，复用已有3条。
原有3条的书目、原分类和附件均保留；没有重复导入它们。

逐篇研究内容共14条：11条挂接为新文献的子笔记；M1、S2、S5的3条为同分类内的
独立关联笔记，各自含原文献的Zotero选择链接。当前已支持接口不能向这3个原条目
挂接新子笔记，**父子挂接要求尚未完成**，不能把独立关联笔记记成子笔记。
另有1条综合论证笔记，键为 `XSUQMDGF`。

目标分类最终有18个顶层项目：14条文献、3条关联研究笔记、1条综合论证笔记。
11条子笔记位于对应文献下。已逐一回读核对分类归属、来源条目键、笔记正文、
子笔记父条目和关联笔记链接。综合笔记由Zotero去掉末尾一个换行，正文无差异。

## 归档对应

| 编号 | 文献简名 | 文献键 | 研究笔记键 | 笔记关系 |
| --- | --- | --- | --- | --- |
| A1 | Ching：Architecture: Form, Space, & Order | BGUSYH4P | WA5G7BEF | 子笔记 |
| A2 | Ching/Binggeli：Interior Design Illustrated | CFBHE24W | NYI2BAJQ | 子笔记 |
| A3 | Habraken：The Uses of Levels | Q3U5TNWW | SNMY84KA | 子笔记 |
| A4 | Alexander：The Nature of Order, Book Two | 3AMMTB83 | EWNVVRKX | 子笔记 |
| M1 | Merrell等：Interactive furniture layout | GJ3D6Z8B | 45EF69LN | 独立关联笔记；复用原文献 |
| S1 | Guidi/Palmer：Rectangular Frame | 8SXLQTCW | WENXEVMN | 子笔记 |
| S2 | Aldegheri等2023：Scene context predictions | PKFMCY3W | A6ELTT9D | 独立关联笔记；复用原文献 |
| S3 | Aldegheri等2026：Visual cortex | I79NW9M2 | XUMI7DTQ | 子笔记 |
| S4 | DiLorenzo/Rock：Righting of the frame | 4AL8UX2H | EYIYQPGL | 子笔记 |
| S5 | Kotabe等：The order of disorder | L244LH65 | Y5GCA723 | 独立关联笔记；复用原文献 |
| O1 | Ploydanai：Designing attractive stores | WLGX698F | EF8QCNFC | 子笔记 |
| O2 | Yıldırım等：Drawing Desk Arrangement | 4C3Y4IDU | ZZ9H8SX5 | 子笔记 |
| C1 | Kelly/McNamara：Spatial memories | LGB2AP46 | 66ULK9F6 | 子笔记 |
| C2 | Palmer/Guidi：Rectangle goodness-of-fit | GZIP798F | 7NIZZ2K6 | 子笔记 |

综合论证的本地文本为[建筑组织、局部适配与有序预期的论证逻辑](local-adaptation-argumentation-2026-12-01.md)。
它以建筑学为主线，分别标明知觉实验、项目推论、反例与尚未验证的连接；完整预期
“形态、款式、势”与当前仅“势”的范围随笔记保留。未添加评分参数或冻结公式。

## 使用接口与可追溯证据

按用户最新指示，本轮归档通过Zotero插件提供的本地Connector及已安装的
Better BibTeX JSON-RPC接口完成，未再使用桌面自动化。当前会话没有暴露专门的
Zotero MCP方法，故不把本次调用说成MCP写入。

新文献与笔记经 `connector/saveItems` 保存。原条目加入分类前，使用
`item.pandoc_filter` 验证全部14个citekey各自唯一且指向预期原条目；随后
`collection.scanAUX` 使用包含全部14项的清单，保留原11项并加入原3项。
该调用在创建独立笔记前执行，避免替换分类成员时移出笔记；后续没有再执行它。

独立笔记保存的HTTP连接报告重置；未重试该写操作。随后回读确认4条笔记均已
实际保存，并验证正文和唯一条目键，避免因重试产生重复笔记。

证据保存在[归档目录](../../../outputs/research/local-adaptation-zotero-20261201/)：

- [机器回执](../../../outputs/research/local-adaptation-zotero-20261201/archive-receipt.json)及[最终分类回读](../../../outputs/research/local-adaptation-zotero-20261201/final-collection-readback.json)。
- [来源与笔记键映射](../../../outputs/research/local-adaptation-zotero-20261201/source-item-map.json)、原条目写入前快照与写入后保留核验。
- Connector请求／响应、BBT唯一性预检、完整AUX清单、分类请求／响应及逐条子笔记回读。
- [接口能力与限制](../../../outputs/research/local-adaptation-zotero-20261201/connector-capabilities.md)：已安装版本、受支持接口、源码位置及能力边界。

本回执仅记录文献归档。阶段2继续跳过且未完成；`.6e`仍在研究／设计，`.6d`
继续暂缓，`.6f`未启动。本轮未运行模型、修改运行时代码、IFC或产品缓存。
