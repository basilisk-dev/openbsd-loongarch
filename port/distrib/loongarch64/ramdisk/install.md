#	$OpenBSD: install.md,v 1.10 2023/10/11 17:53:52 kn Exp $
#
#
# Copyright (c) 1996 The NetBSD Foundation, Inc.
# All rights reserved.
#
# This code is derived from software contributed to The NetBSD Foundation
# by Jason R. Thorpe.
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions
# are met:
# 1. Redistributions of source code must retain the above copyright
#    notice, this list of conditions and the following disclaimer.
# 2. Redistributions in binary form must reproduce the above copyright
#    notice, this list of conditions and the following disclaimer in the
#    documentation and/or other materials provided with the distribution.
#
# THIS SOFTWARE IS PROVIDED BY THE NETBSD FOUNDATION, INC. AND CONTRIBUTORS
# ``AS IS'' AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED
# TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR
# PURPOSE ARE DISCLAIMED.  IN NO EVENT SHALL THE REGENTS OR CONTRIBUTORS BE
# LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
# CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
# SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
# INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
# CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
# ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
# POSSIBILITY OF SUCH DAMAGE.
#
#
# machine dependent section of installation/upgrade script.
#

# GPT/EFI boot; softraid boot is not implemented yet.
MDBOOTSR=n
# The LoongArch release installs the SMP-capable kernel as bsd, even on one CPU.
MDKERNEL=GENERIC.MP
NCPU=$(sysctl -n hw.ncpufound)

md_installboot() {
	if ! installboot -r /mnt "$1"; then
		echo "Failed to install EFI boot programs on $1."
		exit 1
	fi
}

md_prep_fdisk() {
	local _disk=$1 _bootpart=

	[[ $_disk == $ROOTDISK ]] && _bootpart="-b 32768"
	while :; do
		fdisk $_disk
		ask "Use (W)hole disk or (E)dit the GPT?" whole
		case $resp in
		[wW]*)
			if ! fdisk -gy $_bootpart $_disk; then
				echo "Failed to create GPT on $_disk."
				return 1
			fi
			;;
		[eE]*)
			echo "Use reinit gpt first if this disk does not have a GPT."
			echo "Create an OpenBSD GPT partition (A6)."
			if [[ $_disk == $ROOTDISK ]]; then
				echo "Also create an EFI System partition (EF), at least 32768 blocks."
			fi
			fdisk -e $_disk || return 1
			if ! disk_has $_disk gpt openbsd; then
				echo "No OpenBSD partition in GPT; try again."
				continue
			fi
			if [[ $_disk == $ROOTDISK ]] && ! disk_has $_disk gpt efisys; then
				echo "No EFI System partition in GPT; try again."
				continue
			fi
			;;
		*) continue ;;
		esac
		return 0
	done
}

md_prep_disklabel() {
	local _disk=$1 _f=/tmp/i/fstab.$1

	md_prep_fdisk $_disk || return 1
	disklabel_autolayout $_disk $_f || return
	if [[ ! -s $_f ]]; then
		disklabel -F $_f -E $_disk || return
	fi
	# installboot addresses the ESP by DUID.  A blank disk has no unique
	# DUID until disklabel writes its label; FAT-only USB media may also
	# have a zero DUID, making preparation before this point ambiguous.
	if [[ $_disk == $ROOTDISK ]] && ! installboot -p $_disk; then
		echo "Failed to prepare the EFI System partition on $_disk."
		return 1
	fi
	return 0
}

md_congrats() {
}

md_consoleinfo() {
	CTTY=console
	DEFCONS=y
	case $CSPEED in
	9600|19200|38400|57600|115200) ;;
	*) CSPEED=115200 ;;
	esac
}
