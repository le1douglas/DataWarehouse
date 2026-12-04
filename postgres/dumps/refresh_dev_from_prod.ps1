# dev refresh: dev's database becomes a copy of prod's. a convenience for dev, not a backup of prod
# - writes a prod dump into this folder, then drops dev's database and recreates it from the dump
# - dropping disconnects everyone on dev's database, such as Excel and VS Code SQL tabs
# both stacks must be up. from the repo root:
#   powershell -ExecutionPolicy Bypass -File postgres\dumps\refresh_dev_from_prod.ps1
# or, to restore a dump that is already here, without writing a new one:
#   powershell -ExecutionPolicy Bypass -File postgres\dumps\refresh_dev_from_prod.ps1 -DumpFile DataWarehouse_prod_<time>.dump
# the dumps are ignored by git. prod mounts this folder read-write, dev read only

param(
    # the file name of an existing dump in this folder. empty: write a new one from prod first
    [string]$DumpFile = ""
)

# powershell 5.1 does not stop on a failed native command, so every docker call is checked
function Assert-Ok([string]$step) {
    if ($LASTEXITCODE -ne 0) { throw "$step failed (exit code $LASTEXITCODE). dev was left as it is, unless the step was the restore" }
}

# prod's keeps its capitals until the next release rebuilds it (docs/REMINDERS.md)
$prodDatabase = "DataWarehouse"
$devDatabase = "data_warehouse"
$prod = @("compose", "-f", "docker/compose.yaml", "-f", "docker/compose.prod.yaml", "--env-file", "docker/.env.prod")
$dev = @("compose", "-f", "docker/compose.yaml", "-f", "docker/compose.dev.yaml")

# the paths below are from the repo root
Push-Location (Resolve-Path "$PSScriptRoot\..\..")
try {
    if ($DumpFile -eq "") {
        # named with windows' local time
        $DumpFile = "DataWarehouse_prod_$(Get-Date -Format yyyy-MM-dd_HHmmss).dump"
        Write-Host "writing the prod dump $DumpFile"
        & docker @prod exec -T postgres pg_dump -U postgres -d $prodDatabase -Fc -f "/dumps/$DumpFile"
        Assert-Ok "the prod dump"
    }
    elseif (-not (Test-Path "postgres\dumps\$DumpFile")) {
        throw "no dump postgres\dumps\$DumpFile"
    }

    # - WITH (FORCE) disconnects every session in the same statement as the drop, so none can come back in between
    # - through stdin, one statement at a time: psql -c would run both in one transaction, which they refuse
    # - created empty from template0, not by pg_restore --create, which would name it as prod's
    Write-Host "dropping dev's database $devDatabase, disconnecting everyone on it"
    "DROP DATABASE IF EXISTS $devDatabase WITH (FORCE); CREATE DATABASE $devDatabase TEMPLATE template0;" | & docker @dev exec -T postgres psql -U postgres -d postgres -v ON_ERROR_STOP=1 -q
    Assert-Ok "the drop and create of dev's database"

    Write-Host "restoring $DumpFile into dev"
    & docker @dev exec -T postgres pg_restore -U postgres -d $devDatabase --exit-on-error "/dumps/$DumpFile"
    Assert-Ok "the restore into dev (dev's database may be missing or incomplete: run the script again)"

    Write-Host "rows in dev's dw_bronze.brnz_journal_entries:"
    "SELECT count(*) FROM dw_bronze.brnz_journal_entries;" | & docker @dev exec -T postgres psql -U postgres -d $devDatabase -tA
    Assert-Ok "the check of dev"
    Write-Host "dev refresh done. dev now holds prod's data as of $DumpFile"
}
finally {
    Pop-Location
}
