; Instal·lador de Windows (Inno Setup): per a l'usuari, sense permisos d'administrador.
; En desinstal·lar-lo, les dades es queden a %LOCALAPPDATA%\GestorSubstitucions\dades.
#ifndef Versio
  #define Versio "prova"
#endif

[Setup]
AppId={{6C1B7C1E-8C0B-4C58-9C38-2B0C5F0E7A11}
AppName=Gestor de Substitucions
AppVersion={#Versio}
DefaultDirName={autopf}\GestorSubstitucions
DisableProgramGroupPage=yes
; El crea gestor.py: si el programa està obert, demana que es tanqui abans de canviar-lo o de treure'l
AppMutex=GestorSubstitucions
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SourceDir=..
OutputDir=dist
OutputBaseFilename=GestorSubstitucions-windows
UninstallDisplayIcon={app}\GestorSubstitucions.exe
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "ca"; MessagesFile: "compiler:Languages\Catalan.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\GestorSubstitucions\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Gestor de Substitucions"; Filename: "{app}\GestorSubstitucions.exe"
Name: "{autoprograms}\{cm:UninstallProgram,Gestor de Substitucions}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Gestor de Substitucions"; Filename: "{app}\GestorSubstitucions.exe"

[Run]
Filename: "{app}\GestorSubstitucions.exe"; Description: "{cm:LaunchProgram,Gestor de Substitucions}"; Flags: nowait postinstall skipifsilent
