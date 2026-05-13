param(
  [string]$BaseUrl = "http://localhost:8000/api",
  [string]$AdminUsername = "admin@example.com",
  [string]$AdminPassword = "Admin@123456"
)

$ErrorActionPreference = "Stop"

function Invoke-Api {
  param(
    [string]$Method,
    [string]$Url,
    [object]$Body = $null,
    [hashtable]$Headers = @{}
  )

  if ($null -ne $Body) {
    return Invoke-RestMethod -Method $Method -Uri $Url -Headers $Headers -ContentType "application/json" -Body ($Body | ConvertTo-Json -Depth 10)
  }
  return Invoke-RestMethod -Method $Method -Uri $Url -Headers $Headers
}

Write-Host "== 登录超级管理员 =="
$token = Invoke-Api -Method Post -Url "$BaseUrl/auth/login" -Body @{
  username = $AdminUsername
  password = $AdminPassword
}
$headers = @{ Authorization = "Bearer $($token.access_token)" }

Write-Host "== 读取当前账号 =="
$me = Invoke-Api -Method Get -Url "$BaseUrl/auth/me" -Headers $headers
$me | ConvertTo-Json -Depth 8

Write-Host "== 读取角色列表 =="
$roles = Invoke-Api -Method Get -Url "$BaseUrl/roles" -Headers $headers
$roles | ConvertTo-Json -Depth 8

Write-Host "== 读取权限目录 =="
$permissions = Invoke-Api -Method Get -Url "$BaseUrl/permissions" -Headers $headers
$permissions | Select-Object -First 10 | ConvertTo-Json -Depth 8

Write-Host "== 读取用户列表 =="
$users = Invoke-Api -Method Get -Url "$BaseUrl/users?page=1&page_size=20" -Headers $headers
$users | ConvertTo-Json -Depth 8

Write-Host "== 读取审计日志 =="
$auditLogs = Invoke-Api -Method Get -Url "$BaseUrl/audit-logs?limit=20" -Headers $headers
$auditLogs | ConvertTo-Json -Depth 8

Write-Host "脚本执行完成。可继续手工调用以下接口："
Write-Host "PATCH  $BaseUrl/users/{id}/username"
Write-Host "POST   $BaseUrl/users/roles/batch"
Write-Host "POST   $BaseUrl/users/{id}/force-password-expire"
Write-Host "POST   $BaseUrl/users/change-password"
Write-Host "POST   $BaseUrl/roles"
Write-Host "PATCH  $BaseUrl/roles/{id}"
Write-Host "POST   $BaseUrl/roles/{id}/permissions"
