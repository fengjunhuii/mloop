& 'C:\Program Files\Python312\python.exe' -m pip install -e 'C:\fengjunhuii\mloop\mloop' 2>&1 | Out-File -Encoding utf8 'C:\fengjunhuii\mloop\mloop\tmp\sys-install-result.txt'
& 'C:\Program Files\Python312\python.exe' -I -c "import mloop.mcp; print('SYSTEM -I import OK')" 2>&1 | Out-File -Append -Encoding utf8 'C:\fengjunhuii\mloop\mloop\tmp\sys-install-result.txt'
