/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* EFI block adapter for whole-disk and GPT-contained OpenBSD labels (512-byte sectors). */
#include <sys/param.h>
#include <sys/stat.h>
#include <sys/disklabel.h>
#include <lib/libsa/stand.h>
#include <lib/libsa/ufs.h>
#include <lib/libsa/ufs2.h>
#include <efi.h>
#include "loader.h"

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

/* Locate the containing OpenBSD partition; disklabel offsets remain absolute. */
static int
label_container(struct disk *disk, UINT64 *first, UINT64 *last)
{
    UINT8 sector[512], *table;
    struct gpt_header gh;
    struct gpt_partition gp;
    UINT32 checksum, saved;
    UINT64 bytes, rounded, i;
    size_t done;
    int found = 0, error = EINVAL;
    static const UINT8 openbsd[16] = {
        0xa0, 0xc7, 0x4c, 0x82, 0xa8, 0x36, 0xe3, 0x11,
        0x89, 0x0a, 0x95, 0x25, 0x19, 0xad, 0x3f, 0x61
    };
    *first = 0; *last = disk->sectors - 1;
    if (strategy(disk, F_READ, 1, sizeof(sector), sector, &done)) return EIO;
    memcpy(&gh, sector, sizeof(gh));
    if (gh.gh_sig != GPTSIGNATURE) return 0; /* whole-disk label */
    if (gh.gh_rev != GPTREVISION || gh.gh_size < GPTMINHDRSIZE ||
        gh.gh_size > sizeof(sector) || gh.gh_rsvd || gh.gh_lba_self != 1 ||
        gh.gh_lba_alt != disk->sectors - 1 ||
        gh.gh_lba_start > gh.gh_lba_end || gh.gh_lba_end >= gh.gh_lba_alt ||
        gh.gh_part_num == 0 || gh.gh_part_num > 4096 ||
        gh.gh_part_size < sizeof(gp) || gh.gh_part_size > 4096 ||
        (gh.gh_part_size & (gh.gh_part_size - 1))) return EINVAL;
    saved = gh.gh_csum;
    memset(sector + __builtin_offsetof(struct gpt_header, gh_csum), 0, sizeof(saved));
    if (EFI_ERROR(system_table->BootServices->CalculateCrc32(sector, gh.gh_size,
        &checksum)) || checksum != saved) return EINVAL;
    bytes = (UINT64)gh.gh_part_num * gh.gh_part_size;
    rounded = (bytes + 511) & ~511ULL;
    if (bytes > 1024 * 1024 || gh.gh_part_lba < 2 ||
        gh.gh_part_lba >= gh.gh_lba_start ||
        rounded / 512 > gh.gh_lba_start - gh.gh_part_lba) return EINVAL;
    table = alloc(rounded);
    if (strategy(disk, F_READ, gh.gh_part_lba, rounded, table, &done)) goto out;
    if (EFI_ERROR(system_table->BootServices->CalculateCrc32(table, bytes,
        &checksum)) || checksum != gh.gh_part_csum) goto out;
    for (i = 0; i < gh.gh_part_num; i++) {
        memcpy(&gp, table + i * gh.gh_part_size, sizeof(gp));
        if (memcmp(&gp.gp_type, openbsd, sizeof(openbsd))) continue;
        if (found++ || gp.gp_lba_start < gh.gh_lba_start ||
            gp.gp_lba_end > gh.gh_lba_end || gp.gp_lba_start >= gp.gp_lba_end) goto out;
        *first = gp.gp_lba_start; *last = gp.gp_lba_end;
    }
    if (!found) goto out;
    for (i = 0; i < gh.gh_part_num; i++) {
        static const UINT8 empty[16];
        memcpy(&gp, table + i * gh.gh_part_size, sizeof(gp));
        if (!memcmp(&gp.gp_type, empty, sizeof(empty)) ||
            !memcmp(&gp.gp_type, openbsd, sizeof(openbsd))) continue;
        if (gp.gp_lba_start > gp.gp_lba_end || gp.gp_lba_start < gh.gh_lba_start ||
            gp.gp_lba_end > gh.gh_lba_end ||
            (gp.gp_lba_start <= *last && gp.gp_lba_end >= *first)) goto out;
    }
    error = 0;
out:
    free(table, rounded);
    return error;
}

static struct devsw device = { .dv_name = "efi", .dv_strategy = strategy };

/* Compare whole-disk and loaded-image device paths at node boundaries. */
static int
boot_disk_path(EFI_DEVICE_PATH *disk, EFI_DEVICE_PATH *boot)
{
    UINTN used = 0, length, other;
    while (used <= 4096 - sizeof(*disk)) {
        length = DevicePathNodeLength(disk);
        other = DevicePathNodeLength(boot);
        if (length < sizeof(*disk) || other < sizeof(*boot) ||
            length > 4096 - used || other > 4096 - used) return 0;
        if (IsDevicePathEnd(disk)) return used != 0 && length == sizeof(*disk);
        if (IsDevicePathEnd(boot) || length != other || memcmp(disk, boot, length)) return 0;
        used += length;
        disk = NextDevicePathNode(disk);
        boot = NextDevicePathNode(boot);
    }
    return 0;
}

EFI_STATUS
efi_read_ffs_kernel(EFI_SYSTEM_TABLE *system, EFI_HANDLE image, VOID **buffer, UINTN *size,
    UINT8 bootduid[8], int preferred_only)
{
    EFI_HANDLE *handles, temporary, preferred = NULL;
    EFI_LOADED_IMAGE *loaded;
    EFI_DEVICE_PATH *bootpath = NULL, *diskpath;
    EFI_GUID loaded_guid = LOADED_IMAGE_PROTOCOL;
    EFI_GUID path_guid = DEVICE_PATH_PROTOCOL;
    EFI_STATUS status;
    UINTN count, i;
    UINT64 first, last;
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
    /* Prefer /bsd on the disk from which firmware loaded this executable.
     * Other disks remain a fallback for the separate-ESP development setup. */
    if (!EFI_ERROR(system->BootServices->HandleProtocol(image, &loaded_guid,
        (VOID **)&loaded)))
        if (EFI_ERROR(system->BootServices->HandleProtocol(loaded->DeviceHandle, &path_guid,
            (VOID **)&bootpath))) bootpath = NULL;
    if (bootpath) {
        for (i = 0; i < count; i++) {
            if (EFI_ERROR(system->BootServices->HandleProtocol(handles[i], &block_guid,
                (VOID **)&io)) || io->Media->LogicalPartition) continue;
            if (EFI_ERROR(system->BootServices->HandleProtocol(handles[i], &path_guid,
                (VOID **)&diskpath)) || !boot_disk_path(diskpath, bootpath)) continue;
            temporary = handles[0]; handles[0] = handles[i]; handles[i] = temporary;
            preferred = handles[0];
            system->ConOut->OutputString(system->ConOut,
                L"EFI_BOOT_DISK: preferred firmware device\r\n");
            break;
        }
    }
    status = EFI_NOT_FOUND;
    for (i = 0; i < count; i++) {
        if (preferred_only && handles[i] != preferred) continue;
        if (EFI_ERROR(system->BootServices->HandleProtocol(handles[i], &block_guid,
            (VOID **)&io)) || !io->Media->MediaPresent || io->Media->LogicalPartition ||
            io->Media->BlockSize != 512 || io->Media->IoAlign > 4096 ||
            io->Media->LastBlock == (UINT64)-1) continue;
        disk.io = io; disk.start = 0; disk.sectors = io->Media->LastBlock + 1;
        error = label_container(&disk, &first, &last);
        if (error) {
            if (error == EINVAL)
                system->ConOut->OutputString(system->ConOut,
                    L"EFI_GPT_REJECTED: invalid partition metadata\r\n");
            continue;
        }
        if (strategy(&disk, F_READ, first + LABELSECTOR, sizeof(sector), sector, &done)) continue;
        memset(&label, 0, sizeof(label));
        memcpy(&label, sector + LABELOFFSET, sizeof(sector) - LABELOFFSET);
        if (label.d_magic != DISKMAGIC || label.d_magic2 != DISKMAGIC ||
            label.d_npartitions == 0 || label.d_npartitions > MAXPARTITIONS ||
            label.d_secsize != 512 || dkcksum(&label) ||
            label.d_partitions[0].p_fstype != FS_BSDFFS) continue;
        disk.start = DL_GETPOFFSET(&label.d_partitions[0]);
        if (disk.start < first || disk.start > last ||
            DL_GETPSIZE(&label.d_partitions[0]) > last - disk.start + 1) continue;
        disk.sectors = DL_GETPSIZE(&label.d_partitions[0]);
        memset(&file, 0, sizeof(file));
        file.f_flags = F_READ; file.f_dev = &device; file.f_devdata = &disk;
        ffs2 = 0;
        error = ufs_open("/bsd", &file);
        if (error) { ffs2 = 1; error = ufs2_open("/bsd", &file); }
        if (error) continue;
        error = ffs2 ? ufs2_stat(&file, &sb) : ufs_stat(&file, &sb);
        if (!error && S_ISREG(sb.st_mode) && sb.st_size >= 64 && sb.st_size <= EFI_KERNEL_FILE_MAX) {
            *size = sb.st_size;
            *buffer = alloc(*size);
            error = ffs2 ? ufs2_read(&file, *buffer, *size, &residual) :
                ufs_read(&file, *buffer, *size, &residual);
            if (!error && residual == 0) {
                system->ConOut->OutputString(system->ConOut, ffs2 ?
                    L"EFI_FFS_FORMAT: FFS2\r\n" : L"EFI_FFS_FORMAT: FFS1\r\n");
                memcpy(bootduid, label.d_uid, sizeof(label.d_uid));
                status = EFI_SUCCESS;
            }
            else { free(*buffer, *size); *buffer = NULL; status = EFI_DEVICE_ERROR; }
        } else status = EFI_LOAD_ERROR;
        if (ffs2) ufs2_close(&file); else ufs_close(&file);
        break;
    }
    system->BootServices->FreePool(handles);
    return status;
}
