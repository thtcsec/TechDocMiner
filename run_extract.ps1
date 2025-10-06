param([string]$InZip = "training_input.zip")
$OutZip = $InZip -replace "input\.zip$", "output.zip"
python .\main.py --task extract --in $InZip --out $OutZip
Write-Host ">> Done: $OutZip"
