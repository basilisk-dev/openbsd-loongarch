#	$OpenBSD: Makefile.inc,v 1.2 2021/05/04 04:26:00 drahn Exp $
.include <bsd.own.mk>

# Suppress DWARF2 warnings
DEBUG?= -gdwarf-4


# Errors are handled inline by SYS.h; no separate cerror object is required.
CERROR=
SRCS_loongarch64=
