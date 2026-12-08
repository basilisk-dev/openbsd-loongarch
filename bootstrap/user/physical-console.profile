# Boot-only physical console diagnostic. Never start installation or scan disks.
set +o sh
export PATH=/sbin:/bin:/usr/bin:/usr/sbin:/
export PS1='# '
if [[ -z $DONEPROFILE ]]; then
    DONEPROFILE=YES
    mount -u /dev/rd0a /
    stty newcrt werase ^W intr ^C kill ^U erase ^? status ^T
    echo 'PHYSICAL_DIAG_BEGIN: automatic upgrade and disk probing bypassed'
    arch -s
    sysctl hw.model hw.ncpu hw.ncpuonline hw.disknames
    echo 'PHYSICAL_DIAG_DEVICES_BEGIN'
    dmesg | grep -E 'external interrupts|acpipci.*memory|xhci|ehci|ohci|uhub|uhidev|ukbd|wskbd|umass|^sd[0-9]'
    echo 'PHYSICAL_DIAG_DEVICES_END'
    echo 'PHYSICAL_DIAG_TIMER_BEGIN'
    sleep 2
    echo 'PHYSICAL_DIAG_TIMER_OK: timed sleep returned'
    # Keep reporting progress even if console input never arrives.
    (
        n=0
        while ((n < 12)); do
            sleep 5
            n=$((n + 1))
            echo "PHYSICAL_DIAG_ALIVE: $n"
        done
    ) &
    echo 'BOOT TEST ONLY: every choice below opens Shell; installation disabled.'
    read REPLY?'(I)nstall, (U)pgrade, (A)utoinstall or (S)hell? '
    kill $! 2>/dev/null
    echo 'PHYSICAL_DIAG_INPUT_OK: console read returned'
fi
