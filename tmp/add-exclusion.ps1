Add-MpPreference -ExclusionPath 'C:\Users\27833\AppData\Local\Temp\pytest-of-27833'
Get-MpPreference | Select-Object -ExpandProperty ExclusionPath | Out-File -Encoding utf8 'C:\fengjunhuii\mloop\mloop\tmp\excl-result.txt'
