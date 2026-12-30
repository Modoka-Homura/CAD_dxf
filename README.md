# TraceCAD V52.1 · GitHub 版

把经过视觉模型判读的图纸转为可编辑的 DXF 候选，支持通信线路、街道设施和机箱图。程序执行几何检查与复核记录。需要外部模型或人工提供场景 JSON。离线演示无需密钥。未附真实工程资料。

Windows 解压后双击 DEMO_52.bat。其他环境使用 Python 3.12。

```sh
python verify.py
python -m pip install -r requirements.txt
python tracecad.py test
python tracecad.py demo
```

查看 work/demo/case/1/result/candidate.dxf。继续阅读 [使用说明](docs/USAGE.md)、[模块及迁移](docs/ARCHITECTURE.md)、[GPT 交接](GPT_HANDOFF.md) 和 [Claude 核查表](Claude_V52.tsv)。

## 授权范围 / License

本项目采用 [PolyForm Noncommercial License 1.0.0](LICENSE)（SPDX 标识符 `PolyForm-Noncommercial-1.0.0`）。源码公开，允许个人为非商业目的下载、运行和在本地修改，也可以按许可证分享原版或修改版。分发时须向接收者提供许可证全文或其中列出的官方链接，并转交许可方提供的所有 `Required Notice:` 声明。

用途是否涉及商业利益，不能只看软件是否收费。例如，普通营利性企业将工具用于日常工程生产，或个人用它承接付费绘图业务，通常需要另行取得授权。许可证对教育机构等列明的组织有特别规定。需要额外商业授权时，请联系仓库维护者。第三方依赖遵循各自的许可证。以上为摘要，具体条款以 [LICENSE](LICENSE) 为准。

TraceCAD is available under the [PolyForm Noncommercial License 1.0.0](LICENSE). You may run and modify it locally for noncommercial purposes. You may also share original and modified copies under the license. Include the terms or the official license URL and pass along all required notices. Commercial activities outside the permitted purposes require separate permission. See the license for organizational permissions and full terms. Third-party dependencies retain their own licenses.

## 首次提交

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

## V52 检查入口

[核验与迁移说明](docs/CHECK52.md) · 新生成的图自动执行几何复查。结果见 audit.json 的 check52。原图数线需要指定取样窗口。运行 python tracecad.py inspect work/demo/case/1/result/candidate.dxf 可对旧图做只读几何检查。
