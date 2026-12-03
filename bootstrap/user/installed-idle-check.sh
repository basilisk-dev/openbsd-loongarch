set -eu
version=$(sysctl -n kern.osversion)
test "${version%#*}" = GENERIC.MP
test "$(sysctl -n hw.ncpuonline)" -eq 4
tries=0
while pgrep -f '^(/bin/ksh )?/usr/libexec/reorder_kernel$' >/dev/null; do
    tries=$((tries+1)); test "$tries" -lt 300; sleep 1
done
ps -ax -o pid,ppid,stat,%cpu,time,command
vmstat -i
vmstat 1 3
echo INSTALLED_IDLE_READY
sleep 30
echo INSTALLED_IDLE_DONE
vmstat 1 3
vmstat -i
ps -ax -o pid,ppid,stat,%cpu,time,command
