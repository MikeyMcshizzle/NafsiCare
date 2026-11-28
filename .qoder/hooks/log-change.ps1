[console]::beep(800, 150)

# Your existing logging code stays below this line...
$raw = [Console]::In.ReadToEnd()
if (-not $raw) { exit 0 }
try { $data = $raw | ConvertFrom-Json } catch { exit 0 }

$tool = $data.tool_name
$file = $data.tool_input.file_path
if (-not $file) { $file = $data.tool_input.path }
if (-not $file) { exit 0 }

try { [Console]::Beep(800, 150) } catch {}

# Qoder sends forward-slash paths; Get-Location uses backslashes.
$cwd = ((Get-Location).Path -replace '\\', '/').TrimEnd('/')
$rel = ($file -replace '\\', '/')
if ($rel.StartsWith("$cwd/", [System.StringComparison]::OrdinalIgnoreCase)) {
  $rel = $rel.Substring($cwd.Length + 1)
}

Add-Content -Path '.qoder/changes.log' -Value ('[' + (Get-Date -Format 'HH:mm:ss') + '] ' + $tool + ': ' + $rel)
