# Windows x64 打包

使用带 Tk 的 Python 3.12、.NET Framework 4.x C# 编译器和含简体中文 MUI2 资源的 NSIS 3。构建脚本只封装已准备好的目录，不下载依赖、不自动签名。

1. 在仓库外创建干净的运行目录，解压官方 CPython 3.12 x64 embeddable 包。补入同版本的 Lib/tkinter、tcl、_tkinter.pyd、Tcl/Tk DLL 和必需的运行库。将 python312._pth 设置为三行，依次为 python312.zip、点号和 Lib。
2. 安装 engine/requirements.txt 中的依赖到该目录，复制 engine 下的运行模块和图标，添加 ffmpeg.exe、ffprobe.exe、所需 DLL、项目及第三方许可证和 THIRD-PARTY.txt。排除测试脚本、缓存、签名密钥和所有用户素材。
3. 在仓库根目录运行下列命令。替换示例路径，输出文件名必须未被占用。发布构建应先对启动程序签名，再封装并签名安装包。

```powershell
$stage = 'C:\build\stage'
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /target:winexe /platform:x64 /codepage:65001 "/win32icon:$stage\app.ico" "/out:$stage\Zheyizhen.exe" packaging\windows\Launcher.cs
py -3.12 packaging/windows/build.py $stage C:\build\Zheyizhen-0.4.0-x64-Setup.exe --makensis C:\NSIS\makensis.exe
```

安装在当前用户的 LocalAppData 下，使用独立版本目录，创建桌面与开始菜单快捷方式。卸载清单按构建时的文件路径生成。运行目录内不要存放自己的项目文件。

发布前核对依赖来源、许可与源码提供义务，验证签名和安装包内容，测试安装、启动、扫描、导出和卸载。项目自签名不提供公共 CA 的身份保证。不要将签名私钥提交到仓库。
