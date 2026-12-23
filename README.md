# 遮一帧 · Zheyizhen

**为中文录屏做本地隐私打码。** 扫描邮箱、联系方式、账号和终端凭据，用时间轴检查一闪而过的通知，再把视频另存为静音 MP4。

[下载 Windows x64 客户端](https://github.com/yuancheng-ux/zheyizhen/releases/download/v0.4.0/Zheyizhen-0.4.0-x64-Setup.exe) · [版本说明与签名校验](https://github.com/yuancheng-ux/zheyizhen/releases/tag/v0.4.0) · [使用指南](engine/README.md) · [反馈问题](https://github.com/yuancheng-ux/zheyizhen/issues)

> **安装提示**　v0.4.0 使用项目自签名证书，Windows 默认不信任该发布者。请核对下载来源和发布页上的 SHA-256。无需安装根证书或关闭安全防护。

![遮一帧客户端，左侧预览自动马赛克，右侧编辑遮罩，下方显示自动和手动轨迹](docs/editor.png)

## 录完一段教程，怎么发出去？

1. **打开录屏**，点击「自动扫描」。内置中文 OCR 模型，使用 CPU 在本机处理，无需账号、API 密钥或上传视频。
2. **复核遮罩**，点击右侧轨迹定位，按左右键逐帧查看。需要补遮时，在画面上拖动鼠标，再设定起止帧。
3. **导出静音副本**，使用新文件名。分享前重新播放成片，重点检查滚动文字、通知和切镜。

默认马赛克用独立色块覆盖原文。也可以在右侧切换雾蓝、薄荷、夜幕或纯黑。低分辨率录屏会回看相邻帧，尝试补上 OCR 稍晚才认出的字段。

## 支持范围

| 项目 | 当前版本 |
| --- | --- |
| 客户端 | Windows x64，当前用户安装，内置 Python、RapidOCR、FFmpeg |
| 输入 | 未旋转的 SDR H.264 MP4，恒定 1–60 fps，最长 5 分钟，像素总数不超过 1920 × 1080 |
| 输出 | 同尺寸静音 MP4，移除原音轨、字幕和源文件元数据，不覆盖原片 |
| 手动编辑 | 固定框、时间范围、重画、停用、撤销与重做。编辑记录仅保存在内存中 |

**自动扫描可能漏遮或误遮。** 极小文字、透明浮层、严重压缩和快速运动仍需人工检查。当前不自动识别人脸、车牌或二维码。导出移除整条音轨。

## 从源码启动

使用带 Tk 的 Python 3.12，确保带 libx264 的 FFmpeg 和 ffprobe 在 PATH 中。在仓库根目录运行以下命令。

```powershell
python -m pip install -r engine/requirements.txt
python engine/editor.py
```

命令行可用 `python engine/redact.py input.mp4 -o output.mp4` 直接导出纯黑遮罩版本。

[开发与测试](engine/README.md) · [Windows 打包](packaging/windows/README.md) · [第三方组件](packaging/windows/THIRD-PARTY.txt) · [Apache-2.0](LICENSE-APACHE-2.0.txt)

反馈问题时请使用虚构数据，避免上传真实账号、密钥或未打码的个人信息。
