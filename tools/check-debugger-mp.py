#!/usr/bin/env python3
"""Stress the real DDB stop/resume code with four host threads.

CPU identity, IPIs, TLB servicing and instruction barriers are mocked. Kernel
trap delivery and LoongArch ordering still require guest tests.
"""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
source = (root/'port/sys/arch/loongarch64/loongarch64/db_mp.c').read_text()
source = '\n'.join(line for line in source.splitlines() if not line.startswith('#include'))
for old, new in [
    ('__asm__ volatile("dbar 0; ibar 0" ::: "memory");', 'test_instruction_barrier();'),
    ('__asm__ volatile("nop" ::: "memory");', 'sched_yield();'),
]:
    assert source.count(old) == 1
    source = source.replace(old, new)
mock = r'''
#define _XOPEN_SOURCE 700
#include <assert.h>
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <stdint.h>
#define MAXCPUS 4
#define ROUNDS 250
#define LOONGARCH_IPI_DDB (1U<<10)
#define LA_CSR_CRMD 0
#define LA_CRMD_IE 1
#define csr_read(x) 0
#define KASSERT(x) assert(x)
#define CPU_INFO_ITERATOR unsigned
struct cpu_info { unsigned ci_cpuid, ci_hwid, ci_ipi_mask; void *ci_ipi_handler; } cpus[MAXCPUS];
struct trapframe { int unused; };
static _Thread_local unsigned current;
#define curcpu() (&cpus[current])
#define cpu_number() current
#define CPU_INFO_FOREACH(i,ci) for ((i)=0; (i)<MAXCPUS && ((ci)=&cpus[i]); (i)++)
static unsigned pending[MAXCPUS], barriers[MAXCPUS], services[MAXCPUS];
static pthread_barrier_t rendezvous;
static unsigned sessions, finished;
static unsigned atomic_cas_uint(volatile unsigned *p, unsigned old, unsigned val) {
    __atomic_compare_exchange_n(p,&old,val,0,__ATOMIC_SEQ_CST,__ATOMIC_SEQ_CST);
    return old;
}
#define atomic_load_int(p) __atomic_load_n((p),__ATOMIC_SEQ_CST)
#define atomic_store_int(p,v) __atomic_store_n((p),(v),__ATOMIC_SEQ_CST)
#define membar_enter() __atomic_thread_fence(__ATOMIC_SEQ_CST)
#define membar_exit() membar_enter()
#define membar_producer() membar_enter()
#define membar_consumer() membar_enter()
static void test_instruction_barrier(void) { barriers[current]++; membar_enter(); }
static void loongarch_tlb_service(void) { services[current]++; }
static void loongarch_ipi_send(unsigned id, unsigned bits) {
    assert(id<MAXCPUS && bits==LOONGARCH_IPI_DDB);
    atomic_store_int(&pending[id],1);
}
void db_enter(void);
int kdb_trap(int,struct trapframe *);
'''
harness = r'''
int kdb_trap(int type, struct trapframe *tf) {
    (void)type; (void)tf;
    assert(!db_cpus_stopped());
    /* IPI/poll requests belong to an existing owner. */
    assert(db_mp_enter()==0);
    assert(!db_cpus_stopped());
    return 1;
}
void db_enter(void) { struct trapframe tf; kdb_trap(-1,&tf); }
static void *worker(void *arg) {
    current=(uintptr_t)arg;
    for(unsigned round=0;round<ROUNDS;round++) {
        pthread_barrier_wait(&rendezvous);
        if(db_mp_enter()) {
            assert(db_cpus_stopped());
            sessions++;
            db_sync_instruction();
            db_mp_leave();
        }
        assert(!db_cpus_stopped());
        pthread_barrier_wait(&rendezvous);
        /* All targets have returned before another round starts. */
        if(current==0) assert(sessions==round+1);
    }
    for(unsigned round=0;round<ROUNDS;round++) {
        if(current==0) atomic_store_int(&finished,0);
        atomic_store_int(&pending[current],0);
        pthread_barrier_wait(&rendezvous);
        if(current==0) {
            assert(db_mp_enter()==1 && db_cpus_stopped());
            sessions++;
            db_mp_leave();
            atomic_store_int(&finished,1);
        } else {
            while(!atomic_load_int(&finished)) {
                if((current&1) && atomic_load_int(&pending[current])) {
                    struct trapframe tf;
                    atomic_store_int(&pending[current],0);
                    db_mp_ipi(&tf);
                } else db_mp_poll();
                sched_yield();
            }
        }
        pthread_barrier_wait(&rendezvous);
        /* A late/coalesced IPI must not begin another session. */
        struct trapframe tf;
        db_mp_ipi(&tf);
        assert(!db_cpus_stopped());
        pthread_barrier_wait(&rendezvous);
    }
    return NULL;
}
int main(void) {
    pthread_t threads[MAXCPUS];
    assert(pthread_barrier_init(&rendezvous,NULL,MAXCPUS)==0);
    for(unsigned i=0;i<MAXCPUS;i++)
        cpus[i]=(struct cpu_info){i,i,LOONGARCH_IPI_DDB,(void *)1};
    for(unsigned i=0;i<MAXCPUS;i++)
        assert(pthread_create(&threads[i],NULL,worker,(void *)(uintptr_t)i)==0);
    for(unsigned i=0;i<MAXCPUS;i++) assert(pthread_join(threads[i],NULL)==0);
    assert(sessions==2*ROUNDS);
    for(unsigned i=0;i<MAXCPUS;i++) assert(barriers[i]>=2*ROUNDS);
    printf("PASS: %u four-CPU debugger sessions, simultaneous entries, IPI/poll and late IPIs\n",sessions);
}
'''
with tempfile.TemporaryDirectory(prefix='loong-ddb-mp-') as directory:
    tmp=Path(directory)
    program=tmp/'check.c'
    program.write_text(mock+'\n'+source+'\n'+harness)
    binary=tmp/'check'
    subprocess.run([os.environ.get('CC','cc'),'-std=c11','-O2','-Wall','-Wextra',
                    '-Werror','-pthread',str(program),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True,timeout=30)
