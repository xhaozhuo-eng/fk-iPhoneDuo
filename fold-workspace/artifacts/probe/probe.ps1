# SPDX-License-Identifier: MIT
# iPhone 18 Fold — One-Click Device Hardware & Fold Probe (W1-7)
param(
    [string]$Serial = "",
    [string]$OutDir = "",
    [string]$MockDir = ""
)

$ErrorActionPreference = "Stop"
$enc = New-Object System.Text.UTF8Encoding $false

if (-not $OutDir) {
    $OutDir = if ($MockDir) { Join-Path (Split-Path -Parent $MockDir) "out" } else { Join-Path $PSScriptRoot ("run-" + (Get-Date -Format "yyyyMMdd-HHmmss")) }
}
New-Item -ItemType Directory -Path $OutDir -Force | Out-Null

# Extensible Vulkan checklist (ready to append W1-6 findings)
$RequiredVulkanExts = @(
    "VK_KHR_swapchain",
    "VK_ANDROID_external_memory_android_hardware_buffer",
    "VK_KHR_external_semaphore_fd",
    "VK_EXT_attachment_feedback_loop_layout"
)
$RecommendedVulkanFeatures = @(
    "shaderOutputViewportIndex"
)

function Invoke-AdbShell {
    param([string]$Cmd)
    $adb = Get-Command adb -ErrorAction SilentlyContinue
    if (-not $adb) { throw "ADB_NOT_FOUND" }
    $argsList = @()
    if ($Serial) { $argsList += @("-s", $Serial) }
    $argsList += @("shell", $Cmd)
    $out = & $adb.Source @argsList 2>&1
    return ($out | Out-String)
}

$raw = @{}
$mode = if ($MockDir) { "mock" } else { "adb" }

if ($mode -eq "mock") {
    if (-not (Test-Path $MockDir)) {
        Write-Host "[ERROR] Mock directory not found: $MockDir" -ForegroundColor Red
        exit 2
    }
    foreach ($k in @("cpuinfo","uname","props","meminfo","df","vulkan","dumpsys_display","dumpsys_window","device_config","getenforce")) {
        $f = Join-Path $MockDir "$k.txt"
        $raw[$k] = if (Test-Path $f) { Get-Content $f -Raw -Encoding UTF8 } else { "" }
    }
} else {
    $adb = Get-Command adb -ErrorAction SilentlyContinue
    if (-not $adb) {
        Write-Host "[NO_ADB] adb not found in PATH. Install platform-tools or run with -MockDir for offline self-test."
        exit 0
    }
    $devOut = (& $adb.Source devices 2>&1 | Out-String)
    $online = @($devOut -split "`r?`n" | Where-Object { $_ -match "\tdevice$" })
    if ($online.Count -eq 0) {
        Write-Host "[NO_DEVICE] No online ADB device detected. Connect Xiaomi 18 Fold with USB debugging enabled, or run with -MockDir."
        exit 0
    }
    $raw["cpuinfo"]         = Invoke-AdbShell "cat /proc/cpuinfo"
    $raw["uname"]           = Invoke-AdbShell "uname -a"
    $raw["props"]           = Invoke-AdbShell "getprop ro.product.model; getprop ro.product.device; getprop ro.build.version.release; getprop ro.build.version.sdk; getprop ro.hardware; getprop ro.soc.model; getprop ro.hardware.vulkan"
    $raw["meminfo"]         = Invoke-AdbShell "cat /proc/meminfo"
    $raw["df"]              = Invoke-AdbShell "df -k /data"
    $raw["vulkan"]          = Invoke-AdbShell "cmd gpu vkjson 2>/dev/null || dumpsys SurfaceFlinger --vulkan 2>/dev/null || vulkaninfo 2>/dev/null"
    $raw["dumpsys_display"] = Invoke-AdbShell "dumpsys display"
    $raw["dumpsys_window"]  = Invoke-AdbShell "dumpsys window displays"
    $raw["device_config"]   = Invoke-AdbShell "device_config get activity_manager max_phantom_processes"
    $raw["getenforce"]      = Invoke-AdbShell "getenforce"
    foreach ($k in $raw.Keys) {
        [System.IO.File]::WriteAllText((Join-Path $OutDir "raw-$k.txt"), $raw[$k], $enc)
    }
}

# --- Parse CPU & Kernel ---
$featLine = ($raw["cpuinfo"] -split "`r?`n" | Where-Object { $_ -match "^Features\s*:" } | Select-Object -First 1)
$features = @()
if ($featLine) {
    $features = @((($featLine -split ":", 2)[1].Trim()) -split "\s+" | Where-Object { $_ -ne "" })
}
$cores = @($raw["cpuinfo"] -split "`r?`n" | Where-Object { $_ -match "^processor\s*:" }).Count
$kernelVer = ""
$kernelMajor = 0; $kernelMinor = 0
if ($raw["uname"] -match "Linux\s+\S+\s+(\d+)\.(\d+)\.(\d+)") {
    $kernelMajor = [int]$Matches[1]; $kernelMinor = [int]$Matches[2]
    $kernelVer = "$($Matches[1]).$($Matches[2]).$($Matches[3])"
}
$kernelOk = ($kernelMajor -gt 5) -or ($kernelMajor -eq 5 -and $kernelMinor -ge 13)

$hasBaseIsa = ($features -contains "atomics") -and ($features -contains "lrcpc") -and ($features -contains "jscvt") -and ($features -contains "paca") -and ($features -contains "pacg")
$hasSme  = ($features -contains "sme")
$hasSme2 = ($features -contains "sme2")
$hasCpa  = ($features -contains "cpa") -or ($features -contains "cpa2")
$hasPauthLr = ($features -contains "pauth_lr")

# --- Parse RAM & Storage ---
$ramGB = 0.0
if ($raw["meminfo"] -match "MemTotal:\s+(\d+)\s+kB") {
    $ramGB = [math]::Round(([double]$Matches[1]) / 1048576.0, 2)
}
$freeDataGB = 0.0
$dfLines = @($raw["df"] -split "`r?`n" | Where-Object { $_ -match "\s+\d+\s+\d+\s+\d+\s+\d+%" })
if ($dfLines.Count -gt 0) {
    $cols = ($dfLines[0].Trim() -split "\s+")
    if ($cols.Count -ge 4) { $freeDataGB = [math]::Round(([double]$cols[3]) / 1048576.0, 2) }
}

# --- Parse Vulkan ---
$vkText = $raw["vulkan"]
$vkExtStatus = @{}
foreach ($ext in $RequiredVulkanExts) {
    $vkExtStatus[$ext] = ($vkText -match [regex]::Escape($ext))
}
$vkFeatStatus = @{}
foreach ($ft in $RecommendedVulkanFeatures) {
    $vkFeatStatus[$ft] = ($vkText -match [regex]::Escape($ft))
}
$vkAllRequired = ($vkExtStatus.Values -notcontains $false)

# --- Parse Displays / Cutout / Fold ---
$dispText = $raw["dumpsys_display"] + "`n" + $raw["dumpsys_window"]
$resMatches = @([regex]::Matches($dispText, "(\d{3,4})\s*x\s*(\d{3,4})") | ForEach-Object { "$($_.Groups[1].Value)x$($_.Groups[2].Value)" } | Select-Object -Unique)
$cutoutMatches = @([regex]::Matches($dispText, "DisplayCutout[^\r\n]+") | ForEach-Object { $_.Value.Trim() } | Select-Object -Unique)
$foldState = "UNKNOWN"
if ($dispText -match "(HALF_OPENED|FLAT|CLOSED|OPENED|DeviceState[^\r\n]+)") { $foldState = $Matches[1].Trim() }

# --- Phantom processes & SELinux ---
$phantomRaw = $raw["device_config"].Trim()
$phantomVal = 0
$phantomOk = $false
if ($phantomRaw -match "^\d+$") {
    $phantomVal = [int]$phantomRaw
    $phantomOk = ($phantomVal -ge 256) -or ($phantomVal -eq 0)
}
$selinux = $raw["getenforce"].Trim()

# --- Gate Judgements ---
$checks = @(
    [PSCustomObject]@{ Id="CPU_BASE_V83"; Status=$(if($hasBaseIsa){"PASS"}else{"FAIL"}); Detail="atomics/lrcpc/jscvt/paca/pacg -> " + ($hasBaseIsa) ; Impact="Track A & B baseline (iDroid requires Armv8.3)" }
    [PSCustomObject]@{ Id="CPU_SME2";     Status=$(if($hasSme -or $hasSme2){"PASS"}else{"WARN"}); Detail="sme=$hasSme, sme2=$hasSme2"; Impact="Track B sysctl FEAT_SME/SME2 advertisement" }
    [PSCustomObject]@{ Id="CPU_ARM64EX1"; Status=$(if($hasCpa -and $hasPauthLr){"PASS"}else{"WARN"}); Detail="cpa/cpa2=$hasCpa, pauth_lr=$hasPauthLr"; Impact="WARN means W2-3 CPA2/PAuth_LR offline rewriter is MANDATORY for Track B" }
    [PSCustomObject]@{ Id="KERNEL_VER";   Status=$(if($kernelOk){"PASS"}else{"FAIL"}); Detail="Linux $kernelVer (need >= 5.13)"; Impact="PR_PAC_SET_ENABLED_KEYS & seccomp" }
    [PSCustomObject]@{ Id="RAM_GE_8GB";   Status=$(if($ramGB -ge 8){"PASS"}else{"FAIL"}); Detail="${ramGB} GB"; Impact="iOS 27 boot requires >= 8 GB RAM" }
    [PSCustomObject]@{ Id="DISK_GE_50GB"; Status=$(if($freeDataGB -ge 50){"PASS"}else{"WARN"}); Detail="/data free ${freeDataGB} GB (need >= 50 GB)"; Impact="IPSW + unpacked rootfs (~28-40 GB)" }
    [PSCustomObject]@{ Id="VULKAN_EXTS";  Status=$(if($vkAllRequired){"PASS"}else{"WARN"}); Detail="Required exts present=$vkAllRequired"; Impact="WARN falls back to CPU renderer or needs metal2vulkan patch" }
    [PSCustomObject]@{ Id="PHANTOM_PROC"; Status=$(if($phantomOk){"PASS"}else{"WARN"}); Detail="max_phantom_processes='$phantomRaw'"; Impact="Must lift limit (>256 or disable in Developer Options) before boot" }
    [PSCustomObject]@{ Id="FOLD_DISPLAY"; Status=$(if($resMatches.Count -gt 0){"PASS"}else{"WARN"}); Detail="Resolutions=$($resMatches -join ', '); FoldState=$foldState"; Impact="Feeds W2-6 fold shell & cutout alignment" }
)

$result = [PSCustomObject]@{
    Timestamp   = (Get-Date -Format "yyyy-MM-dd HH:mm:ss zzz")
    Mode        = $mode
    Serial      = $Serial
    Kernel      = $kernelVer
    CpuCores    = $cores
    CpuFeatures = $features
    RamGB       = $ramGB
    FreeDataGB  = $freeDataGB
    SELinux     = $selinux
    VulkanExts  = $vkExtStatus
    VulkanFeats = $vkFeatStatus
    Resolutions = $resMatches
    Cutouts     = $cutoutMatches
    FoldState   = $foldState
    Checks      = $checks
}

$jsonPath = Join-Path $OutDir "probe-result.json"
$mdPath   = Join-Path $OutDir "probe-summary.md"
[System.IO.File]::WriteAllText($jsonPath, ($result | ConvertTo-Json -Depth 6), $enc)

$md = @()
$md += "# Xiaomi 18 Fold Device Probe Summary ($mode)"
$md += ""
$md += "- Timestamp: $($result.Timestamp)"
$md += "- Kernel: ``Linux $kernelVer`` | Cores: ``$cores`` | RAM: ``${ramGB} GB`` | ``/data`` Free: ``${freeDataGB} GB`` | SELinux: ``$selinux``"
$md += "- Detected Resolutions: ``$($resMatches -join ', ')`` | FoldState: ``$foldState``"
$md += ""
$md += "## Gate Checks"
$md += ""
$md += "| Check | Status | Detail | Strategy Impact |"
$md += "|---|---|---|---|"
foreach ($c in $checks) {
    $md += "| ``$($c.Id)`` | **$($c.Status)** | $($c.Detail) | $($c.Impact) |"
}
$md += ""
$md += "## Vulkan Checklist"
$md += ""
foreach ($k in $vkExtStatus.Keys) { $md += "- ``$k``: $($vkExtStatus[$k])" }
foreach ($k in $vkFeatStatus.Keys) { $md += "- feature ``$k``: $($vkFeatStatus[$k])" }
[System.IO.File]::WriteAllText($mdPath, ($md -join "`n"), $enc)

Write-Host "[DONE] Mode=$mode -> $jsonPath ; $mdPath"
$checks | Format-Table Id, Status, Detail -AutoSize | Out-String | Write-Output