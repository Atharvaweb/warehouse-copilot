$ErrorActionPreference = "Stop"

$Python = Join-Path $PSScriptRoot "..\venv\python.exe"

if (-not (Test-Path $Python)) {
    throw "Project Python interpreter not found."
}

Write-Host "Using Python: $Python"


$originalDatabase = $env:DB_NAME

$persistenceTests = @(
    "tests/test_synthetic_catalogue.py",
    "tests/test_synthetic_count_persistence.py",
    "tests/test_synthetic_inbound_persistence.py",
    "tests/test_synthetic_inventory_persistence.py",
    "tests/test_synthetic_master_data.py"
)

function Confirm-Database {

    param(
        [string]$Expected
    )

    & $Python -c "from backend.app.db.session import engine; c=engine.connect(); n=c.exec_driver_sql('SELECT current_database()').scalar_one(); c.close(); print('Connected database:', n); assert n == '$Expected'"

    if ($LASTEXITCODE -ne 0) {
        throw "Database verification failed."
    }
}

try {

    Write-Host ""
    Write-Host "========== PHASE 1 =========="
    Write-Host "Operational and application tests"

    $env:DB_NAME = "warehouse_copilot"

    Confirm-Database "warehouse_copilot"

    $ignoreArguments = @()

    foreach ($file in $persistenceTests) {

        $ignoreArguments += "--ignore=$file"
    }

    & $Python -m pytest tests -q @ignoreArguments

    if ($LASTEXITCODE -ne 0) {
        throw "Operational regression tests failed."
    }

    Write-Host ""
    Write-Host "========== PHASE 2 =========="
    Write-Host "Isolated persistence tests"

    $env:DB_NAME = "warehouse_copilot_test"

    Confirm-Database "warehouse_copilot_test"

    & $Python -m pytest @persistenceTests -q

    if ($LASTEXITCODE -ne 0) {
        throw "Persistence regression tests failed."
    }

    Write-Host ""
    Write-Host "FULL REGRESSION SUITE PASSED" `
        -ForegroundColor Green

}
finally {

    if ([string]::IsNullOrEmpty($originalDatabase)) {

        Remove-Item Env:DB_NAME `
            -ErrorAction SilentlyContinue

    }
    else {

        $env:DB_NAME = $originalDatabase
    }

    Write-Host "Original database configuration restored."
}