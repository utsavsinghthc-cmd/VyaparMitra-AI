Unicode True
Name "VyaparMitra AI"
OutFile "VyaparMitra-AI-Setup.exe"
Icon "icon.ico"
InstallDir "$LOCALAPPDATA\Programs\VyaparMitra AI"
RequestExecutionLevel user
SetCompressor zlib
VIProductVersion 2.0.0.0
VIAddVersionKey "ProductName" "VyaparMitra AI"
VIAddVersionKey "CompanyName" "Utsav Singh"
VIAddVersionKey "FileDescription" "VyaparMitra AI Setup"
VIAddVersionKey "FileVersion" "2.0.0"
VIAddVersionKey "LegalCopyright" "Utsav Singh"
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
Section
SetOutPath "$INSTDIR"
File /r "win\*.*"
WriteUninstaller "$INSTDIR\Uninstall.exe"
CreateShortcut "$DESKTOP\VyaparMitra AI.lnk" "$INSTDIR\VyaparMitra AI.exe" "" "$INSTDIR\resources\app\icon.ico"
CreateShortcut "$SMPROGRAMS\VyaparMitra AI.lnk" "$INSTDIR\VyaparMitra AI.exe" "" "$INSTDIR\resources\app\icon.ico"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\VyaparMitraAI" "DisplayName" "VyaparMitra AI"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\VyaparMitraAI" "UninstallString" '"$INSTDIR\Uninstall.exe"'
Exec '"$INSTDIR\VyaparMitra AI.exe"'
SectionEnd
Section Uninstall
Delete "$DESKTOP\VyaparMitra AI.lnk"
Delete "$SMPROGRAMS\VyaparMitra AI.lnk"
DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\VyaparMitraAI"
RMDir /r "$INSTDIR"
SectionEnd
