#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin
export PATH
ifconfig lo0 inet 127.0.0.1 up
ifconfig vio0 inet 10.0.2.15 netmask 255.255.255.0 up
ifconfig vio0
route -n add default 10.0.2.2
route -n get 10.0.2.2
ping -n -c 3 -w 5 10.0.2.2
/bin/network-check "$1"
