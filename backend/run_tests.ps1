# PowerShell Test Runner Script
# Encoding: UTF-8

Write-Host "Intelligent Lifestyle Agent - Test Runner" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# Check Docker status
Write-Host "Checking Docker status..." -ForegroundColor Yellow
$dockerRunning = docker ps 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Docker is not running or not installed" -ForegroundColor Red
    Write-Host "Please start Docker Desktop or configure PostgreSQL manually" -ForegroundColor Yellow
    exit 1
}

# Start test database
Write-Host "Starting test database..." -ForegroundColor Yellow
docker-compose -f docker-compose.test.yml up -d

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to start test database" -ForegroundColor Red
    exit 1
}

# Wait for database to be ready
Write-Host "Waiting for database to be ready..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

# Check database health
$maxRetries = 10
$retryCount = 0
while ($retryCount -lt $maxRetries) {
    $health = docker inspect --format='{{.State.Health.Status}}' lifestyle_agent_test_db 2>&1
    if ($health -eq "healthy") {
        Write-Host "Database is ready!" -ForegroundColor Green
        break
    }
    $retryCount++
    Write-Host "Waiting for database to start... ($retryCount/$maxRetries)" -ForegroundColor Yellow
    Start-Sleep -Seconds 2
}

if ($retryCount -eq $maxRetries) {
    Write-Host "WARNING: Database health check timeout, trying to run tests anyway..." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Running tests..." -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

# Run tests
pytest -v $args

$testExitCode = $LASTEXITCODE

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan

if ($testExitCode -eq 0) {
    Write-Host "Tests PASSED!" -ForegroundColor Green
} else {
    Write-Host "Tests FAILED!" -ForegroundColor Red
}

Write-Host ""
Write-Host "Cleaning up (Press Ctrl+C to cancel)..." -ForegroundColor Yellow
Write-Host "Tip: Press Ctrl+C to keep the database running for faster re-testing" -ForegroundColor Gray
Start-Sleep -Seconds 3

docker-compose -f docker-compose.test.yml down

Write-Host ""
Write-Host "Testing completed!" -ForegroundColor Cyan

exit $testExitCode
