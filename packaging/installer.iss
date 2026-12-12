; Instalador Windows (Inno Setup 6): ISCC /DAppVersion=1.0.0 packaging\installer.iss
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{9E3A61C2-4B7D-4F0A-8C25-6D1E2B7F4A90}
AppName=Mega Log
AppVersion={#AppVersion}
AppPublisher=Mega
DefaultDirName={autopf}\Mega Log
DefaultGroupName=Mega Log
OutputDir=..\dist
OutputBaseFilename=MegaLog-Setup-{#AppVersion}
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\MegaLog.exe
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
; instala "só para mim" sem pedir administrador (permite atualizar sozinho sem UAC);
; o atualizador usa /ALLUSERS quando o app já estava em Arquivos de Programas
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=commandline dialog
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\MegaLog\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Mega Log"; Filename: "{app}\MegaLog.exe"
Name: "{autodesktop}\Mega Log"; Filename: "{app}\MegaLog.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\MegaLog.exe"; Description: "{cm:LaunchProgram,Mega Log}"; Flags: nowait postinstall skipifsilent
