# TraceCAD V52.1

[English](#english) · [安装与使用](docs/USAGE.md) · [核验说明](docs/CHECK52.md) · [许可证](LICENSE)

TraceCAD 把通信布线图、机柜图和室内平面图的扫描件或截图重绘为可编辑的 **DXF 文件**。你可以在 CAD 中单独选中线路、设备轮廓和文字，继续修改图纸。

处理自己的图纸时，你需要用 ChatGPT 或其他能看图的 AI 识别图中内容，并将识别结果保存为 JSON。TraceCAD 在本地读取这份文件，绘制图形并标出需要核对的位置。按下面的文件交换流程操作，无需配置 API 密钥。

## 先试一张示例图

准备好 Python 3.12，下载并完整解压项目。首次安装依赖需要联网。

**Windows** 用户可直接双击 `DEMO_52.bat`。运行完成后，在自动打开的文件夹里用 CAD 打开 `candidate.dxf`。如果窗口提示找不到 `py`，请查看[安装说明](docs/USAGE.md)。

**macOS 和 Linux** 用户可在项目根目录打开终端，运行以下命令。

```sh
python3.12 -m venv .venv52
. .venv52/bin/activate
python -m pip install -r requirements.txt
python tracecad.py demo work/demo01
```

打开 `work/demo01/case/1/result/candidate.dxf`。你应该能看到两个设备框、标有 12D 和 48D 的两条线路，以及双划和叉号。示例使用预先准备好的识别结果，不调用 AI。再次运行时请换一个新目录名。

## 用自己的图纸生成 DXF

1. **准备图片。** 把同一张图的总图和局部细节放在 `photos` 文件夹里，总图命名为 `00_main.jpg`。支持 JPG、PNG 和 WebP，每次 1 至 25 张。优先用清晰扫描件或原始截图。拍照时尽量正对纸面，避免折痕和反光遮住细线。
2. **生成识别包。** Windows 用户把 `photos` 文件夹拖到 `START_52.bat` 上，记下打开的任务目录。命令行用户运行 `python tracecad.py prepare photos work/job01`。
3. **让 AI 读图。** 确认图片可以外发后，把任务目录里的 `request.zip` 交给视觉模型。如果模型无法解压，请分别提供图片、`request.txt` 和 `input.json`。可以直接使用下面这段提示。

> 请按 request.txt 的要求，先读总图，再用细节图核对线路、符号、文字和尺寸。保留原始 input_sha256，把无法确认的内容写入 issues。只返回一个完整的 JSON 对象，不加代码围栏或解释。

4. **生成图纸。** 将回复保存为 UTF-8 文件 `work/answer.json`。Windows 用户双击 `RUN_52.bat`，选择 `start`，依次输入新案例目录 `work/case01`、回复文件路径和第 2 步的实际任务目录。使用上面命令行示例的用户运行以下命令。

```sh
python tracecad.py start work/case01 work/answer.json --job work/job01
```

5. **对照原图。** 出现 `WAIT_REVIEW` 表示图纸已生成，等待复核。将 `work/case01/1/result/candidate.dxf` 复制到案例目录外再编辑，以保留原始核验记录。打开 `work/case01/1/visual.zip` 对照原图和预览。

## 哪些地方需要自己确认？

重点看密集线路的两端是否接对、交叉处是否需要连接、设备编号和尺寸是否准确。原图缺少尺寸时，按截图估算的距离不能直接用于施工。

遇到 `RETRY`，请查看当前轮次的 `repair.zip`，按[修订步骤](docs/USAGE.md)提交一次更正。遇到 `HUMAN`，请人工核对疑点。即使程序没有报警，也应在交付前复核图纸。

## 使用许可

可按 [PolyForm Noncommercial 1.0.0](LICENSE) 进行非商业使用、本地修改和分享。分发时请附许可条款或其中的官方链接，并保留要求转交的声明。超出许可范围的商业用途需要另行授权。

---

## English

TraceCAD turns scans and screenshots of wiring diagrams, equipment cabinets and floor plans into editable **DXF drawings**. A vision model such as ChatGPT reads the images. TraceCAD uses the resulting JSON to draw the geometry locally and flag potential problems. The file-based workflow requires no API key.

### Try the demo

Install Python 3.12 and extract the entire project. The first installation needs internet access. On Windows, double-click `DEMO_52.bat` and open `candidate.dxf` in the folder that appears. On macOS or Linux, run these commands from the project directory.

```sh
python3.12 -m venv .venv52
. .venv52/bin/activate
python -m pip install -r requirements.txt
python tracecad.py demo work/demo01
```

Open `work/demo01/case/1/result/candidate.dxf` in a CAD viewer. Look for two boxes, two lines labeled 12D and 48D, a pair of ticks and a cross. The demo uses a prepared response and makes no AI calls. Use a new output directory for each run.

### Convert your own drawing

1. Put the main image and detail views in `photos`. Name the overview `00_main.jpg`. Use 1–25 JPG, PNG or WebP files. Clear scans and original screenshots work best.
2. Run `python tracecad.py prepare photos work/job01`. On Windows, you can also drag the folder onto `START_52.bat` and use the job directory it creates.
3. Only share images you have permission to send. Give the vision model the contents of `request.zip`. Ask it to follow `request.txt`, preserve `input_sha256`, record uncertainties in `issues` and return a single JSON object. Save the reply as UTF-8 in `work/answer.json`.
4. Run the command below, substituting your actual job directory. On Windows, you can also choose `start` in `RUN_52.bat` and enter the new case directory, response file and job directory in that order.

```sh
python tracecad.py start work/case01 work/answer.json --job work/job01
```

When you see `WAIT_REVIEW`, copy `work/case01/1/result/candidate.dxf` outside the case folder before editing. Use `work/case01/1/visual.zip` to compare the drawing with the source. Check endpoints, crossings, labels and dimensions before relying on the result. Do not use estimated distances for construction.

If the status is `RETRY`, open the current attempt’s `repair.zip` for correction instructions. One retry is available. A `HUMAN` status requires manual review.

### License

[PolyForm Noncommercial 1.0.0](LICENSE) permits noncommercial use and modification. When sharing copies, include the terms or their official URL and pass along required notices. Commercial use outside the permitted purposes requires separate permission.
