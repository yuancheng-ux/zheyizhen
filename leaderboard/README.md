# 中文录屏打码实测 · 第一轮

2026-12-24 · [评分器与开发集快照](https://github.com/yuancheng-ux/zheyizhen/tree/1cbc2db06f0d5524d49cce2cec92735bc2d8f58a) · [脱机交互图表](index.html) · [机器可读结果](results.json)

**两款工具都没有同时在两组样片上通过 2% 的误遮上限。** 在全部 7 个 100 ms 的通知事件中，两者均未完整遮住任何一个。涉及短时弹窗时，建议重点人工复查。

本轮是两套固定配置的探索性比较。仅评价本地、实心遮罩、无人工修订的输出。表内按是否通过误遮上限、再按完整覆盖率排序，不合并两组数据评冠军。样片包含为测试上下文专门设计的无效账号、虚构密钥、中文姓名和地址等字段，工具未必声明支持。数字不能解释成普遍识别率。

[下载交互版 HTML](https://raw.githubusercontent.com/yuancheng-ux/zheyizhen/main/leaderboard/index.html) 后用浏览器打开，可离线切换两组结果。若浏览器显示源码，使用“另存为”保存为 HTML。

![开发集覆盖率、误遮和短闪对比](preview.png)

## 开发集 · 6 条公开片

| 配置 | 完整覆盖 | 仅部分帧达标 | 无帧达标 | 对照误遮 | 2% 上限 |
|---|---:|---:|---:|---:|---|
| unleak CN | 5/27 (18.5%) | 3 | 19 | 1/116 (0.86%) | 通过 |
| OpenScrub | 2/27 (7.4%) | 2 | 23 | 3/116 (2.59%) | 超出 |

两款工具在终端逐字输入、低码率寄送清单和深色云配置三条片上都没有完整覆盖目标事件。逐项结果见 JSON 的 dev.tools 下的 clips 和 events。

## 留出集 · 6 条私有片，仅公布汇总

| 配置 | 完整覆盖 | 仅部分帧达标 | 无帧达标 | 对照误遮 | 2% 上限 |
|---|---:|---:|---:|---:|---|
| OpenScrub | 4/42 (9.5%) | 3 | 35 | 2/116 (1.72%) | 通过 |
| unleak CN | 15/42 (35.7%) | 5 | 22 | 3/116 (2.59%) | 超出 |

每组 116 个对照事件，误遮 2 个与 3 个就会落在阈值两侧。留出片由同一开发者制作，使用不同布局，同机本地运行，未经过独立第三方盲测。留出视频、标注、单片结果、路径和日志均未发布。

## 短闪事件 · 完整覆盖数 / 事件总数

| 分区 | 配置 | 100 ms | 200 ms | 500 ms |
|---|---|---:|---:|---:|
| 开发 | OpenScrub | 0/1 | 0/1 | 1/1 |
| 开发 | unleak CN | 0/1 | 1/1 | 1/1 |
| 留出 | OpenScrub | 0/6 | 0/6 | 0/6 |
| 留出 | unleak CN | 0/6 | 6/6 | 6/6 |

## 口径与不确定性

一个连续出现的敏感值算一个事件。所有标注帧均通过像素检查才记完整成功。对照字段任一帧遮挡达到阈值即计一次误遮。误遮分母与敏感事件分母不同。跨镜残留也可能带来偶然覆盖。评分以成片为准，不能证明工具识别了正确类别，亦不能保证隐私安全。

差值为 OpenScrub 减 unleak CN 的完整覆盖率，按整片配对 bootstrap 重采样 20,000 次，种子 20261224。开发集为 −11.1 个百分点，95% 百分位区间 [−21.2, 0.0]，未发现显著差异。留出集为 −26.2 个百分点，区间 [−28.6, −21.4]。区间只描述本批视频重采样的波动，不包括模板选择、运行版本和评分误差。每组仅 6 片，不能外推到真实平台。[完整协议](../PROTOCOL.md)

## 复现公开部分

Windows x64，Python 3.12，OpenCV 4.12.0.88，NumPy 2.2.6，ONNX Runtime 1.22.1。使用 [OpenScrub 1.0.99](https://pypi.org/project/openscrub/1.0.99/) 的 ONNX PP-OCRv5 CPU 文字模式，未安装可选 spaCy 模型。使用 [unleak 0.1.0](https://github.com/jasonmello/unleak/tree/39013e3cd114178456c73add14a9eaead4717c08) 与 rapidocr-onnxruntime 1.4.4，号码地区 CN。没有额外正则、目标词表、在线模型或手工遮罩。不同配置不能据此归因到 OCR 或跟踪算法。

两工具并行试跑时内存不足，丢弃该轮所有输出。正式轮在开发集和留出集使用同一配置，逐个子进程串行运行。24 份成片均重新解码核分，结果一致。参考命令在仓库根目录执行，需事先安装上述两个 CLI、FFmpeg 和评分依赖，确保没有自定义 .unleakrc。

```powershell
$env:OPENCV_FFMPEG_THREADS='2'
$env:OMP_NUM_THREADS='2'
$env:OPENBLAS_NUM_THREADS='1'
$env:OPENCV_FOR_THREADS_NUM='2'
New-Item -ItemType Directory -Force -Path results/open,results/cn | Out-Null
foreach ($file in Get-ChildItem dev/D*.mp4) {
    openscrub $file.FullName --engine onnx --device cpu --categories name,dob,phone,ssn,email,address,card,apikey,ipaddr --mode box -o "results/open/$($file.Name)"
    if ($LASTEXITCODE) { throw "OpenScrub failed" }
    unleak $file.FullName --style box --phone-regions CN --no-report -o "results/cn/$($file.Name)"
    if ($LASTEXITCODE) { throw "unleak failed" }
}
python evaluate.py results/open
python evaluate.py results/cn
python bench.py --paired leaderboard/dev-pairs.csv
```

公开的 [dev-pairs.csv](dev-pairs.csv) 中 a 为 OpenScrub，b 为 unleak CN。区间按二元事件列对齐后计算。JSON 中 pass 仅表示对照误遮通过 2% 上限；carry_candidate_frames 按字段与帧组合计数。两套结果均不代表对实际视频发布的安全背书。
