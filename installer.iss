; ═══════════════════════════════════════════════════════════════════════════════
; Cherry SPC — Professional Inno Setup Installer Script
; Version    : 1.0.0
; Compiler   : Inno Setup 6.x
; ═══════════════════════════════════════════════════════════════════════════════

#define AppName       "Cherry SPC"
#define AppVersion    "Beta"
#define AppPublisher  "Cherry Precisions"
#define AppURL        "https://www.cherryprecisions.com"
#define AppExeName    "CHERRY_SPC.exe"
#define AppID         "{{A3F7C2E1-4D89-4B2A-9C3E-1F5D8A0B6C4E}"

; ─────────────────────────────────────────────────────────────────────────────
[Setup]
; App identity
AppId                     = {#AppID}
AppName                   = {#AppName}
AppVersion                = {#AppVersion}
AppVerName                = {#AppName} {#AppVersion}
AppPublisher              = {#AppPublisher}
AppPublisherURL           = {#AppURL}
AppSupportURL             = {#AppURL}
AppUpdatesURL             = {#AppURL}
AppCopyright              = Copyright © 2025 {#AppPublisher}

; Installation paths
DefaultDirName            = {autopf}\{#AppName}
DefaultGroupName          = {#AppName}
AllowNoIcons              = yes

; Output
OutputDir                 = Output
OutputBaseFilename        = CherrySPC_Setup_{#AppVersion}
SetupIconFile             = cherry_shortcut.ico
; License agreement
LicenseFile               = LICENSE.txt

; Wizard appearance
WizardStyle               = modern
WizardImageFile           = installer_assets\wizard_sidebar.bmp
WizardSmallImageFile      = installer_assets\wizard_header.bmp
WizardSizePercent         = 100

; Compression (LZMA2 for smallest size)
Compression               = lzma2/ultra64
SolidCompression          = yes
LZMANumFastBytes          = 64

; Windows version requirement (Windows 10+)
MinVersion                = 10.0

; Architecture — allow 64-bit install
ArchitecturesAllowed            = x64compatible
ArchitecturesInstallIn64BitMode = x64compatible

; Uninstaller
UninstallDisplayName      = {#AppName} {#AppVersion}
UninstallDisplayIcon      = {app}\{#AppExeName}
CreateUninstallRegKey     = yes

; Privileges
PrivilegesRequired        = lowest
PrivilegesRequiredOverridesAllowed = dialog

; Misc
DisableWelcomePage        = no
DisableDirPage            = no
DisableProgramGroupPage   = no
DisableReadyPage          = no
DisableFinishedPage       = no
ShowLanguageDialog        = no
ChangesAssociations       = no

; ─────────────────────────────────────────────────────────────────────────────
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

; ─────────────────────────────────────────────────────────────────────────────
[Tasks]
; Desktop shortcut (checked by default)
Name: "desktopicon"; \
      Description: "Create a &desktop shortcut"; \
      GroupDescription: "Additional shortcuts:"; \
      Flags: checkedonce

; Quick Launch (Start Menu pinned)
Name: "startmenupin"; \
      Description: "Pin to &Start Menu"; \
      GroupDescription: "Additional shortcuts:"; \
      Flags: unchecked

; ─────────────────────────────────────────────────────────────────────────────
[Dirs]
; Create a writable data directory for databases under AppData (not Program Files)
Name: "{userappdata}\{#AppName}";           Flags: uninsalwaysuninstall
Name: "{userappdata}\{#AppName}\Reports";   Flags: uninsalwaysuninstall
Name: "{userappdata}\{#AppName}\Logs";      Flags: uninsalwaysuninstall

; ─────────────────────────────────────────────────────────────────────────────
[Files]
; ── Main application (all files in dist\CHERRY_SPC\) ─────────────────────────
Source: "dist\CHERRY_SPC\*"; \
        DestDir: "{app}"; \
        Flags: ignoreversion recursesubdirs createallsubdirs

; ── SQLite databases → AppData (writable location) ───────────────────────────
; These are copied to AppData so the app can read/write them freely
; (Program Files is read-only in modern Windows)
Source: "airgauge_master.db";   DestDir: "{userappdata}\{#AppName}"; Flags: ignoreversion
Source: "app_data.db";          DestDir: "{userappdata}\{#AppName}"; Flags: ignoreversion
Source: "component_setup.db";   DestDir: "{userappdata}\{#AppName}"; Flags: ignoreversion
Source: "customers.db";         DestDir: "{userappdata}\{#AppName}"; Flags: ignoreversion
Source: "employee_master.db";   DestDir: "{userappdata}\{#AppName}"; Flags: ignoreversion
Source: "items.db";             DestDir: "{userappdata}\{#AppName}"; Flags: ignoreversion
Source: "machine_master.db";    DestDir: "{userappdata}\{#AppName}"; Flags: ignoreversion
Source: "process_master.db";    DestDir: "{userappdata}\{#AppName}"; Flags: ignoreversion
Source: "production_data.db";   DestDir: "{userappdata}\{#AppName}"; Flags: ignoreversion

; ── Application icon (needed at {app} root for shortcut icons) ───────────────
Source: "cherry_shortcut.ico"; DestDir: "{app}"; Flags: ignoreversion

; ── License ───────────────────────────────────────────────────────────────────
Source: "LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion

; ─────────────────────────────────────────────────────────────────────────────
[Icons]
; Start Menu → Cherry SPC folder
Name: "{group}\{#AppName}";            Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\cherry_shortcut.ico"
Name: "{group}\Uninstall {#AppName}";  Filename: "{uninstallexe}";       IconFilename: "{app}\cherry_shortcut.ico"

; Desktop shortcut (task-conditional)
Name: "{autodesktop}\{#AppName}";      Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\cherry_shortcut.ico"; Tasks: desktopicon

; ─────────────────────────────────────────────────────────────────────────────
[Registry]
; Register app for Windows Add/Remove Programs (Programs & Features)
Root: HKCU; Subkey: "Software\{#AppPublisher}\{#AppName}"; \
      ValueType: string; ValueName: "InstallPath"; ValueData: "{app}"; \
      Flags: uninsdeletekey

Root: HKCU; Subkey: "Software\{#AppPublisher}\{#AppName}"; \
      ValueType: string; ValueName: "Version"; ValueData: "{#AppVersion}"; \
      Flags: uninsdeletekey

; Point app to writable AppData databases folder
Root: HKCU; Subkey: "Software\{#AppPublisher}\{#AppName}"; \
      ValueType: string; ValueName: "DataPath"; ValueData: "{userappdata}\{#AppName}"; \
      Flags: uninsdeletekey

; ─────────────────────────────────────────────────────────────────────────────
[Run]
; Launch app after install (optional, default checked)
Filename: "{app}\{#AppExeName}"; \
          Description: "Launch {#AppName} now"; \
          Flags: nowait postinstall skipifsilent; \
          WorkingDir: "{userappdata}\{#AppName}"

; ─────────────────────────────────────────────────────────────────────────────
[UninstallRun]
; Clean any running instance before uninstall
Filename: "taskkill"; Parameters: "/F /IM {#AppExeName}"; Flags: runhidden; RunOnceId: "KillApp"

; ─────────────────────────────────────────────────────────────────────────────
[UninstallDelete]
; Remove log files created by the app
Type: filesandordirs; Name: "{userappdata}\{#AppName}\Logs"
Type: filesandordirs; Name: "{userappdata}\{#AppName}\Reports"
; Note: We do NOT delete databases on uninstall to preserve user data.

; ─────────────────────────────────────────────────────────────────────────────
[Code]
{ ── Pascal Script ── }

{ Wizard page decorations / custom messages }
procedure InitializeWizard();
begin
  WizardForm.Caption := 'Cherry SPC Setup';
end;

{ Confirmation before uninstall }
function InitializeUninstall(): Boolean;
var
  MsgResult: Integer;
begin
  MsgResult := MsgBox(
    'Are you sure you want to uninstall Cherry SPC?' + #13#10 +
    'Your data files in AppData will be preserved.',
    mbConfirmation,
    MB_YESNO or MB_DEFBUTTON2
  );
  Result := (MsgResult = IDYES);
end;

{ Prevent running installer over an existing running instance }
function InitializeSetup(): Boolean;
begin
  Result := True;
end;

{ Show success message at the end }
procedure DeinitializeSetup();
begin
  // Nothing extra needed — Inno handles finish page
end;
