$ErrorActionPreference = 'Stop'
$previous = $env:FIELDBOOK_DB
$temporary = Join-Path ([System.IO.Path]::GetTempPath()) ('fieldbook-' + [guid]::NewGuid().ToString('N') + '.sqlite3')
Push-Location -LiteralPath $PSScriptRoot
try {
    $env:FIELDBOOK_DB = $temporary
    & .\.venv\Scripts\python.exe -m unittest test_live test_inside test_expanded test_integration test_publications test_originals test_monitor test_social test_zip test_465 test_provider_setup test_portable
    if ($LASTEXITCODE) {throw 'Application tests failed'}
    & .\.venv\Scripts\python.exe test_files.py
    if ($LASTEXITCODE) {throw 'File checks failed'}
    & .\workers\.venv\Scripts\python.exe -m unittest workers.test_workers
    if ($LASTEXITCODE) {throw 'Worker tests failed'}
} finally {
    $env:FIELDBOOK_DB = $previous
    Pop-Location
    foreach ($suffix in '', '-wal', '-shm', '-journal') {
        $file = $temporary + $suffix
        if (Test-Path -LiteralPath $file -PathType Leaf) {Remove-Item -LiteralPath $file}
    }
}

