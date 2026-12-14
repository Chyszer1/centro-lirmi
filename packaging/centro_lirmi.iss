; Inno Setup script for Centro Lirmi (per-user Windows install in %LOCALAPPDATA%\Centro Lirmi\app)
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{8D6B5E72-4F54-4B94-9C1E-2F4B3D8E9A10}
AppName=Centro Lirmi
AppVersion={#AppVersion}
AppPublisher=Centro Lirmi
AppPublisherURL=https://github.com/ChyszEr1/centro-lirmi
AppSupportURL=https://github.com/ChyszEr1/centro-lirmi/releases
DefaultDirName={localappdata}\Centro Lirmi\app
DisableDirPage=yes
DefaultGroupName=Centro Lirmi
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=CentroLirmi-Setup-v{#AppVersion}
SetupIconFile=..\assets\centro_lirmi.ico
UninstallDisplayIcon={app}\CentroLirmi.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el Escritorio"; GroupDescription: "Accesos directos:"

[Files]
Source: "..\dist\CentroLirmi\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
Name: "{localappdata}\Centro Lirmi\data"; Flags: uninsneveruninstall
Name: "{localappdata}\Centro Lirmi\Documentos Institucionales"; Flags: uninsneveruninstall
Name: "{localappdata}\Centro Lirmi\Documentos Institucionales\Plantillas"; Flags: uninsneveruninstall
Name: "{localappdata}\Centro Lirmi\Documentos Institucionales\Recursos\PIE"; Flags: uninsneveruninstall
Name: "{localappdata}\Centro Lirmi\Documentos Institucionales\Exportaciones\Sintesis"; Flags: uninsneveruninstall
Name: "{localappdata}\Centro Lirmi\Documentos Institucionales\Exportaciones\Monitoreos"; Flags: uninsneveruninstall

[Icons]
Name: "{group}\Centro Lirmi"; Filename: "{app}\CentroLirmi.exe"; IconFilename: "{app}\CentroLirmi.exe"
Name: "{group}\Documentos Institucionales"; Filename: "{localappdata}\Centro Lirmi\Documentos Institucionales"
Name: "{autodesktop}\Centro Lirmi"; Filename: "{app}\CentroLirmi.exe"; IconFilename: "{app}\CentroLirmi.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\CentroLirmi.exe"; Description: "Abrir Centro Lirmi"; Flags: nowait postinstall skipifsilent
