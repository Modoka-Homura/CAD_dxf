# V52 维护地图

V52 整理 V50.1 至 V50.4 的入口、分发、复核与测试。保留模块原名和数据协议版本，旧 JSON 中的 version 不要批量替换。不是新训练的模型。

|位置|职责|
|---|---|
|tracecad.py|唯一推荐入口，分派命令、示例和测试|
|src/PROMPT498.txt、ai498.py|图片、约束、模型回复格式、哈希绑定、几何校验、绘制调度|
|src/param50.py、detail496.py|展开成组线路、标记和跨线，生成分层 DXF。旧版独立 compile_sheet 需要额外 OpenCV，不属于当前入口|
|src/sections493.py、preview498.py|截面和重叠检查、预览。截面数不能验证出口归属|
|src/lean499.py|选择局部窗口、焦点复核、费用估算。费用取决于传入的实际账单与单价|
|src/workflow501.py|隔离输入、校验修改、复核状态和 Claude 日志|
|src/street502.py|street-1 街道设施与距离标注|
|src/panel503.py|panel-1 机箱、重复单元、尺寸和表格|
|tests、src/sample.py|离线测试和合成场景。接口模拟不能证明线上调用成功|

## 迁移约定

先备份原目录，新版本解压到新目录。不要复用 .venv52。在新机重建环境，依次运行 verify、test、demo。当前验证组合为 Python 3.12、ezdxf 1.4.5、numpy 2.3.5、Pillow 13.0.0、scipy 1.17.0。requirements.txt 给出下限。

历史任务连同输入、模型原答、完整 case 和复核依据另存，按原相对路径复制，用 status 检查。禁止覆盖旧 DXF。遇到旧格式不兼容，保留原始包，使用原版本读取后显式迁移到新目录。不得重算输入哈希伪装成原始判读。

两版同步时，仅移植经过检查的通用源码、提示协议、合成测试、共享文档和依赖变动。保留各版独立入口说明、交接、隐私策略。新功能先用合成失败用例复现，再修复，再做历史回放。版本清单只用于发现意外变动，不能防止恶意替换。


## 仓库维护与首次提交

在本包单独解压的新目录中操作。创建空仓库时无需再生成 README、.gitignore 或许可证。公开前请核对发布权限、署名与第三方材料。只提交本包内容，保留隐藏文件和目录。切勿导入自用版、真实图纸或旧项目的 Git 历史。

```sh
git init -b main
git add .
git diff --cached --stat
python verify.py --git
git commit -m "TraceCAD V52.1 with PolyForm Noncommercial 1.0.0"
```

检查文件名和内容后再关联自己的远端并推送 main。不要上传压缩包本身。CI 仅跑清单、合成测试和示例，不配置密钥。默认 .gitignore 只放行清单文件，不能保护已经跟踪的内容。新增源码应逐个放行。不要用 git add -f 绕过检查。

维护时先审查 git diff --cached，再运行 python manifest.py 更新暂存内容对应的清单，git add MANIFEST.sha256 后重新校验。不要把真实图纸、地址、复核回复、工作目录、令牌或模型请求写进测试、提交历史或 Issue。

