; ─────────────────────────────────────────────────────────────
; maruko 的幻听 · 安装包脚本（NSIS 3.10）
; 产出：dist\maruko幻听-安装包.exe
; 特性：路径可选（默认免管理员）/ 桌面+开始菜单快捷方式 / 卸载器 /
;       控制面板卸载入口 / 可选开机自启 / 完成后可立即运行
; ─────────────────────────────────────────────────────────────
!define APP_NAME      "maruko 的幻听"
!define APP_EXE       "语音挂件.exe"
!define APP_VERSION   "2.6.2"
!define APP_PUBLISHER "maruko"

Unicode True
Name "${APP_NAME}"
OutFile "dist\maruko-voice-setup.exe"
InstallDir "$LOCALAPPDATA\Programs\maruko幻听"     ; 默认免管理员，用户可改
RequestExecutionLevel user                          ; 不需要管理员权限
ShowInstDetails show
ShowUnInstDetails show
SetCompressor /SOLID lzma

!include "MUI2.nsh"

!define MUI_ICON   "assets\orb.ico"
!define MUI_UNICON "assets\orb.ico"
!define MUI_ABORTWARNING

; 安装页
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
; 完成页：运行 + 开机自启 两个勾选项
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "立即运行 ${APP_NAME}"
!define MUI_FINISHPAGE_SHOWREADME ""
!define MUI_FINISHPAGE_SHOWREADME_NOTCHECKED
!insertmacro MUI_PAGE_FINISH

; 卸载页
!insertmacro MUI_UNPAGE_WELCOME
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH

!insertmacro MUI_LANGUAGE "SimpChinese"

; ── 安装 ────────────────────────────────────────────────────
Section "主程序（必需）" SEC_MAIN
  SectionIn RO
  SetOutPath "$INSTDIR"
  File "dist\${APP_EXE}"

  ; 快捷方式
  CreateDirectory "$SMPROGRAMS\${APP_NAME}"
  CreateShortcut  "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}"
  CreateShortcut  "$SMPROGRAMS\${APP_NAME}\卸载.lnk"        "$INSTDIR\Uninstall.exe"
  CreateShortcut  "$DESKTOP\${APP_NAME}.lnk"                "$INSTDIR\${APP_EXE}"

  ; 控制面板「程序和功能」入口
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\maruko幻听" \
      "DisplayName" "${APP_NAME}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\maruko幻听" \
      "DisplayIcon" "$INSTDIR\${APP_EXE}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\maruko幻听" \
      "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\maruko幻听" \
      "Publisher" "${APP_PUBLISHER}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\maruko幻听" \
      "UninstallString" "$INSTDIR\Uninstall.exe"

  ; 卸载器
  WriteUninstaller "$INSTDIR\Uninstall.exe"
SectionEnd

Section "开机自启（可选）" SEC_AUTOSTART
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Run" \
      "VoiceOrb" "$\"$INSTDIR\${APP_EXE}$\""
SectionEnd

; 组件页说明
!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_MAIN} "安装 ${APP_NAME} 主程序与快捷方式（约 365MB，模型已内置，无需联网）"
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_AUTOSTART} "登录 Windows 后自动启动（也可稍后在软件托盘菜单中开关）"
!insertmacro MUI_FUNCTION_DESCRIPTION_END

; ── 卸载 ────────────────────────────────────────────────────
Section "Uninstall"
  ; 先关掉正在运行的实例
  ExecWait 'taskkill /F /IM ${APP_EXE}'

  Delete "$INSTDIR\${APP_EXE}"
  Delete "$INSTDIR\config.json"
  Delete "$INSTDIR\history.json"
  Delete "$INSTDIR\app.log"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir  "$INSTDIR"

  Delete "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME}\卸载.lnk"
  RMDir  "$SMPROGRAMS\${APP_NAME}"
  Delete "$DESKTOP\${APP_NAME}.lnk"

  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "VoiceOrb"
  DeleteRegKey   HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\maruko幻听"
SectionEnd
