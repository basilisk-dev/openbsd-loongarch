#!/bin/sh
set -eu
sha256 /root/upgrade-check/data /etc/fstab /etc/myname /etc/hostname.vio0 /etc/master.passwd > /root/upgrade-check/after.sha256
cmp /root/upgrade-check/before.sha256 /root/upgrade-check/after.sha256
disklabel sd0 > /root/upgrade-check/after.disklabel
cmp /root/upgrade-check/before.disklabel /root/upgrade-check/after.disklabel
fdisk sd0 > /root/upgrade-check/after.fdisk
cmp /root/upgrade-check/before.fdisk /root/upgrade-check/after.fdisk
echo UPGRADE_PRESERVATION_OK
