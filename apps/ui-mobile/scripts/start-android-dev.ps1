[CmdletBinding()]
param(
  [ValidateSet('lan', 'reverse')][string]$Mode = 'lan',
  [ValidateRange(1, 65535)][int]$Port = 8081,
  [switch]$LaunchAndroid
)
$ErrorActionPreference = 'Stop'
if ($LaunchAndroid) {
  & node (Join-Path $PSScriptRoot 'android-dev.mjs') --build --port $Port
} elseif ($Mode -eq 'reverse') {
  & node (Join-Path $PSScriptRoot 'android-dev.mjs') --port $Port
} else {
  & node (Join-Path $PSScriptRoot 'expo-cli.mjs') start --dev-client --lan --port $Port
}
exit $LASTEXITCODE
