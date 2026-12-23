Unicode true
RequestExecutionLevel user
!include "MUI2.nsh"
!include "x64.nsh"
Name "遮一帧 0.3.0"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\Zheyizhen-0.3.0"
SetCompressor /SOLID lzma
SetCompressorDictSize 16
Icon "${STAGE}\app.ico"
UninstallIcon "${STAGE}\app.ico"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Zheyizhen-0.3.0"
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK "仅支持 64 位 Windows。"
    Abort
  ${EndIf}
  StrCpy $INSTDIR "$LOCALAPPDATA\Programs\Zheyizhen-0.3.0"
  IfFileExists "$INSTDIR\*.*" conflict
  IfFileExists "$DESKTOP\遮一帧 0.3.lnk" conflict
  IfFileExists "$SMPROGRAMS\遮一帧 0.3.lnk" conflict
  Return
  conflict:
  MessageBox MB_OK "安装目录或快捷方式已存在。请先卸载旧版，或检查同名文件。"
  Abort
FunctionEnd

Section
  SetOutPath "$INSTDIR"
  File /r /x "__pycache__" /x "*.whl" "${STAGE}\*.*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$DESKTOP\遮一帧 0.3.lnk" "$INSTDIR\pythonw.exe" '-B -X utf8 "$INSTDIR\editor.py"' "$INSTDIR\app.ico"
  CreateShortcut "$SMPROGRAMS\遮一帧 0.3.lnk" "$INSTDIR\pythonw.exe" '-B -X utf8 "$INSTDIR\editor.py"' "$INSTDIR\app.ico"
  WriteRegStr HKCU "${KEY}" "DisplayName" "遮一帧"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "0.3.0"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\app.ico"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd

Section "Uninstall"
  StrCmp $INSTDIR "$LOCALAPPDATA\Programs\Zheyizhen-0.3.0" +2
  Abort
  Delete "$DESKTOP\遮一帧 0.3.lnk"
  Delete "$SMPROGRAMS\遮一帧 0.3.lnk"
  DeleteRegKey HKCU "${KEY}"
  !include "${MANIFEST}"
  Delete "$INSTDIR\Uninstall.exe"
  SetOutPath "$TEMP"
  RMDir "$INSTDIR"
SectionEnd
