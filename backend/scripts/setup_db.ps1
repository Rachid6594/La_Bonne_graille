# Crée le rôle, la base et les extensions décrits par DB_* dans backend/.env.
# Demande le mot de passe du superutilisateur PostgreSQL (postgres par défaut).
#   .\backend\scripts\setup_db.ps1 [-SuperUser postgres] [-Psql "C:\Program Files\PostgreSQL\18\bin\psql.exe"]
param(
    [string]$SuperUser = 'postgres',
    [string]$Psql = 'psql'
)
$ErrorActionPreference = 'Stop'

$envFile = Join-Path $PSScriptRoot '..\.env'
if (-not (Test-Path $envFile)) { throw "Fichier absent : $envFile" }

function Get-EnvValue([string]$Name) {
    $line = Get-Content $envFile | Where-Object { $_ -match "^\s*$Name\s*=" } | Select-Object -First 1
    if (-not $line) { return $null }
    return ($line -split '=', 2)[1].Trim()
}

$dbUser = Get-EnvValue 'DB_USER'
$dbPassword = Get-EnvValue 'DB_PASSWORD'
$dbName = Get-EnvValue 'DB_NAME'
$dbHost = Get-EnvValue 'DB_HOST'
$dbPort = Get-EnvValue 'DB_PORT'

if (-not $dbUser -or -not $dbPassword -or -not $dbName) {
    throw "DB_USER, DB_PASSWORD et DB_NAME sont obligatoires dans $envFile"
}
if (-not $dbHost) { $dbHost = 'localhost' }
if (-not $dbPort) { $dbPort = '5432' }

& $Psql -h $dbHost -p $dbPort -U $SuperUser -d postgres `
    -v "db_user=$dbUser" -v "db_password=$dbPassword" -v "db_name=$dbName" `
    -f (Join-Path $PSScriptRoot 'setup_db.sql')
if ($LASTEXITCODE -ne 0) { throw "psql a échoué (code $LASTEXITCODE)" }
