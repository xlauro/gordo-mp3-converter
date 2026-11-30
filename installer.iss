[Setup]
AppId={{8D6E4A7B-5C31-4B8F-9E2D-1F7A3C9B6E42}
AppName=Converter MP3
AppVersion=1.0.0
AppPublisher=Converter MP3
DefaultDirName={autopf}\Converter MP3
DefaultGroupName=Converter MP3
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableWelcomePage=yes
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=no
OutputDir=Output
OutputBaseFilename=Instalador-Converter-MP3
SetupIconFile=app\icone.ico
UninstallDisplayName=Converter MP3
UninstallDisplayIcon={app}\Converter MP3.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Files]
Source: "dist\Converter MP3\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autodesktop}\Converter MP3"; Filename: "{app}\Converter MP3.exe"
Name: "{group}\Converter MP3"; Filename: "{app}\Converter MP3.exe"
Name: "{group}\Desinstalar Converter MP3"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\Converter MP3.exe"; Description: "Abrir agora"; Flags: nowait postinstall skipifsilent
