; Inno Setup script for the pAIper Windows installer.
; Built by desktop\build_installer.ps1 — run that instead of compiling this directly.

#ifndef StageDir
  #error StageDir must be defined (path to the staged app folder)
#endif
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{6C1F4C2A-9B7E-4C55-9D3A-2F8E6B1D7A41}
AppName=pAIper
AppVersion={#AppVersion}
AppVerName=pAIper {#AppVersion}
AppPublisher=pAIper
AppPublisherURL=https://paiper.streamlit.app/
DefaultDirName={localappdata}\Programs\pAIper
DefaultGroupName=pAIper
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
OutputDir={#OutputDir}
OutputBaseFilename=pAIper-Setup-{#AppVersion}
SetupIconFile={#StageDir}\paiper.ico
UninstallDisplayIcon={app}\paiper.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "{#StageDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\pAIper"; Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\launcher.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\paiper.ico"
Name: "{group}\Uninstall pAIper"; Filename: "{uninstallexe}"
Name: "{autodesktop}\pAIper"; Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\launcher.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\paiper.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\launcher.pyw"""; WorkingDir: "{app}"; Description: "Launch pAIper now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\launcher.pyw"" --stop --forget-keys"; WorkingDir: "{app}"; Flags: runhidden waituntilterminated; RunOnceId: "StopPaiper"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
