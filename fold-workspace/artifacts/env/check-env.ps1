[CmdletBinding()]
param([string]$OutputPath = (Join-Path $PSScriptRoot 'env-report.json'))
$ErrorActionPreference = 'Continue'
$checks = [System.Collections.Generic.List[object]]::new()
function Add-Check([string]$name, [string[]]$commands, [string[]]$paths = @()) {
  $found = Get-Command $commands[0] -ErrorAction SilentlyContinue | Select-Object -First 1
  if (-not $found -and $paths) {
    foreach ($p in $paths) { if (Test-Path -LiteralPath $p) { $found = Get-Item -LiteralPath $p; break } }
  }
  if (-not $found) {
    $checks.Add([pscustomobject]@{name=$name; status='missing'; path=$null; version=$null; command=$commands[0]})
    return
  }
  $path = if ($found.Source) {$found.Source} else {$found.FullName}
  $version = $null
  if ($commands.Length -gt 1) {
    try { $output = & $path $commands[1] 2>&1 | Select-Object -First 5; if ($output) { $version = (($output | ForEach-Object { "$_" }) -join ' ').Trim() } } catch {}
  }
  $checks.Add([pscustomobject]@{name=$name; status='available'; path=$path; version=$version; command=$commands[0]})
}
Add-Check 'go' @('go','version') @('C:\Program Files\Go\bin\go.exe','C:\Go\bin\go.exe')
Add-Check 'python' @('python','--version') @('C:\Program Files\Python312\python.exe')
Add-Check 'uv' @('uv','--version')
Add-Check 'git' @('git','--version')
Add-Check 'cmake' @('cmake','--version') @('E:\dev\android-sdk\cmake\3.22.1\bin\cmake.exe')
Add-Check 'ninja' @('ninja','--version') @('E:\dev\android-sdk\cmake\3.22.1\bin\ninja.exe')
Add-Check 'clang' @('clang','--version') @('E:\dev\android-sdk\ndk\28.2.13676358\toolchains\llvm\prebuilt\windows-x86_64\bin\clang.exe')
Add-Check 'java' @('java','-version') @('E:\dev\jdk-17\bin\java.exe')
Add-Check 'javac' @('javac','-version') @('E:\dev\jdk-17\bin\javac.exe')
Add-Check 'ipsw' @('ipsw','version')
Add-Check 'ldid' @('ldid','-h')
Add-Check '7z' @('7z','i') @('C:\Program Files\7-Zip\7z.exe')
Add-Check 'adb' @('adb','version') @('E:\dev\android-sdk\platform-tools\adb.exe')
$ndk = Get-ChildItem 'E:\dev\android-sdk\ndk' -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending | Select-Object -First 1
$sdk = [pscustomobject]@{name='Android SDK'; status=if(Test-Path 'E:\dev\android-sdk'){'available'}else{'missing'}; path='E:\dev\android-sdk'; version=(Get-ChildItem 'E:\dev\android-sdk\platforms' -Directory -ErrorAction SilentlyContinue | ForEach-Object Name) -join ', '}
$checks.Add($sdk)
$checks.Add([pscustomobject]@{name='Android NDK'; status=if($ndk){'available'}else{'missing'}; path=if($ndk){$ndk.FullName}else{$null}; version=if($ndk){$ndk.Name}else{$null}})
$wsl = Get-Command wsl.exe -ErrorAction SilentlyContinue | Select-Object -First 1
$wslInfo = @()
if ($wsl) {
  $list = (& $wsl.Source --list --quiet 2>$null | ForEach-Object { ("$_" -replace '\x00','').Trim() } | Where-Object { $_ })
  foreach ($distro in $list) {
    $kernel = & $wsl.Source -d $distro -- uname -sr 2>&1
    $entries = @()
    foreach ($tool in @('go','java','javac','cmake','ninja','python3','uv','git','clang','llvm-config','ipsw','ldid','7z','adb')) {
      $path = & $wsl.Source -d $distro -- sh -lc "command -v $tool" 2>$null
      if ($LASTEXITCODE -eq 0 -and $path) {
        $exe = if ($tool -in @('java','javac','ipsw','ldid','adb')) { '-version' } elseif ($tool -eq '7z') { '--help' } else { '--version' }
        $ver = & $wsl.Source -d $distro -- sh -lc "$tool $exe 2>&1 | head -1" 2>$null
        $entries += [pscustomobject]@{name=$tool; status='available'; path=("$path" -join ''); version=("$ver" -join '').Trim()}
      }
      else { $entries += [pscustomobject]@{name=$tool; status='missing'; path=$null; version=$null} }
    }
    $wslInfo += [pscustomobject]@{distro=$distro; kernel=("$kernel" -join ' '); tools=$entries}
  }
}
$disks = Get-PSDrive -PSProvider FileSystem | ForEach-Object { [pscustomobject]@{name=$_.Name; root=$_.Root; freeBytes=$_.Free} }
$result = [pscustomobject]@{checkedAt=(Get-Date).ToString('yyyy-MM-ddTHH:mm:ssK'); computer=$env:COMPUTERNAME; powershell=$PSVersionTable.PSVersion.ToString(); disks=$disks; tools=$checks; wsl=$wslInfo}
$result | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $OutputPath -Encoding UTF8
$result | ConvertTo-Json -Depth 8
