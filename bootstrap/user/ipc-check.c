/* Exercise shared mappings, System V IPC and FIFO communication across fork. */
#include <sys/types.h>
#include <sys/ipc.h>
#include <sys/msg.h>
#include <sys/sem.h>
#include <sys/shm.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <err.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int shmid = -1, semid = -1, msgid = -1;
static char directory[] = "/tmp/loong-ipc.XXXXXXXX";
static char fifo[128];
static void
cleanup(void)
{
	if (shmid != -1) shmctl(shmid, IPC_RMID, NULL);
	if (semid != -1) semctl(semid, 0, IPC_RMID);
	if (msgid != -1) msgctl(msgid, IPC_RMID, NULL);
	if (fifo[0]) unlink(fifo);
	rmdir(directory);
}
static void
reap(pid_t child)
{
	int status;
	if (waitpid(child, &status, 0) != child || !WIFEXITED(status) || WEXITSTATUS(status))
		errx(1, "child failed");
}
int
main(void)
{
	struct { long type; uint64_t value; } message = {7, 0};
	struct sembuf take = {0, -1, SEM_UNDO}, nowait = {0, -1, IPC_NOWAIT};
	struct shmid_ds info;
	union semun arg = { .val = 1 };
	unsigned char sent[4096], received[4096];
	uint64_t *shared;
	pid_t child;
	int fd;
	size_t size = 2 * getpagesize(), offset;
	ssize_t n;

	alarm(20);
	atexit(cleanup);
	if ((shmid = shmget(IPC_PRIVATE, size, IPC_CREAT | 0600)) == -1) err(1, "shmget");
	if ((shared = shmat(shmid, NULL, 0)) == (void *)-1) err(1, "shmat");
	for (offset = 0; offset < size / sizeof(*shared); offset++)
		if (shared[offset]) errx(1, "new shared segment not zeroed");
	if ((semid = semget(IPC_PRIVATE, 1, IPC_CREAT | 0600)) == -1) err(1, "semget");
	if (semctl(semid, 0, SETVAL, arg) == -1) err(1, "semctl SETVAL");
	if ((msgid = msgget(IPC_PRIVATE, IPC_CREAT | 0600)) == -1) err(1, "msgget");
	if ((child = fork()) == -1) err(1, "fork");
	if (!child) {
		if (semop(semid, &take, 1) == -1) _exit(2);
		shared[0] = UINT64_C(0x123456789abcdef0);
		shared[size / sizeof(*shared) - 1] = ~shared[0];
		message.value = shared[0];
		if (msgsnd(msgid, &message, sizeof(message.value), 0) == -1) _exit(3);
		if (shmdt(shared) == -1) _exit(4);
		_exit(0);
	}
	if (msgrcv(msgid, &message, sizeof(message.value), 7, 0) != sizeof(message.value)) err(1, "msgrcv");
	reap(child);
	if (message.value != UINT64_C(0x123456789abcdef0) || shared[0] != message.value ||
	    shared[size / sizeof(*shared) - 1] != ~message.value) errx(1, "shared page contents");
	if (semctl(semid, 0, GETVAL) != 1) errx(1, "SEM_UNDO did not restore value");
	if (semop(semid, &nowait, 1) == -1) err(1, "semop take");
	if (semop(semid, &nowait, 1) != -1 || errno != EAGAIN) errx(1, "semaphore nonblocking result");
	if (msgrcv(msgid, &message, sizeof(message.value), 7, IPC_NOWAIT) != -1 || errno != ENOMSG)
		errx(1, "empty message queue result");
	if (shmctl(shmid, IPC_STAT, &info) == -1 || info.shm_nattch != 1) errx(1, "shared attachment count");
	if (shmctl(shmid, IPC_RMID, NULL) == -1) err(1, "shmctl IPC_RMID");
	shmid = -1;
	if (shared[0] != message.value || shmdt(shared) == -1) errx(1, "removed segment attachment");
	puts("SYSV_IPC_OK: shared pages, typed messages, SEM_UNDO and nonblocking errors");

	if (!mkdtemp(directory)) err(1, "mkdtemp");
	snprintf(fifo, sizeof(fifo), "%s/channel", directory);
	if (mkfifo(fifo, 0600) == -1) err(1, "mkfifo");
	for (offset = 0; offset < sizeof(sent); offset++) sent[offset] = (offset * 37) & 255;
	if ((child = fork()) == -1) err(1, "fork FIFO");
	if (!child) {
		if ((fd = open(fifo, O_WRONLY)) == -1) _exit(5);
		for (offset = 0; offset < sizeof(sent); offset += n) {
			n = write(fd, sent + offset, sizeof(sent) - offset);
			if (n <= 0) _exit(6);
		}
		close(fd);
		_exit(0);
	}
	if ((fd = open(fifo, O_RDONLY)) == -1) err(1, "open FIFO");
	for (offset = 0; offset < sizeof(received); offset += n) {
		n = read(fd, received + offset, sizeof(received) - offset);
		if (n <= 0) errx(1, "short FIFO read");
	}
	if (memcmp(sent, received, sizeof(sent)) || read(fd, received, 1) != 0) errx(1, "FIFO contents/EOF");
	close(fd);
	reap(child);
	puts("FIFO_OK: named pipe transfer across fork and EOF");
	return 0;
}
