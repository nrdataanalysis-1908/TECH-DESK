#define AppName "TECH-DESK"
#define AppVersion "0.1.1"
#define AppPublisher "NR TECH"
#define AppExeName "TECH-DESK.exe"
#define DashboardExeName "TECH-DESK-Dashboard.exe"

[Setup]
AppId={{B9E8A6F1-7A42-4D5D-9A4B-8E6F2C1D0A71}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\NR TECH\TECH-DESK
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=..\..\dist\installer
OutputBaseFilename=TECH-DESK-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
UninstallDisplayIcon={app}\{#AppExeName}

[Files]
Source: "..\..\dist\{#AppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\dist\{#DashboardExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\TECH-DESK"; Filename: "{app}\{#AppExeName}"
Name: "{autoprograms}\TECH-DESK Dashboard"; Filename: "{app}\{#DashboardExeName}"
Name: "{autodesktop}\TECH-DESK"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch TECH-DESK"; Flags: postinstall nowait skipifsilent
