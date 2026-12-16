; Inno Setup script for مِحراب | Mihrab
; Build the app first:  powershell -File build.ps1
; Then compile:         iscc installer\mihrab.iss
;
; Per-user install (no admin prompt) into %LOCALAPPDATA%\Programs\Mihrab.
; User data in %APPDATA%\Mihrab is never touched by install/uninstall.

#define AppName "Mihrab"
#define AppNameAr "مِحراب"
#define AppVersion "1.1.0"
#define AppPublisher "Mihrab"
#define AppExe "Mihrab.exe"
#define AppId "{{6F1A8E52-2C0B-4C63-9E31-8D7B4E9D2A11}"

[Setup]
AppId={#AppId}
AppName={#AppNameAr} | {#AppName}
AppVersion={#AppVersion}
AppVerName={#AppNameAr} {#AppVersion}
AppPublisher={#AppPublisher}
VersionInfoVersion={#AppVersion}
VersionInfoDescription={#AppNameAr} installer
VersionInfoProductName={#AppNameAr} | {#AppName}
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppNameAr}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\release
OutputBaseFilename=Mihrab-Setup-{#AppVersion}
SetupIconFile=..\app\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppNameAr} | {#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
ChangesAssociations=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
; Signed builds: set SIGNTOOL / certificate via build.ps1 or CI, not here.
SignedUninstaller=no
UsePreviousAppDir=yes
AllowNoIcons=yes
; The running app holds this mutex so manual installs can ask to close it.
AppMutex=Mihrab.App.SingleInstance

[Languages]
; Bundled with the repository so the installer builds identically on any
; Inno Setup 6.x installation.
Name: "arabic"; MessagesFile: "Arabic.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "startup"; Description: "تشغيل مِحراب مع بدء ويندوز / Start Mihrab with Windows"; Flags: unchecked

[Files]
Source: "..\dist\Mihrab\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#AppNameAr}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"
Name: "{group}\{cm:UninstallProgram,{#AppNameAr}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppNameAr}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
; Interactive install: launch from the final wizard page.
Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,{#AppNameAr}}"; Flags: nowait postinstall skipifsilent
; Silent update (the in-app updater quits Mihrab first): reopen it afterwards.
Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Flags: nowait; Check: WizardSilent

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Mihrab"; ValueData: """{app}\{#AppExe}"" --minimized"; Flags: uninsdeletevalue; Tasks: startup

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
