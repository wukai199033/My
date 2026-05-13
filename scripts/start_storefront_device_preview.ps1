param(
    [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
    [string]$ApiBaseUrl = "http://127.0.0.1:8001/api",
    [int]$Port = 3001,
    [int]$PreviewTokenTtl = 1800,
    [string]$AdminUsername = "",
    [string]$AdminPassword = "",
    [switch]$ConfigurePreviewSetting,
    [switch]$SkipInstall,
    [switch]$Foreground
)

$ErrorActionPreference = "Stop"

function Get-LocalIPv4 {
    $candidates = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object {
            $_.IPAddress -ne "127.0.0.1" -and
            $_.IPAddress -notlike "169.254*" -and
            $_.PrefixOrigin -ne "WellKnown"
        } |
        Sort-Object InterfaceMetric

    if ($candidates) {
        return $candidates[0].IPAddress
    }

    return "127.0.0.1"
}

$storefrontDir = Join-Path $ProjectRoot "frontend/storefront"
if (-not (Test-Path $storefrontDir)) {
    throw "Storefront directory not found: $storefrontDir"
}

$localIp = Get-LocalIPv4
$h5BaseUrl = "http://$localIp`:$Port"

Write-Host "Storefront dir: $storefrontDir"
Write-Host "API base URL: $ApiBaseUrl"
Write-Host "Device preview H5 base URL: $h5BaseUrl"
Write-Host "Phone preview route example: $h5BaseUrl/#/pages/index/index"

$env:VITE_API_BASE_URL = $ApiBaseUrl

if ($ConfigurePreviewSetting) {
    if (-not $AdminUsername -or -not $AdminPassword) {
        throw "AdminUsername and AdminPassword are required when -ConfigurePreviewSetting is used."
    }

    $loginBody = @{
        username = $AdminUsername
        password = $AdminPassword
    } | ConvertTo-Json

    $loginResponse = Invoke-RestMethod -Method Post -Uri "$ApiBaseUrl/auth/login" -ContentType "application/json" -Body $loginBody
    $token = $loginResponse.access_token
    if (-not $token) {
        throw "Failed to obtain admin access token."
    }

    $settingsBody = @{
        h5_base_url = $h5BaseUrl
        preview_token_ttl_seconds = $PreviewTokenTtl
    } | ConvertTo-Json

    Invoke-RestMethod `
        -Method Put `
        -Uri "$ApiBaseUrl/settings/page-preview" `
        -Headers @{ Authorization = "Bearer $token" } `
        -ContentType "application/json" `
        -Body $settingsBody | Out-Null

    Write-Host "Updated backend preview setting to: $h5BaseUrl"
} else {
    Write-Host "Tip: use -ConfigurePreviewSetting -AdminUsername <user> -AdminPassword <pass> to update backend preview settings automatically."
}

Push-Location $storefrontDir
try {
    if (-not $SkipInstall) {
        npm install
    }

    $devCommand = "npm run dev:h5 -- --host 0.0.0.0 --port $Port --force"
    Write-Host "Starting storefront H5 dev server on 0.0.0.0:$Port ..."
    if ($Foreground) {
        Invoke-Expression $devCommand
        return
    }

    $logDir = Join-Path $ProjectRoot ".logs"
    if (-not (Test-Path $logDir)) {
        New-Item -ItemType Directory -Path $logDir | Out-Null
    }

    $stdoutLog = Join-Path $logDir "storefront-h5.stdout.log"
    $stderrLog = Join-Path $logDir "storefront-h5.stderr.log"
    Set-Content -Path $stdoutLog -Value ""
    Set-Content -Path $stderrLog -Value ""

    $launchScript = @"
Set-Location '$storefrontDir'
& npm run dev:h5 -- --host 0.0.0.0 --port $Port --force 1>> '$stdoutLog' 2>> '$stderrLog'
"@
    $encodedCommand = [Convert]::ToBase64String([System.Text.Encoding]::Unicode.GetBytes($launchScript))
    $process = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
        CommandLine = "powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -EncodedCommand $encodedCommand"
    }

    if ($process.ReturnValue -ne 0) {
        throw "Failed to start storefront dev server in background. ReturnValue: $($process.ReturnValue)"
    }

    Write-Host "Storefront H5 dev server started in background. PID: $($process.ProcessId)"
    Write-Host "Preview URL: $h5BaseUrl"
    Write-Host "Stdout log: $stdoutLog"
    Write-Host "Stderr log: $stderrLog"
    Write-Host "If you need foreground mode, rerun with -Foreground."
}
finally {
    Pop-Location
}
