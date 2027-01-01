!include "MUI2.nsh"

!ifndef PROJECT_ROOT
  !error "PROJECT_ROOT must be supplied"
!endif
!ifndef INSTALLER_OUTPUT
  !error "INSTALLER_OUTPUT must be supplied"
!endif

Name "ScrapeForge"
OutFile "${INSTALLER_OUTPUT}\ScrapeForge-Setup.exe"
InstallDir "$LOCALAPPDATA\ScrapeForge"
InstallDirRegKey HKCU "Software\ScrapeForge" "InstallDir"
RequestExecutionLevel user

!define MUI_ABORTWARNING
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section "ScrapeForge"
  SetOutPath "$INSTDIR"
  File /r "${PROJECT_ROOT}\dist\ScrapeForge\*.*"

  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\ScrapeForge" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ScrapeForge" "DisplayName" "ScrapeForge"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ScrapeForge" "Publisher" "ScrapeForge Team"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ScrapeForge" "UninstallString" "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ScrapeForge" "DisplayIcon" "$INSTDIR\ScrapeForge.exe"
  CreateDirectory "$SMPROGRAMS\ScrapeForge"
  CreateShortCut "$SMPROGRAMS\ScrapeForge\ScrapeForge.lnk" "$INSTDIR\ScrapeForge.exe"
  CreateShortCut "$DESKTOP\ScrapeForge.lnk" "$INSTDIR\ScrapeForge.exe"
SectionEnd

Section "Uninstall"
  Delete "$DESKTOP\ScrapeForge.lnk"
  Delete "$SMPROGRAMS\ScrapeForge\ScrapeForge.lnk"
  RMDir "$SMPROGRAMS\ScrapeForge"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ScrapeForge"
  DeleteRegKey HKCU "Software\ScrapeForge"
SectionEnd
