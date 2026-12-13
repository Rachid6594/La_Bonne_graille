# Crée le rôle, la base et les extensions décrits par DATABASE_URL dans backend/.env.
# Demande le mot de passe du superutilisateur PostgreSQL (postgres par défaut).
#   .\backend\scripts\setup_db.ps1 [-SuperUser postgres] [-Psql "C:\Program Files\PostgreSQL\17\bin\psql.exe"]
param(
    [string]$SuperUser = 'postgres',
    [string]$Psql = 'psql'
)
$ErrorActionPreference = 'Stop'

$envFile = Join-Path $PSScriptRoot '..\.env'
$line = Get-Content $envFile | Where-Object { $_ -match '^\s*DATABASE_URL\s*=' } | Select-Object -First 1
if (-not $line) { throw "DATABASE_URL absente de $envFile" }
$url = [Uri](($line -split '=', 2)[1].Trim())
$userInfo = $url.UserInfo -split ':', 2
$dbUser = [Uri]::UnescapeDataString($userInfo[0])
$dbPassword = [Uri]::UnescapeDataString($userInfo[1])
$dbName = $url.AbsolutePath.TrimStart('/')
$port = if ($url.Port -gt 0) { $url.Port } else { 5432 }

& $Psql -h $url.Host -p $port -U $SuperUser -d postgres `
    -v "db_user=$dbUser" -v "db_password=$dbPassword" -v "db_name=$dbName" `
    -f (Join-Path $PSScriptRoot 'setup_db.sql')
if ($LASTEXITCODE -ne 0) { throw "psql a échoué (code $LASTEXITCODE)" }
