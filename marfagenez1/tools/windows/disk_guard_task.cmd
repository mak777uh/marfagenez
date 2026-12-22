@echo off
REM Самоочистка диска: клоны-песочницы в /tmp старше часа тишины, дампы падений,
REM гейт-пины. Одно место лога: C:\Users\Admin\disk-guard-cron.log. Каждое
REM срабатывание оставляет строку, чтобы «тихо» отличалось от «не запускалось».
echo === run %date% %time% >> C:\Users\Admin\disk-guard-cron.log
wsl.exe -d Ubuntu -u root -- bash -c "python3 /root/marfagenez/tools/disk_guard.py --clean --quiet 2>&1; echo free-in-wsl: $(df -h / | tail -1 | awk '{print $4}')" >> C:\Users\Admin\disk-guard-cron.log
