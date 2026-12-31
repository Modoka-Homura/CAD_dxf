# V52 核验与迁移

把新包解压到新目录。保留旧任务和校验清单。运行 python verify.py、python tracecad.py test、python tracecad.py demo。旧任务 status 只查看原记录，升级不会自动追改旧审计或重新签认。使用新目录 build 或只读 inspect 复核旧图。

## 自动检查

start、retry、build 共用 src/check52.py，重新读取候选 DXF。audit.json 中 check52 含文件摘要、检查范围、warnings 和 sections。复核时查 visual.zip 内同一份 audit.json。提示中 handles 可定位实体，at 使用图面坐标 (x,−CAD y)。检查过程不移动顶点、不删线、不自动改字。

- 检查 ROUTE 直线重复、反向重合、部分共线、零长、小于 2 图面单位的短段。圆弧不按弦线判重叠。检查靠框但间距不超过 2 单位的折线端点。刻意留空也可能被提示。
- 线路场景按原生输出顺序回查折线坐标和 bulge、矩形、对角线与独立端口数。机箱核对声明外框与闭合 FRAME，内部开放分隔线允许存在。
- 对中心对齐 TEXT 估算旋转文字范围，检查重叠和异常字符。有 canvas 时检查边界。字体差异可能导致误报，未做 OCR 或文字含义核验。
- 发现疑点仍可查看候选。review 给 pass 但仍有警告会进入 HUMAN。确认有错时首轮用 fail 并给证据，按原有流程修订一次。若只需人工确认，保留原任务并在外部记录核查结论，不强行改图消除提示。
- inspect 面向本程序生成的二维 DXF。不能替代通用 CAD 检查，块参照、布局、外部图层、MTEXT 等不作完整解析。

## 可选原图截面

只在线路场景使用 prepare 的 --limits。参见 examples/limits52.json，其坐标仅适用于 demo。没有可靠对应区域就省略，photo_checked=false 表示没有核对原图。

    python tracecad.py prepare photos work/job02 --limits limits.json

在 limits.json 的 photo_sections 下，每项填 frame（F0 为 0）、rotation（逆时针 0/90/180/270 度）、photo 和 drawing。两个数组独立给出 [方向,固定坐标,起点,终点]。h 表示数横线，固定 x 扫 y；v 表示数竖线，固定 y 扫 x。照片按旋转后左上角像素填写，固定坐标与图边至少相距 11 px。drawing 按图面坐标填写。避开文字、折点、跳线与标记，选择方向与线路的实际交叉关系。

程序核对照片哈希，在固定位置及左右或上下 6 px 处各取 10 px 宽带测峰。三次数量稳定且非零时与 DXF 截面交点数量比较。match 表示数量相符，mismatch 表示不一致，uncertain 表示空白、波动、近弧、端点或多义交点。分辨率不足、密线和稳定噪声会影响结果。窗口由人或 GPT 指定，程序不自动配准，数量不证明连接正确。

仅检查既有图时可用下列命令。cuts.json 直接写 photo_sections 内层对象。--scene 指向同一任务的 normalized.json。此命令向终端打印结果，不修改任务或改变复核状态。

    python tracecad.py inspect candidate.dxf --scene normalized.json --job work/job02 --cuts cuts.json

## 历史逻辑复用

复用 sections493.measure 和 rect494 的相邻边正交判据。旧的自动拟合、线束合并、字符猜测不进入正式出图。自用版另有静态索引，按文件名初分用途，列出摘要、重复文件、顶层函数和导入项。静态分类不等于逐个运行或证明无用。
