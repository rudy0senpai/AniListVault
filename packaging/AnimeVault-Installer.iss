#define MyAppName "AnimeVault"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "AnimeVault"

[Setup]
AppId={{A27F7D89-59BF-47B8-A52A-C122B99F4E7B}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL=https://github.com/rudy0senpai/AniListVault
AppSupportURL=https://github.com/rudy0senpai/AniListVault/issues
DefaultDirName={localappdata}\Programs\AnimeVault
DefaultGroupName=AnimeVault
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
WizardStyle=modern
SetupIconFile=..\src\animevault\resources\media\app.ico
UninstallDisplayIcon={app}\AnimeVault.exe
OutputDir=..\dist
OutputBaseFilename=AnimeVault-Setup-1.0.0
Compression=lzma2
SolidCompression=yes
VersionInfoVersion=1.0.0.0
VersionInfoProductVersion=1.0.0
DisableProgramGroupPage=yes
SetupLogging=yes
Uninstallable=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a Desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "payload\AnimeVault.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\AnimeVault"; Filename: "{app}\AnimeVault.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\AnimeVault"; Filename: "{app}\AnimeVault.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\AnimeVault.exe"; Description: "Launch AnimeVault"; WorkingDir: "{app}"; Flags: postinstall nowait skipifsilent
