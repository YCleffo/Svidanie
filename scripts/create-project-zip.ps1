<#
.SYNOPSIS
Archives the current Git changes or the full Git-visible project.
.DESCRIPTION
Uses working tree contents. A clean working tree falls back to the full project.
Relative output paths are resolved from the repository root.
.EXAMPLE
./scripts/create-project-zip.ps1 -Full -IncludeAssets -OutputPath project.zip
#>
[CmdletBinding()]
param(
    [string]$OutputPath,
    [string]$RepositoryPath,
    [switch]$Force,
    [ValidateSet('Fastest', 'Optimal')]
    [string]$Compression = 'Fastest',
    [switch]$IncludeIgnoredStats,
    [switch]$Full,
    [switch]$IncludeAssets
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Invoke-ArchiveGit {
    param([string]$Directory, [string]$CommandLine)

    $git = [Diagnostics.Process]::new()
    try {
        $git.StartInfo.FileName = $gitPath
        $git.StartInfo.Arguments = $CommandLine
        $git.StartInfo.WorkingDirectory = $Directory
        $git.StartInfo.UseShellExecute = $false
        $git.StartInfo.RedirectStandardOutput = $true
        $git.StartInfo.RedirectStandardError = $true
        $git.StartInfo.StandardOutputEncoding = [Text.Encoding]::UTF8
        $git.StartInfo.StandardErrorEncoding = [Text.Encoding]::UTF8
        [void]$git.Start()
        $stderr = $git.StandardError.ReadToEndAsync()
        $stdout = $git.StandardOutput.ReadToEnd()
        $git.WaitForExit()
        $errorText = $stderr.GetAwaiter().GetResult()
        if ($git.ExitCode -ne 0) {
            throw "git $CommandLine failed in '${Directory}': $($errorText.Trim())"
        }
        return $stdout
    }
    finally {
        $git.Dispose()
    }
}

function Get-ArchiveSkipReason {
    param([string]$Path)

    if ($Path -match '(^|/)(node_modules|vendor|dist|coverage|\.next|\.nuxt|\.output|\.turbo|\.cache|\.venv|__pycache__|\.pytest_cache|\.ruff_cache|playwright-report|test-results)(/|$)') {
        return 'Generated and dependency directories'
    }

    switch -Regex ([IO.Path]::GetExtension($Path)) {
        '^\.(ttf|otf|woff2?|eot|pfb|pfm)$' { return 'Fonts' }
        '^\.(svg|png|jpe?g|jfif|gif|webp|avif|bmp|ico|icns|tiff?|heic|psd)$' { return 'Images and SVG icons' }
        '^\.(mp3|og[ga]|wav|flac|aac|m4a|opus|mp4|m4v|webm|mov|avi|mkv|wmv)$' { return 'Audio and video' }
        '^\.(zip|rar|7z|tar|gz|bz2|xz|exe|dll|so|dylib|pdb|obj|o|bin|apk|aab|jar|class|pyc|wasm)$' { return 'Archives and binaries' }
    }
}

$gitPath = (Get-Command git -CommandType Application | Select-Object -First 1).Source
$candidateRoot = if ($RepositoryPath) {
    (Resolve-Path -LiteralPath $RepositoryPath).ProviderPath
} else {
    Split-Path -Parent $PSScriptRoot
}
$rootOutput = Invoke-ArchiveGit $candidateRoot 'rev-parse --show-toplevel'
$root = [IO.Path]::GetFullPath($rootOutput.TrimEnd([char]13, [char]10))
$projectName = Split-Path -Leaf $root
$separator = [IO.Path]::DirectorySeparatorChar
$rootPrefix = $root.TrimEnd($separator) + $separator
$pathComparison = if ($separator -eq '\') {
    [StringComparison]::OrdinalIgnoreCase
} else {
    [StringComparison]::Ordinal
}

if (-not $OutputPath) {
    $OutputPath = "$projectName-$(Get-Date -Format 'yyyyMMdd-HHmmss').zip"
}
$archivePath = [IO.Path]::GetFullPath([IO.Path]::Combine($root, $OutputPath))
if ([IO.Directory]::Exists($archivePath)) {
    throw "The output path is a directory: $archivePath"
}
if (-not $Force -and [IO.File]::Exists($archivePath)) {
    throw "Archive already exists: $archivePath. Use -Force to replace it."
}

$relativePaths = [Collections.Generic.List[string]]::new()
$nulSeparator = [char[]]@([char]0)
$mode = 'current Git changes'
$fullProject = [bool]$Full
if (-not $Full) {
    $statusOutput = Invoke-ArchiveGit $root 'status --porcelain=v1 -z --untracked-files=all'
    $records = $statusOutput.Split($nulSeparator, [StringSplitOptions]::RemoveEmptyEntries)
    $fullProject = $records.Length -eq 0
    for ($index = 0; $index -lt $records.Length; $index++) {
        $record = $records[$index]
        $status = $record.Substring(0, 2)
        $relativePath = $record.Substring(3)
        if ($status -match '[RC]') {
            $index++ # With -z, the original rename or copy path follows the destination.
        }
        if ($status.Contains('D')) {
            Write-Host "Deleted: $relativePath"
            continue
        }
        $relativePaths.Add($relativePath)
    }
}
if ($fullProject) {
    $mode = 'full Git-visible project'
    $fileOutput = Invoke-ArchiveGit $root 'ls-files --cached --others --exclude-standard -z'
    $relativePaths.AddRange($fileOutput.Split($nulSeparator, [StringSplitOptions]::RemoveEmptyEntries))
}

$files = [Collections.Generic.List[object]]::new()
$seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
$excluded = @{}
foreach ($relativePath in $relativePaths) {
    if (-not $seen.Add($relativePath)) {
        continue
    }
    $fullPath = [IO.Path]::GetFullPath([IO.Path]::Combine($root, $relativePath.Replace('/', $separator)))
    if (-not $fullPath.StartsWith($rootPrefix, $pathComparison)) {
        throw "Git returned a path outside the repository: $relativePath"
    }
    if ($fullPath.Equals($archivePath, $pathComparison)) {
        continue
    }
    if (-not $IncludeAssets) {
        $reason = Get-ArchiveSkipReason $relativePath
        if ($reason) {
            $excluded[$reason]++
            continue
        }
    }
    if (-not [IO.File]::Exists($fullPath)) {
        continue
    }

    # A Git path under a link or junction could resolve outside the repository.
    $itemPath = $fullPath
    while (-not $itemPath.Equals($root, $pathComparison)) {
        if ([IO.File]::GetAttributes($itemPath) -band [IO.FileAttributes]::ReparsePoint) {
            break
        }
        $itemPath = [IO.Path]::GetDirectoryName($itemPath)
    }
    if (-not $itemPath.Equals($root, $pathComparison)) {
        $excluded['Symbolic links and junctions']++
        continue
    }
    $files.Add(@{ FullPath = $fullPath; RelativePath = $relativePath })
}

Write-Host "Selection: $mode"
foreach ($reason in ($excluded.Keys | Sort-Object)) {
    Write-Host "Excluded $($excluded[$reason]) - $reason"
}
if ($IncludeIgnoredStats) {
    try {
        $ignored = Invoke-ArchiveGit $root 'ls-files --others --ignored --exclude-standard -z'
        Write-Host "Ignored by Git: $($ignored.Split($nulSeparator, [StringSplitOptions]::RemoveEmptyEntries).Length)"
    }
    catch {
        Write-Verbose "Ignored-file statistics unavailable: $($_.Exception.Message)"
    }
}
if ($files.Count -eq 0) {
    Write-Host 'No project files to archive.'
    return
}

Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archiveDirectory = [IO.Path]::GetDirectoryName($archivePath)
[void][IO.Directory]::CreateDirectory($archiveDirectory)
$temporaryPath = [IO.Path]::Combine($archiveDirectory, ".$([Guid]::NewGuid().ToString('N')).tmp")
$level = [IO.Compression.CompressionLevel]$Compression
try {
    $archive = [IO.Compression.ZipFile]::Open($temporaryPath, [IO.Compression.ZipArchiveMode]::Create)
    try {
        for ($index = 0; $index -lt $files.Count; $index++) {
            $file = $files[$index]
            Write-Progress -Activity "Creating $projectName archive" -Status $file.RelativePath -PercentComplete (100 * $index / $files.Count)
            [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
                $archive, $file.FullPath, $file.RelativePath, $level
            )
        }
    }
    finally {
        $archive.Dispose()
    }

    $verification = [IO.Compression.ZipFile]::OpenRead($temporaryPath)
    try {
        if ($verification.Entries.Count -ne $files.Count) {
            throw "ZIP verification failed: expected $($files.Count) entries, got $($verification.Entries.Count)."
        }
    }
    finally {
        $verification.Dispose()
    }

    if ($Force -and [IO.File]::Exists($archivePath)) {
        [IO.File]::Replace($temporaryPath, $archivePath, [NullString]::Value)
    }
    else {
        [IO.File]::Move($temporaryPath, $archivePath)
    }
}
finally {
    [IO.File]::Delete($temporaryPath)
    Write-Progress -Activity "Creating $projectName archive" -Completed
}

$archiveSize = (Get-Item -LiteralPath $archivePath).Length
Write-Host "Archive verified: $archivePath ($($files.Count) files, $archiveSize bytes)"
