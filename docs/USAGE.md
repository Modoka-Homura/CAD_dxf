# 安装、出图与复核

先完整解压到可写短路径，如 D:\CAD52。以下命令在解压后的根目录运行。Python 3.12 已在 Linux 离线流程验证。Windows 安装 Python 3.12 时保留 py 启动器和 Tk。首次安装依赖需要访问软件源。建议先运行 python verify.py 校验原包，校验清单不能代替来源认证。

## Windows 快速入口

双击 DEMO_52.bat，首次自动建 .venv52 和安装依赖。结束后打开结果目录，用 CAD 查看 candidate.dxf。每次创建新任务。也可用 cmd 手动安装。

```bat
py -3.12 -m venv .venv52
call .venv52\Scripts\activate.bat
set PYTHONUTF8=1
python -m pip install -r requirements.txt
python tracecad.py test
python tracecad.py demo work/demo01
```

## Linux 或 macOS

```sh
python3.12 -m venv .venv52
. .venv52/bin/activate
python -m pip install -r requirements.txt
python tracecad.py test
python tracecad.py demo work/demo01
```

合成示例包含两框、12D 和 48D、双划和叉号。examples/scene.json 是示例结构。demo 会按新生成的输入补入哈希，输出 work/demo01/case/1/result/candidate.dxf，预期 WAIT_REVIEW。它验证绘制链路，不测读图。换目录重跑，禁止覆盖已有结果。

## 用自己的图

1. 将总图命名为 00_main.jpg，细节图依序编号。prepare 读取同一目录下 1 至 25 个 JPG、PNG、WEBP 文件，也接受单个图片路径。先在副本上清理不允许外传的内容和元数据。准备操作会复制原图。
2. 把照片目录拖到 START_52.bat，单张扫描图则进入选区界面。命令行可任选以下一种，每次用新任务名。无桌面环境使用 prepare。

```sh
python tracecad.py prepare photos work/job01
python tracecad.py scan scan.png work/job02 --pick
```

3. 在授权环境中把 job01/request.zip 的图片、request.txt 和输入说明交给支持视觉的模型。若无法解压则分开提供。按包内提示返回单个 UTF-8 JSON，保留 input_sha256，不带 Markdown。存为 work/answer.json。隐私图不得直接发送外部服务。程序不会自动读取聊天回复。
4. 用 RUN_52.bat 选择 start，输入新案例目录、回复文件、任务目录。或执行以下命令。

```sh
python tracecad.py start work/case01 work/answer.json --job work/job01
python tracecad.py status work/case01
```

5. WAIT_REVIEW 时检查 1/result/candidate.dxf、audit.json、1/visual.zip。把 1/review_template.json 复制到案例外作为 work/vote.json，保留 parent，给出 verdict 和非空 evidence。对照原图检查端口次序和归属、分支和跨线、线型符号、文字数字和排版。fail 时 category 可选 route、text、mark、source、unsupported、program。仅计数吻合不足以判 pass。uncertain 交人工。
6. RETRY 时读取该轮 repair.zip，按 retry_template.json 返回 reason、原 parent 和完整 scene，或用 edits 代替 scene。每个修改给出 path 数组、old 和 new，最多 100 项。复核和修复使用不同 parent，必须从各自模板复制。只在相应状态执行。

```sh
python tracecad.py review work/case01 work/vote.json
python tracecad.py retry work/case01 work/fix.json
python tracecad.py status work/case01
```

第二轮用 2/ 下的新模板重新复核。退出码 2 表示 RETRY，3 表示 HUMAN。仅允许一次修正。原图不清先补图，再开新任务。REVIEW_PASSED 只说明本次复核通过，工程交付仍要人工签认。case.json、Claude.tsv、backlog.json 用于追溯。不要在 source、1、2 内增删或修改文件，包括 CAD 自动生成的备份文件。查看时先复制 DXF 到案例外。

## 高级入口

- 迁移已有场景用 python tracecad.py build work/job01 work/answer.json work/rebuilt --actor guided_migration。该命令跳过案例复核流程。
- 仅在获得传输授权并接受 API 费用后设置环境变量 OPENAI_API_KEY 和 CAD49_MODEL。python tracecad.py online work/job01 work/api01 会向外部接口发送图文并直接构建。online-focus 也会外发。订阅额度不作为 API 凭据。默认示例、测试、回放均无需密钥。
- 通过 python tracecad.py focus --help 等查看选项。中文方框先检查系统及 CAD 中文字体，核对 DXF TEXT 的原始值。图面坐标不推导实际施工距离。
