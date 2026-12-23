Unicode true
RequestExecutionLevel user
!include "MUI2.nsh"
!include "x64.nsh"
Name "遮一帧 0.4.0"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\Zheyizhen-0.4.0"
SetCompressor /SOLID zlib

Icon "${STAGE}\app.ico"
UninstallIcon "${STAGE}\app.ico"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Zheyizhen-0.4.0"
VIProductVersion "0.4.0.0"
VIAddVersionKey "ProductName" "遮一帧"
VIAddVersionKey "FileDescription" "遮一帧 Windows x64 安装程序"
VIAddVersionKey "FileVersion" "0.4.0"
VIAddVersionKey "LegalCopyright" "Zheyizhen contributors"
!define MUI_WELCOMEPAGE_TITLE "安装遮一帧 0.4.0"
!define MUI_WELCOMEPAGE_TEXT "为当前用户安装录屏隐私编辑器，包含本地识别模型和视频工具。$\r$\n$\r$\n将创建桌面与开始菜单快捷方式。安装位置为 $INSTDIR。"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\Zheyizhen.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK "仅支持 64 位 Windows。"
    Abort
  ${EndIf}
  StrCpy $INSTDIR "$LOCALAPPDATA\Programs\Zheyizhen-0.4.0"
  IfFileExists "$INSTDIR\*.*" conflict
  IfFileExists "$DESKTOP\遮一帧 0.4.0.lnk" conflict
  IfFileExists "$SMPROGRAMS\遮一帧 0.4.0.lnk" conflict
  Return
  conflict:
  MessageBox MB_OK "安装目录或快捷方式已存在。请先卸载旧版，或检查同名文件。"
  Abort
FunctionEnd

Section
  SetOutPath "$INSTDIR"
  File /r /x "__pycache__" /x "*.whl" "${STAGE}\*.*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$DESKTOP\遮一帧 0.4.0.lnk" "$INSTDIR\Zheyizhen.exe" "" "$INSTDIR\app.ico"
  CreateShortcut "$SMPROGRAMS\遮一帧 0.4.0.lnk" "$INSTDIR\Zheyizhen.exe" "" "$INSTDIR\app.ico"
  WriteRegStr HKCU "${KEY}" "DisplayName" "遮一帧"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "0.4.0"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\app.ico"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd

Section "Uninstall"
  StrCmp $INSTDIR "$LOCALAPPDATA\Programs\Zheyizhen-0.4.0" +2
  Abort
  Delete "$DESKTOP\遮一帧 0.4.0.lnk"
  Delete "$SMPROGRAMS\遮一帧 0.4.0.lnk"
  DeleteRegKey HKCU "${KEY}"
  !include "${MANIFEST}"
  Delete "$INSTDIR\Uninstall.exe"
  SetOutPath "$TEMP"
  RMDir "$INSTDIR"
SectionEnd
