# Creates a small assistant folder and opens a dashboard each time you sign in to Windows.
# Safe to run again: it never overwrites your notes.

$name = "Nova"   # change this to rename your assistant
$dir = Join-Path $HOME $name.ToLower()
$startup = [Environment]::GetFolderPath("Startup")

# Move over from the earlier "Jarvis" version, if you ran it
$old = Join-Path $HOME "jarvis"
if (($name -ne "Jarvis") -and (Test-Path $old) -and -not (Test-Path $dir)) { Move-Item $old $dir }
if ($name -ne "Jarvis") { Remove-Item (Join-Path $startup "Jarvis.lnk") -ErrorAction SilentlyContinue }
New-Item -ItemType Directory -Force -Path $dir | Out-Null

function New-Note($name, $text) {
    $path = Join-Path $dir $name
    if (-not (Test-Path $path)) { Set-Content -Path $path -Value $text -Encoding UTF8 }
}

New-Note ".gitignore" @'
.env
*.key
'@

New-Note "goals.md" @'
# Long-term goals
- GSoC 2027
- Get strong at backend systems
- Contribute meaningfully to my hackathon team (January)
- Learn LangGraph and agentic workflows
'@

New-Note "today.md" @'
# Today
- [ ] Understand tool calling, agents, structured outputs, RAG
- [ ] Write one Python function and have an LLM call it
- [ ] Ask teammates: which tools, what theme?
'@

New-Note "AGENTS.md" @'
You are my planning assistant. goals.md holds long-term goals, today.md holds today's tasks.
When asked to plan the day: read both, carry over unfinished tasks,
propose at most 3 tasks, and edit today.md only after I agree.
'@

# The dashboard itself (rewritten on each setup run)
$dashboard = @'
Clear-Host
$h = (Get-Date).Hour
$hello = if ($h -lt 12) { "Good morning" } elseif ($h -lt 17) { "Good afternoon" } else { "Good evening" }
Write-Host "$hello. I am __NAME__. $(Get-Date -Format 'dddd, dd MMMM')" -ForegroundColor Cyan
$days = ([datetime]'2027-01-04' - (Get-Date).Date).Days
if ($days -ge 0) { Write-Host "Days to hackathon: $days" -ForegroundColor Yellow }
Write-Host ""
Get-Content (Join-Path $PSScriptRoot "today.md")
Write-Host ""
Get-Content (Join-Path $PSScriptRoot "goals.md")
Write-Host ""
Write-Host "Type 'agy' to plan your day, or 'notepad today.md' to edit." -ForegroundColor DarkGray
Set-Location $PSScriptRoot
'@
Set-Content -Path (Join-Path $dir "dashboard.ps1") -Encoding UTF8 -Value $dashboard.Replace("__NAME__", $name)

# Run the dashboard at sign-in
$link = Join-Path $startup "$name.lnk"
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$s.TargetPath = "powershell.exe"
$s.Arguments = "-NoExit -ExecutionPolicy Bypass -File `"$dir\dashboard.ps1`""
$s.WorkingDirectory = $dir
$s.Save()

Write-Host "Done. Folder: $dir"
