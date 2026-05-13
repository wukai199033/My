param(
  [string]$BaseUrl = "http://127.0.0.1:8000/api",
  [string]$Username = "admin@example.com",
  [string]$Password = "Admin@123456",
  [int]$WarmupRuns = 2,
  [int]$Runs = 10
)

$ErrorActionPreference = "Stop"

function Invoke-TimedRequest {
  param(
    [string]$Name,
    [string]$Url,
    [hashtable]$Headers,
    [int]$Warmups,
    [int]$Iterations
  )

  for ($i = 0; $i -lt $Warmups; $i++) {
    Invoke-RestMethod -Uri $Url -Headers $Headers -Method Get | Out-Null
  }

  $durations = @()
  for ($i = 0; $i -lt $Iterations; $i++) {
    $stopwatch = [System.Diagnostics.Stopwatch]::StartNew()
    Invoke-RestMethod -Uri $Url -Headers $Headers -Method Get | Out-Null
    $stopwatch.Stop()
    $durations += [math]::Round($stopwatch.Elapsed.TotalMilliseconds, 2)
  }

  $average = [math]::Round((($durations | Measure-Object -Average).Average), 2)
  $minimum = [math]::Round((($durations | Measure-Object -Minimum).Minimum), 2)
  $maximum = [math]::Round((($durations | Measure-Object -Maximum).Maximum), 2)

  [PSCustomObject]@{
    name = $Name
    runs = $Iterations
    average_ms = $average
    min_ms = $minimum
    max_ms = $maximum
    all_ms = ($durations -join ", ")
  }
}

$loginPayload = @{
  username = $Username
  password = $Password
} | ConvertTo-Json

$token = Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method Post -ContentType "application/json" -Body $loginPayload
$headers = @{
  Authorization = "Bearer $($token.access_token)"
}

$cases = @(
  @{
    Name = "feedback_sort_single"
    Url = "$BaseUrl/feedbacks?page=1&page_size=20&sort_by=created_at&sort_order=desc"
  },
  @{
    Name = "feedback_sort_multi"
    Url = "$BaseUrl/feedbacks?page=1&page_size=20&sort=status:asc,customer_id:desc,created_at:desc"
  },
  @{
    Name = "review_likes_sort_single"
    Url = "$BaseUrl/review-likes?page=1&page_size=20&sort_by=created_at&sort_order=desc"
  },
  @{
    Name = "review_likes_sort_multi"
    Url = "$BaseUrl/review-likes?page=1&page_size=20&sort=like_count:desc,created_at:asc"
  }
)

$results = foreach ($case in $cases) {
  Invoke-TimedRequest -Name $case.Name -Url $case.Url -Headers $headers -Warmups $WarmupRuns -Iterations $Runs
}

$results | Format-Table -AutoSize
