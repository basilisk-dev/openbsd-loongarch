/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Initial EFI block adapter for whole-disk OpenBSD labels (512-byte sectors). */
#include <sys/param.h>
#include <sys/stat.h>
#include <sys/disklabel.h>
#include <lib/libsa/stand.h>
#include <lib/libsa/ufs.h>
#include <lib/libsa/ufs2.h>
#include <efi.h>

static EFI_SYSTEM_TABLE *system_table;
static EFI_GUID block_guid = BLOCK_IO_PROTOCOL;
struct disk {
    EFI_BLOCK_IO *io;
    UINT64 start, sectors;
};

void *
alloc(u_int size)
{
    VOID *p = NULL;
    if (EFI_ERROR(system_table->BootServices->AllocatePool(EfiLoaderData, size, &p))) {
        system_table->ConOut->OutputString(system_table->ConOut, L"EFI_LOADER_FAILED: FFS allocation\r\n");
        system_table->RuntimeServices->ResetSystem(EfiResetShutdown, EFI_OUT_OF_RESOURCES, 0, NULL);
        for (;;) {}
    }
    return p;
}

void
free(void *p, u_int size)
{
    (void)size;
    if (p) system_table->BootServices->FreePool(p);
}

void twiddle(void) {}

static int
strategy(void *data, int rw, daddr_t block, size_t size, void *buf, size_t *done)
{
    struct disk *disk = data;
    EFI_STATUS status;
    EFI_PHYSICAL_ADDRESS bounce = 0;
    UINTN pages = (size + 4095) / 4096;
    *done = 0;
    if (rw != F_READ || block < 0 || size == 0 || size % 512 ||
        (UINT64)block > disk->sectors || size / 512 > disk->sectors - block)
        return EIO;
    /* EFI can require alignment greater than libsa's pool buffers provide. */
    status = system_table->BootServices->AllocatePages(AllocateAnyPages,
        EfiLoaderData, pages, &bounce);
    if (EFI_ERROR(status)) return ENOMEM;
    status = disk->io->ReadBlocks(disk->io, disk->io->Media->MediaId,
        disk->start + block, size, (VOID *)(UINTN)bounce);
    if (!EFI_ERROR(status)) {
        memcpy(buf, (VOID *)(UINTN)bounce, size);
        *done = size;
    }
    system_table->BootServices->FreePages(bounce, pages);
    return EFI_ERROR(status) ? EIO : 0;
}

static struct devsw device = { .dv_name = "efi", .dv_strategy = strategy };

EFI_STATUS
efi_read_ffs_kernel(EFI_SYSTEM_TABLE *system, VOID **buffer, UINTN *size)
{
    EFI_HANDLE *handles;
    EFI_STATUS status;
    UINTN count, i;
    EFI_BLOCK_IO *io;
    struct disk disk;
    struct disklabel label;
    struct open_file file;
    struct stat sb;
    size_t done, residual;
    UINT8 sector[512];
    int error, ffs2;
    system_table = system;
    /* Firmware may connect only its selected ESP. Discover other disks before
     * looking for /bsd; recursively connect the currently known controllers. */
    status = system->BootServices->LocateHandleBuffer(AllHandles, NULL,
        NULL, &count, &handles);
    if (EFI_ERROR(status)) return status;
    for (i = 0; i < count; i++)
        system->BootServices->ConnectController(handles[i], NULL, NULL, TRUE);
    system->BootServices->FreePool(handles);
    status = system->BootServices->LocateHandleBuffer(ByProtocol, &block_guid,
        NULL, &count, &handles);
    if (EFI_ERROR(status)) return status;
    status = EFI_NOT_FOUND;
    for (i = 0; i < count; i++) {
        if (EFI_ERROR(system->BootServices->HandleProtocol(handles[i], &block_guid,
            (VOID **)&io)) || !io->Media->MediaPresent || io->Media->LogicalPartition ||
            io->Media->BlockSize != 512 || io->Media->IoAlign > 4096 ||
            io->Media->LastBlock == (UINT64)-1) continue;
        disk.io = io; disk.start = 0; disk.sectors = io->Media->LastBlock + 1;
        if (strategy(&disk, F_READ, LABELSECTOR, sizeof(sector), sector, &done)) continue;
        memset(&label, 0, sizeof(label));
        memcpy(&label, sector + LABELOFFSET, sizeof(sector) - LABELOFFSET);
        if (label.d_magic != DISKMAGIC || label.d_magic2 != DISKMAGIC ||
            label.d_npartitions == 0 || label.d_npartitions > MAXPARTITIONS ||
            label.d_secsize != 512 || dkcksum(&label) ||
            label.d_partitions[0].p_fstype != FS_BSDFFS) continue;
        disk.start = DL_GETPOFFSET(&label.d_partitions[0]);
        if (disk.start >= disk.sectors ||
            DL_GETPSIZE(&label.d_partitions[0]) > disk.sectors - disk.start) continue;
        disk.sectors = DL_GETPSIZE(&label.d_partitions[0]);
        memset(&file, 0, sizeof(file));
        file.f_flags = F_READ; file.f_dev = &device; file.f_devdata = &disk;
        ffs2 = 0;
        error = ufs_open("/bsd", &file);
        if (error) { ffs2 = 1; error = ufs2_open("/bsd", &file); }
        if (error) continue;
        error = ffs2 ? ufs2_stat(&file, &sb) : ufs_stat(&file, &sb);
        if (!error && S_ISREG(sb.st_mode) && sb.st_size >= 64 && sb.st_size <= 64 * 1024 * 1024) {
            *size = sb.st_size;
            *buffer = alloc(*size);
            error = ffs2 ? ufs2_read(&file, *buffer, *size, &residual) :
                ufs_read(&file, *buffer, *size, &residual);
            if (!error && residual == 0) status = EFI_SUCCESS;
            else { free(*buffer, *size); *buffer = NULL; status = EFI_DEVICE_ERROR; }
        } else status = EFI_LOAD_ERROR;
        if (ffs2) ufs2_close(&file); else ufs_close(&file);
        break;
    }
    system->BootServices->FreePool(handles);
    return status;
}
