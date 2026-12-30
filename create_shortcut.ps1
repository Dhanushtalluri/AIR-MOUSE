$ws = New-Object -ComObject WScript.Shell
$desktopPath = [Environment]::GetFolderPath("Desktop")
$shortcutPath = Join-Path $desktopPath "AIR Mouse.lnk"
$sc = $ws.CreateShortcut($shortcutPath)
$sc.TargetPath = "D:\AIR mouse\run_air_mouse.bat"
$sc.WorkingDirectory = "D:\AIR mouse"
$sc.Description = "Launch AI Gesture Mouse"
$sc.Save()
Write-Host "Desktop shortcut created at: $shortcutPath"
