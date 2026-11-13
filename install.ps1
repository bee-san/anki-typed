# Copies the Anki add-on into place. Run it again after a change.
# The add-on's user_files, which holds the log, is left as it is.
param(
  [string]$Anki = "$env:APPDATA\Anki2\addons21"
)
$ErrorActionPreference = "Stop"

robocopy "$PSScriptRoot\anki\typed" "$Anki\typed" /E /XD __pycache__ user_files /NFL /NDL /NJH /NJS | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Couldn't copy the Anki add-on to $Anki (robocopy $LASTEXITCODE)." }
$global:LASTEXITCODE = 0

Write-Output "Installed. Restart Anki."
