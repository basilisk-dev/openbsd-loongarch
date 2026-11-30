#!/bin/sh
set -eu
PATH=/tmp/native-tools/usr/bin:/bin:/sbin:/usr/bin:/usr/sbin
export PATH
mount -u -w /
ulimit -d 786432
pwd_mkdb -p /etc/master.passwd
export MAKECONF=/etc/toolchain-mk.conf
mkdir -p /tmp/native-tools/usr/bin
/usr/bin/lex --version
for name in yacc tsort awk m4 lex; do
    cd /usr/src/usr.bin/$name
    make -j 2 all
    make -q "$name"
    make DESTDIR=/tmp/native-tools install
    # Release lex invokes /usr/bin/m4, so replace the seed at that path too.
    if test "$name" = m4; then
        cp /tmp/native-tools/usr/bin/m4 /usr/bin/m4
    fi
done
# Remove generated sources and close the bootstrap cycle with native tools.
for name in m4 lex; do
    cd /usr/src/usr.bin/$name
    make clean
    make -j 2 all
    make DESTDIR=/tmp/native-tools install
    if test "$name" = m4; then
        cp /tmp/native-tools/usr/bin/m4 /usr/bin/m4
    fi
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
cat > /tmp/macros.m4 <<'MACROS'
define(`answer', `eval(19 + 23)')dnl
answer
MACROS
test "$(m4 /tmp/macros.m4)" = 42
cat > /tmp/scanner.l <<'SCANNER'
%option noyywrap
%{
#include <stdio.h>
#include <stdlib.h>
static int sum;
%}
%%
[0-9]+ { sum += atoi(yytext); }
[ \t\n]+ ;
. { return 1; }
%%
int main(void) { if (yylex() || sum != 42) return 1; puts("LEX_OK: generated scanner executed"); return 0; }
SCANNER
lex -o/tmp/scanner.c /tmp/scanner.l
cc -O2 /tmp/scanner.c -o /tmp/scanner
printf '19 23\n' | /tmp/scanner
printf 'GENERATORS_OK: native m4 and lex regenerate their sources\n'
sync
printf 'BUILD_TOOLS_OK: native yacc, tsort, awk, m4 and lex builds\n'
