#!/bin/sh
set -eu
mkdir -p /root/upgrade-check
dd if=/dev/urandom of=/root/upgrade-check/data bs=1024 count=1024
sha256 /root/upgrade-check/data /etc/fstab /etc/myname /etc/hostname.vio0 /etc/master.passwd > /root/upgrade-check/before.sha256
disklabel sd0 > /root/upgrade-check/before.disklabel
fdisk sd0 > /root/upgrade-check/before.fdisk
echo UPGRADE_FIXTURE_OK
