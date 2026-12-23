# 遮一帧 · Zheyizhen

**为中文录屏而生的本地打码工具与评测集。** 识别中文字段、逐字输入的令牌和短时弹窗，导出静音 MP4。另附独立的离线评分工具。

Local Chinese screen-recording redaction with RapidOCR, plus a separate benchmark with six synthetic clips. The scorer needs no OCR model or audit log.

![实心遮挡演示，左侧为合成原片，右侧为成片](engine/demo.gif)

## [试用遮一帧 v0.3.1 编辑器](engine/) · [自动引擎 v0.1 实测](engine/comparison/)

准备带 Tk 的 Python 3.12、FFmpeg 与 ffprobe。在仓库根目录执行以下命令，打开合成录屏后点「自动扫描」。点击时间轴检查短闪弹窗，拖动画框补遮，再导出静音副本。

```sh
python -m pip install -r engine/requirements.txt
python engine/editor.py dev/D03.mp4
```

**发布前请复核成片。** v0.3.1 沿用 v0.1 自动引擎。此前未经人工补遮的结果在参与调试的开发集上完整覆盖 27/27，在本地留出集上为 35/42，仍有 7 个目标事件未全程遮住。留出集由同一开发者制作，尚无独立盲测。两组均只使用模拟素材。

## 中文录屏评测集

![开发集场景预览](preview.png)

**开发集 v0.1**　6 条视频 · 720 帧 · 27 个目标事件 · 116 个对照事件。所有身份字段均为虚构占位。

## [第一轮实测榜单 · OpenScrub 与 unleak CN](leaderboard/)

两款工具在 7 次 100 毫秒通知中均未完整覆盖目标。开发集与留出集各有一种配置超过 2% 误遮上限。各分区独立评估，暂不设总名次。

| 分区 | 配置 | 完整覆盖事件 | 普通字段误遮 | 2% 上限 |
|---|---|---:|---:|---|
| 开发集 | unleak CN | 5/27 | 1/116 | 通过 |
| 开发集 | OpenScrub | 2/27 | 3/116 | 超出 |
| 留出集 | OpenScrub | 4/42 | 2/116 | 通过 |
| 留出集 | unleak CN | 15/42 | 3/116 | 超出 |

[查看图表、配置和置信区间](leaderboard/) · [离线交互版](leaderboard/index.html) · [结果 JSON](leaderboard/results.json)

## 先跑一次自测

建议使用 Python 3.12。在仓库根目录运行以下命令。首次安装需要网络，评分可离线完成。

```sh
python -m pip install -r requirements.txt
python evaluate.py --self-test
```

Windows 安装依赖后也可以双击 `run.cmd`。自测用临时文件构造三种输出。下表是校验评分器的预期结果，不代表任何脱敏产品的表现。

| 输出 | 完整遮挡事件 | 误遮事件 | 通过 2% 误遮上限 |
|---|---:|---:|:---:|
| 原片 | 0 / 27 | 0 / 116 | 是 |
| 全屏涂黑 | 27 / 27 | 116 / 116 | 否 |
| 直接按标注画实心框 | 27 / 27 | 0 / 116 | 是 |

## 评测自己的工具

1. 将 `dev/D01.mp4` 至 `D06.mp4` 分别输入待测工具。保留原分辨率、帧率、帧序、时长，导出为**实心遮罩**。请勿剪裁、插帧或按标注生成参测结果。
2. 把六个同名成片放在 `results/`，保留源文件。无需提交识别文本或审计日志。
3. 运行批量评分，或只测一条。

```sh
python evaluate.py results > report.json
python bench.py --source dev/D04.mp4 --video results/D04.mp4 --xml dev/D04.xml --cuts 60
```

报告中的 `complete / targets` 为完整覆盖事件比例，`obscured / control_events` 为误遮事件比例。先核对 `passes_control_cap`，再比较完整覆盖率。短闪按时长独立统计。每桶目前只有一个事件，不足以比较工具优劣。

## 样片

全部为 1280×720、30 fps、4 秒、H.264、无音轨。每帧至少 12 个普通字段。框由生成器同步写入 [CVAT 视频 XML 子集](PROTOCOL.md)。[清单](dev/manifest.json)记录切镜帧和 SHA-256。

| 视频 | 场景 | 重点 |
|---|---|---|
| [D01](dev/D01.mp4) | 客户资料 | 中文标签、微信号与 QQ 占位、邮箱 |
| [D02](dev/D02.mp4) | 深色终端 | Consolas 逐字输入，首个字符开始计分 |
| [D03](dev/D03.mp4) | 通知 | 100、200、500 ms 短闪 |
| [D04](dev/D04.mp4) | 工单切换 | 第 60 帧切换，敏感字段替换为普通字段 |
| [D05](dev/D05.mp4) | 寄送清单 | 小字移动、低码率 H.264 二次压缩 |
| [D06](dev/D06.mp4) | 深色云配置 | 虚构标识、大小写和相似字符 |

D04 使用专用 Tk 窗口逐帧采集，逐像素核对预设图。其余为直接渲染。六片共享模板，无法代表真实平台、不同的系统缩放和全部字体。留出集不会放在本仓库。当前评分仅适用同帧对齐的实心遮罩，模糊、马赛克、语音不在适用范围。

## 数据来源与复现

- 只使用 IANA 保留域名 example.org、全零号码、含非法字符的账号占位、虚构姓名与地址。证件号含无效区划及日期。云标识由 DEMO、TEST 等固定文字构成，没有有效凭据。评测关注在指定标签下应否遮挡，不验证这些字符串可否注册。
- Windows 如需重建开发片，安装 FFmpeg、Tk、微软雅黑与 Consolas，运行 `python generate.py rebuilt`。D04 会短暂显示测试窗口，若窗口像素与预设不一致则停止。字体和编码器版本会影响输出，横向比较请使用仓库所带的原片。
- 参见[评分协议与局限](PROTOCOL.md)。相关复现报告见 OpenScrub [#29](https://github.com/austinmabry/OpenScrub/issues/29) 和 [#30](https://github.com/austinmabry/OpenScrub/issues/30)。

## 许可

代码按 [Apache-2.0](LICENSE-APACHE-2.0.txt) 发布。开发样片、标注、预览图按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 发布。引用请注明 [遮一帧 / yuancheng-ux](https://github.com/yuancheng-ux/zheyizhen)、版本、许可和改动。第三方软件、字体及模型不随包分发。
