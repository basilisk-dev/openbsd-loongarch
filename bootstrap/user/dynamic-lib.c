/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
volatile int shared_value = 19;
static int private_value = 7;
static int *volatile relative_pointer = &private_value;
volatile int *symbol_pointer = &shared_value;
_Thread_local int shared_tls = 11;
__attribute__((constructor)) static void prepare(void) { shared_value += 3; }
int shared_function(int x) {
    return x + *symbol_pointer + *relative_pointer + shared_tls++;
}
