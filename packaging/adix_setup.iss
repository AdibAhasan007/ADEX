; Script generated for Inno Setup 6
; ADIX - Personal AI System for Windows (Adib Ahasan Chowdhury)
#define MyAppName "ADIX"
#define MyAppVersion "0.3.0"
#define MyAppPublisher "Adib Ahasan Chowdhury"
#define MyAppURL "https://adibahasanchowdhury.vercel.app/"
#define MyAppExeName "Start-ADIX.cmd"

[Setup]
; NOTE: The value of AppId uniquely identifies this application. Do not use the same AppId value in installers for other applications.
AppId={{8B19C340-975B-4C3D-88FE-953B75AD101F}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
; Lowest privileges required installs cleanly without requiring administrative rights
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=ADIX-Setup-{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
DisableProgramGroupPage=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "localai"; Description: "Configure recommended local AI (Ollama + compatible model)"; GroupDescription: "ADIX components:"; Flags: unchecked

[Files]
; Both installer and ZIP use the same reviewed source payload. Never transplant a developer venv.
Source: "..\dist\ADIX-v{#MyAppVersion}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}\{#MyAppName} Assistant"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{autoprograms}\{#MyAppName}\{#MyAppName} Native Host"; Filename: "{app}\adix-desktop.exe"; WorkingDir: "{app}"; Check: NativeHostExists
Name: "{autoprograms}\{#MyAppName}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName} Assistant"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{autodesktop}\{#MyAppName} Native Host"; Filename: "{app}\adix-desktop.exe"; WorkingDir: "{app}"; Tasks: desktopicon; Check: NativeHostExists

[Run]
; The core runtime is required for the installed desktop host and does not install
; Ollama or a model unless the optional local-AI task is selected.
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\scripts\adix-bootstrapper.ps1"" -Install"; Description: "Install the private ADIX runtime and pinned backend dependencies"; Flags: postinstall
; Hardware-aware local AI setup. This action downloads only the pinned runtime/model
; selected by the user's task choice and refuses unsafe hardware recommendations.
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\scripts\adix-bootstrapper.ps1"" -Install -LocalAI -InstallModel"; Description: "Detect hardware and configure recommended local AI"; Flags: postinstall skipifsilent; Check: LocalAiTaskSelected
; Explicit opt-in only: setup downloads packages and requires preinstalled Python/Node.
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\scripts\setup.ps1"""; Description: "Restore dependencies (requires Python 3.12+, Node.js 22.12+ and internet downloads)"; Flags: postinstall skipifsilent unchecked
Filename: "{app}\INSTALL.md"; Description: "View setup and launch instructions"; Flags: shellexec postinstall skipifsilent

[Code]
function NativeHostExists(): Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\adix-desktop.exe'));
end;

function LocalAiTaskSelected(): Boolean;
begin
  Result := WizardIsTaskSelected('localai');
end;
