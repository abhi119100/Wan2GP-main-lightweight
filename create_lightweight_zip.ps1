# PowerShell script to create a lightweight zip of Wan2GP-main
# Excludes model weights, cache, and other large files

$sourceDir = "c:\Users\Mixer\Downloads\Wan2GP-main"
$zipPath = "c:\Users\Mixer\Downloads\Wan2GP-main-lightweight.zip"

# Patterns to exclude (these are the space hogs)
$excludePatterns = @(
    "*.safetensors",
    "*.pt",
    "*.pth",
    "*.ckpt",
    "*.bin",
    "*.pkl",
    "*.whl",
    "*.exe",
    "*.mp4",
    "*.mov",
    "*.mkv",
    "*.zip",
    "*.log",
    "__pycache__",
    ".git",
    "outputs",
    "outputs2",
    "gradio_outputs",
    "settings",
    "cache",
    "*.backup"
)

# Get all files, excluding the patterns
$files = Get-ChildItem -Path $sourceDir -Recurse -File | Where-Object {
    $file = $_
    $exclude = $false
    foreach ($pattern in $excludePatterns) {
        if ($file.Name -like $pattern -or $file.FullName -like "*\$pattern\*") {
            $exclude = $true
            break
        }
    }
    -not $exclude
}

Write-Host "Files to include: $($files.Count)"
Write-Host "Creating zip at: $zipPath"

# Remove existing zip if present
if (Test-Path $zipPath) { Remove-Item $zipPath }

# Create zip using Compress-Archive
$files | Compress-Archive -DestinationPath $zipPath -CompressionLevel Optimal

Write-Host "Done! Zip created at: $zipPath"
Write-Host "Zip size: $([math]::Round((Get-Item $zipPath).Length / 1MB, 2)) MB"
