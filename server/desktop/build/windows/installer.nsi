; The installer for the venue's Windows computer. Built by ../../build.sh:
;   makensis -DVERSION=1.0.0 -DEXE=..\..\bin\rcvenue.exe -DOUT=..\..\bin\RC-Venue-Setup-1.0.0.exe installer.nsi
;
; It installs for the whole computer (asks for administrator once), because
; it also opens the Windows firewall for the app: cars, P4s and arches reach
; the server over the venue WiFi, and without the rule Windows drops them.
; The venue's data (%AppData%\rc-control) is never touched, not on uninstall
; either.
Unicode true
ManifestDPIAware true
RequestExecutionLevel admin
SetCompressor /SOLID lzma

!define NAME "RC 场馆管理"
!define DIRNAME "RC Venue"
!define EXENAME "rcvenue.exe"
!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\RCVenue"
!define FWRULE "RC Venue"

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "x64.nsh"

Name "${NAME}"
OutFile "${OUT}"
InstallDir "$PROGRAMFILES64\${DIRNAME}"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${NAME}"
VIAddVersionKey "FileDescription" "${NAME} 安装程序"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" ""

!define MUI_ICON "..\icon.ico"
!define MUI_UNICON "..\icon.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\${EXENAME}"
!define MUI_FINISHPAGE_RUN_TEXT "现在打开 ${NAME}"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"

Function .onInit
    ${IfNot} ${RunningX64}
        MessageBox MB_OK|MB_ICONSTOP "${NAME} 需要 64 位的 Windows 10 或 11。" /SD IDOK
        Abort
    ${EndIf}
    SetRegView 64
    SetShellVarContext all
FunctionEnd

Function un.onInit
    SetRegView 64
    SetShellVarContext all
FunctionEnd

; Stops the running app, so its file can be replaced. The database is
; SQLite with a write-ahead log: nothing already recorded is lost.
!macro StopApp
    nsExec::Exec 'taskkill /F /IM ${EXENAME}'
    Pop $0
    Sleep 800
!macroend

Section
    ; the window is drawn by Microsoft Edge WebView2: part of Windows 11,
    ; and of any Windows 10 that has had its updates
    ReadRegStr $0 HKLM "SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" "pv"
    ${If} $0 == ""
        ReadRegStr $0 HKCU "Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" "pv"
    ${EndIf}
    ${If} $0 == ""
        MessageBox MB_OK|MB_ICONEXCLAMATION "这台电脑没有 Microsoft Edge WebView2 运行时，${NAME} 的窗口会打不开。$\r$\n$\r$\n安装完成后，请联网从微软官网安装「WebView2 Runtime」（Evergreen 版），或先给 Windows 装完更新。" /SD IDOK
    ${EndIf}

    !insertmacro StopApp
    SetOutPath "$INSTDIR"
    File "/oname=${EXENAME}" "${EXE}"
    WriteUninstaller "$INSTDIR\uninstall.exe"

    CreateShortcut "$SMPROGRAMS\${NAME}.lnk" "$INSTDIR\${EXENAME}"
    CreateShortcut "$DESKTOP\${NAME}.lnk" "$INSTDIR\${EXENAME}"

    ; let the venue's devices in, on whatever kind of network Windows thinks this is
    nsExec::Exec 'netsh advfirewall firewall delete rule name="${FWRULE}"'
    Pop $0
    nsExec::Exec 'netsh advfirewall firewall add rule name="${FWRULE}" dir=in action=allow program="$INSTDIR\${EXENAME}" enable=yes profile=any'
    Pop $0
    ${If} $0 != 0
        DetailPrint "没有加上防火墙规则（$0）：第一次打开时，请在 Windows 的提示里选「允许访问」。"
    ${EndIf}

    WriteRegStr HKLM "${UNKEY}" "DisplayName" "${NAME}"
    WriteRegStr HKLM "${UNKEY}" "DisplayVersion" "${VERSION}"
    WriteRegStr HKLM "${UNKEY}" "DisplayIcon" "$INSTDIR\${EXENAME}"
    WriteRegStr HKLM "${UNKEY}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKLM "${UNKEY}" "UninstallString" '"$INSTDIR\uninstall.exe"'
    WriteRegDWORD HKLM "${UNKEY}" "NoModify" 1
    WriteRegDWORD HKLM "${UNKEY}" "NoRepair" 1
SectionEnd

Section "uninstall"
    !insertmacro StopApp
    nsExec::Exec 'netsh advfirewall firewall delete rule name="${FWRULE}"'
    Pop $0
    Delete "$SMPROGRAMS\${NAME}.lnk"
    Delete "$DESKTOP\${NAME}.lnk"
    ; "start with Windows", if it was turned on from the tray menu
    DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "rc-venue"
    Delete "$INSTDIR\${EXENAME}"
    Delete "$INSTDIR\uninstall.exe"
    RMDir "$INSTDIR"
    DeleteRegKey HKLM "${UNKEY}"
SectionEnd
