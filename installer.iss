; AquaFlow 安装脚本（Inno Setup 6）
; 编译命令：& "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" installer.iss

#define AppName        "AquaFlow"
#define AppVersion     "2.0.0"
#define AppPublisher   "Personal"
#define AppExeName     "AquaFlow.exe"
#define AppId          "{{8E5B2C71-3F4D-4E9A-9F7B-AQUAFLOW-2026}}"

[Setup]
AppId={#AppId}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\{#AppExeName}
UninstallDisplayName={#AppName} {#AppVersion}
OutputDir=installer
OutputBaseFilename={#AppName}-Setup-{#AppVersion}
SetupIconFile=icon.ico
Compression=lzma2/ultra
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible

[Languages]
Name: "chs"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon";  Description: "创建桌面快捷方式"; GroupDescription: "附加任务："
Name: "startupicon";  Description: "开机自动启动";     GroupDescription: "附加任务："; Flags: unchecked

[Files]
Source: "dist\AquaFlow.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}";              Filename: "{app}\{#AppExeName}"
Name: "{group}\卸载 {#AppName}";          Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}";        Filename: "{app}\{#AppExeName}"; Tasks: desktopicon
Name: "{userstartup}\{#AppName}";        Filename: "{app}\{#AppExeName}"; Tasks: startupicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "立即启动 {#AppName}"; Flags: nowait postinstall skipifsilent
