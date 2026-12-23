# Windows x64 本机打包

仓库仅提供安装脚本。需要 Python 3.12 和带 MUI2、简体中文资源的 NSIS 3。构建脚本只负责封装已准备并检查过的独立运行目录，不下载依赖，不签名。

1. 在仓库外新建空目录，例如 `C:\build\stage`。解压官方 CPython 3.12 x64 embeddable 包。补入同版本同架构的 `Lib/tkinter`、`tcl`、`_tkinter.pyd`、Tk/Tcl DLL 及所需运行库。将 `python312._pth` 设置为三行，分别为 `python312.zip`、`.`、`Lib`。
2. 用同版本 Python 的 pip 通过 `--target C:\build\stage` 安装 `engine/requirements.txt` 及依赖。复制 `engine` 下的 `editor.py`、`review.py`、`finish.py`、`redact.py`、`app.ico` 到运行目录根部。加入带 libx264 的 ffmpeg.exe、ffprobe.exe 和所需 DLL。保留各组件许可文件，分发前单独检查各依赖的授权及源码提供义务。
3. 检查整个目录，确认不含用户文件、缓存、私有数据或其他工具。NSIS 会递归包含该目录，排除 __pycache__ 与 wheel 文件。先用目录里的 python.exe 启动 editor.py 进行扫描和导出测试。
4. 在仓库根目录执行以下命令，输出路径必须是新文件。

```powershell
py -3.12 packaging/windows/build.py C:\build\stage C:\build\Zheyizhen-0.3.0-x64-Setup.exe --makensis C:\NSIS\makensis.exe
```

安装器写入当前用户的 `%LOCALAPPDATA%\Programs\Zheyizhen-0.3.0`，创建桌面和开始菜单快捷方式。遇到同名目录或快捷方式会停止。关闭编辑器后可在 Windows 已安装的应用中卸载。卸载清单按构建时的文件路径生成，避免将自己的项目文件放进运行目录。
