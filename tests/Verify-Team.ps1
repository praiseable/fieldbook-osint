$ErrorActionPreference = 'Stop'
$previous = $env:FIELDBOOK_DB
$temporary = Join-Path ([System.IO.Path]::GetTempPath()) ('fieldbook-' + [guid]::NewGuid().ToString('N') + '.sqlite3')
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    $env:FIELDBOOK_DB = $temporary
    & .\.venv\Scripts\python.exe -m unittest discover -s tests -t .
    if ($LASTEXITCODE) {throw 'Application tests failed'}
    & .\.venv\Scripts\python.exe -m tests.test_files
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

