# the steps the dev and prod setups share. not run by itself: each setup loads it, then calls these functions with
# its own compose arguments, from the repo root

# powershell 5.1 does not stop on a failed native command, so every docker and git call is checked
function Assert-Ok([string]$step) {
    if ($LASTEXITCODE -ne 0) { throw "$step failed (exit code $LASTEXITCODE)" }
}

# Continue only inside this function: with Stop, powershell 5.1 turns a redirected stderr line of a native command
# into an error that ends the script
function Test-Docker {
    $ErrorActionPreference = 'Continue'
    & docker @args 2>&1 | Out-Null
    return $LASTEXITCODE -eq 0
}

function Assert-Ready([string]$envFile) {
    if (-not (Test-Path $envFile)) {
        throw "missing: ${envFile}. run: powershell -ExecutionPolicy Bypass -File docker\01_setup_env.ps1"
    }
    if (-not (Test-Docker version --format '{{.Server.Version}}')) {
        throw 'docker does not answer: open Docker Desktop and wait until the engine runs'
    }
}

function Start-Warehouse([string[]]$Compose) {
    # every service, in compose's order: postgres-init makes the airflow database and runs the ddl, then airflow-init
    # - --wait returns once each service is healthy or its one-shot exited 0, and fails when one does not
    Write-Host 'starting the warehouse, airflow and the web apps'
    & docker @Compose up -d --wait
    Assert-Ok 'docker compose up'
}

function Invoke-SetupBuild([string[]]$Compose) {
    # the scheduler runs dbt for the dags, so its connection is the one that counts
    Write-Host 'checking the dbt connection'
    & docker @Compose exec -T airflow-scheduler dbt debug
    Assert-Ok 'dbt debug'

    # the setup selector (data_build_tool/selectors.yml): silver and gold are created empty, or keep what they hold
    # - its own target, setup-build, so it never writes another role's folder
    # - it builds what a load builds: never during a load
    # - single quotes leave the variables to bash, in the container
    Write-Host 'building the seeds, every model and elementary'
    & docker @Compose exec -T airflow-scheduler bash -c 'dbt build --selector setup --target-path $DBT_STATE_DIR/setup-build/target --log-path $DBT_STATE_DIR/setup-build/logs'
    Assert-Ok 'dbt build --selector setup'
}
