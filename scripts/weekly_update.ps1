# WHAT: the weekly job Windows Task Scheduler runs: `uv run hammer update`, with its output saved to a log file.
# WHY: new races appear on the website without anyone typing a command.
# SET UP ONCE (already done on Alan's PC): see docs/STUDY_GUIDE.md, "Adding new races".
# SAFE TO CHANGE: the log folder.

Set-Location (Split-Path $PSScriptRoot -Parent)                      # Go to the project folder (the parent of scripts/).
New-Item -ItemType Directory -Force data/logs | Out-Null             # Make the log folder if it is missing.
$log = "data/logs/update-$(Get-Date -Format yyyy-MM-dd).log"         # One log file per run, named by date.
uv run hammer update *>&1 | Out-File -FilePath $log -Encoding utf8  # Run the update; save everything it prints.
