# dev setup: builds the images, starts the stack and builds every relation (the dag setup_warehouse)
# - safe to run again. after a seed or a model changes, the dag setup_warehouse alone is enough. silver keeps what it
#   holds
# - not during a load: up can recreate the scheduler, and the build touches silver
# - loads nothing: start the dag load_dataset in airflow, once per file
# needs the env file (01_setup_env.ps1) and Docker Desktop running
# double-click docker\02_setup_dev.cmd, or from the repo root:
#   powershell -ExecutionPolicy Bypass -File docker\setup\02_setup_dev.ps1
$ErrorActionPreference = 'Stop'

. "$PSScriptRoot\setup_common.ps1"

$dev = @("compose", "-f", "docker/compose.yaml", "-f", "docker/compose.dev.yaml")

# the paths below are from the repo root
Push-Location (Resolve-Path "$PSScriptRoot\..\..")
try {
    Assert-Ready 'docker\.env'

    # before up, so up starts the new images. the airflow services share one image, built through airflow-init
    Write-Host 'building the pipeline, webapps and dev images'
    & docker @dev --profile dev build airflow-init webapps dev
    Assert-Ok 'the build'

    Start-Warehouse $dev

    Invoke-SetupWarehouse 'docker\.env'

    Write-Host 'dev setup done. next: the dag load_dataset in the airflow ui, once per file'
}
finally {
    Pop-Location
}
