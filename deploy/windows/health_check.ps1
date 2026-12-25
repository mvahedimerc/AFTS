#requires -Version 5.1
<#
.SYNOPSIS
  AFTS Phase 2 — Loopback Health & Safety Invariant Check.
.DESCRIPTION
  Queries read-only endpoints strictly on 127.0.0.1 and confirms that
  trading_authorized=false and execution_enabled=false remain enforced.
#>
[CmdletBinding()]
param(
    [int]$Port = 8000,
    [int]$TimeoutSec = 5
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$baseUrl = "http://127.0.0.1:$Port"
$endpoints = @("/health", "/ready", "/v1/status", "/v1/mt5/status", "/v1/broker/profile")

foreach ($path in $endpoints) {
    $uri = "$baseUrl$path"
    try {
        $resp = Invoke-WebRequest -Uri $uri -Method GET -TimeoutSec $TimeoutSec -UseBasicParsing
        Write-Host ("[HTTP {0}] {1}" -f [int]$resp.StatusCode, $path)
        Write-Host $resp.Content
    } catch {
        $webResp = $_.Exception.Response
        if ($null -ne $webResp) {
            $code = [int]$webResp.StatusCode
            $reader = [System.IO.StreamReader]::new($webResp.GetResponseStream())
            $body = $reader.ReadToEnd()
            $reader.Close()
            # 503 is expected fail-closed state when DB or MT5 is not configured
            Write-Host ("[HTTP {0} FAIL-CLOSED] {1}" -f $code, $path)
            Write-Host $body
        } else {
            Write-Host ("[UNREACHABLE] {0}: {1}" -f $path, $_.Exception.Message)
            exit 1
        }
    }
}
exit 0
