#!/bin/sh
set -eu
PATH=/tmp/native-tools/usr/bin:/bin:/sbin:/usr/bin:/usr/sbin
export PATH
mount -u -w /
ulimit -d 786432
pwd_mkdb -p /etc/master.passwd
export MAKECONF=/etc/toolchain-mk.conf
mkdir -p /tmp/native-tools/usr/bin
for name in yacc tsort awk; do
    cd /usr/src/usr.bin/$name
    make -j 2 all
    make -q "$name"
    make DESTDIR=/tmp/native-tools install
done
cd /
test "$(command -v yacc)" = /tmp/native-tools/usr/bin/yacc
test "$(command -v awk)" = /tmp/native-tools/usr/bin/awk
printf 'parse compile\ncompile link\nlink install\n' | tsort > /tmp/order
printf 'parse\ncompile\nlink\ninstall\n' > /tmp/expected-order
cmp /tmp/order /tmp/expected-order
printf 'alpha 3\nbeta 7\nalpha 2\n' | awk '
{ sum[$1] += $2; total += $2 }
END { if (sum["alpha"] != 5 || sum["beta"] != 7 || total != 12) exit 1;
      print "AWK_OK: associative arrays and numeric aggregation" }'
# Exercise the newly built yacc on a grammar independent of awk's own parser.
cat > /tmp/parser.y <<'GRAMMAR'
%{
#include <stdio.h>
int yylex(void);
void yyerror(const char *);
%}
%token NUMBER
%%
input: NUMBER '+' NUMBER { if ($1 + $3 != 42) YYABORT; };
%%
static int step;
int yylex(void) {
    switch (step++) {
    case 0: yylval = 19; return NUMBER;
    case 1: return '+';
    case 2: yylval = 23; return NUMBER;
    default: return 0;
    }
}
void yyerror(const char *s) { fprintf(stderr, "%s\n", s); }
int main(void) { return yyparse(); }
GRAMMAR
yacc -d -o /tmp/parser.c /tmp/parser.y
cc -O2 /tmp/parser.c -o /tmp/parser
/tmp/parser
printf 'YACC_OK: generated, compiled and executed an independent parser\n'
sync
printf 'BUILD_TOOLS_OK: native yacc, tsort and generated awk build\n'
