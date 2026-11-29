; Inno Setup script for the Cut-Macker Windows installer.
;
; Built by packaging/build_windows.ps1, which runs PyInstaller first and then:
;   iscc /DAppVersion=0.13.2 packaging\windows-installer.iss
;
; Output: release\Cut-Macker-<version>-Windows-x64-Setup.exe

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

#define AppName "Cut-Macker"
#define AppPublisher "Cut-Macker"
#define AppExeName "Cut-Macker.exe"
#define SourceDir "..\build\dist\Cut-Macker"

[Setup]
AppId={{8F3A2C1E-5B7D-4C9A-9E21-7D4F0B6A2C31}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
VersionInfoCompany={#AppPublisher}
VersionInfoDescription={#AppName} installer
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
OutputDir=..\release
OutputBaseFilename=Cut-Macker-{#AppVersion}-Windows-x64-Setup
SetupIconFile=..\build\Cut-Macker.ico
UninstallDisplayIcon={app}\{#AppExeName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog

; ChineseSimplified.isl is an unofficial translation that only some Inno Setup
; installations ship, so build_windows.ps1 passes /DHasChinese when it exists.
[Languages]
#ifdef HasChinese
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
#endif
Name: "english"; MessagesFile: "compiler:Default.isl" 

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
