/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Development loader: prefer kernels on the firmware-selected boot device. */
#include <sys/param.h>
#include <sys/systm.h>
#define ELFSIZE 64
#include <sys/exec_elf.h>
#include <machine/bootinfo.h>
#include <efi.h>
#include "loader.h"
#include <dev/ofw/fdt.h>

static EFI_SYSTEM_TABLE *st;
static EFI_GUID loaded_guid = LOADED_IMAGE_PROTOCOL;
static EFI_GUID filesystem_guid = SIMPLE_FILE_SYSTEM_PROTOCOL;
static EFI_GUID acpi_guid = ACPI_20_TABLE_GUID;
static EFI_GUID graphics_guid = EFI_GRAPHICS_OUTPUT_PROTOCOL_GUID;
extern EFI_STATUS efi_read_ffs_kernel(EFI_SYSTEM_TABLE *, EFI_HANDLE, VOID **, UINTN *, UINT8 *, int);
extern EFI_STATUS efi_rng_fill(EFI_SYSTEM_TABLE *, VOID *, UINTN);
extern void efi_enter_kernel(UINT64, struct loongarch_bootinfo *);

static EFI_STATUS
fail(CHAR16 *stage, EFI_STATUS status)
{
    CHAR16 hex[19];
    UINTN i;
    EFI_INPUT_KEY key;
    st->ConOut->OutputString(st->ConOut, L"EFI_LOADER_FAILED: ");
    st->ConOut->OutputString(st->ConOut, stage);
    hex[0] = ' ';
    for (i = 0; i < 16; i++)
        hex[i+1] = L"0123456789abcdef"[(status >> ((15-i)*4)) & 15];
    hex[17] = '\r'; hex[18] = 0;
    st->ConOut->OutputString(st->ConOut, hex);
    st->ConOut->OutputString(st->ConOut, L"\n");
    /* Keep the diagnostic visible on physical consoles. A failed boot must
     * not power off the machine before its owner can read the reason. */
    if (st->ConIn != NULL && st->ConIn->WaitForKey != NULL) {
        st->ConOut->OutputString(st->ConOut,
            L"EFI_LOADER_STOPPED: press a key to return to firmware\r\n");
        st->ConIn->Reset(st->ConIn, FALSE);
        while (!EFI_ERROR(st->BootServices->WaitForEvent(1,
            &st->ConIn->WaitForKey, &i))) {
            if (!EFI_ERROR(st->ConIn->ReadKeyStroke(st->ConIn, &key)))
                break;
        }
    }
    return status;
}

static EFI_STATUS
read_kernel(EFI_HANDLE image, VOID **buffer, UINTN *size)
{
    EFI_LOADED_IMAGE *loaded;
    EFI_FILE_IO_INTERFACE *fs;
    EFI_FILE_HANDLE root, file;
    EFI_STATUS status;
    UINT64 length;
    UINTN count, offset;
    *buffer = 0;
    status = st->BootServices->HandleProtocol(image, &loaded_guid, (VOID **)&loaded);
    if (EFI_ERROR(status)) return status;
    status = st->BootServices->HandleProtocol(loaded->DeviceHandle,
        &filesystem_guid, (VOID **)&fs);
    if (status == EFI_UNSUPPORTED) return EFI_NOT_FOUND;
    if (EFI_ERROR(status)) return status;
    status = fs->OpenVolume(fs, &root);
    if (EFI_ERROR(status)) return status;
    status = root->Open(root, &file, L"\\bsd.elf", EFI_FILE_MODE_READ, 0);
    root->Close(root);
    if (EFI_ERROR(status)) return status;
    status = file->SetPosition(file, (UINT64)-1);
    if (EFI_ERROR(status)) goto done;
    status = file->GetPosition(file, &length);
    if (EFI_ERROR(status)) goto done;
    if (length < sizeof(Elf64_Ehdr) || length > EFI_KERNEL_FILE_MAX) {
        status = EFI_LOAD_ERROR; goto done;
    }
    *size = length;
    status = file->SetPosition(file, 0);
    if (EFI_ERROR(status)) goto done;
    status = st->BootServices->AllocatePool(EfiLoaderData, *size, buffer);
    if (EFI_ERROR(status)) goto done;
    for (offset = 0; offset < *size; offset += count) {
        count = *size - offset;
        status = file->Read(file, &count, (UINT8 *)*buffer + offset);
        if (EFI_ERROR(status)) goto done;
        if (count == 0 || count > *size - offset) {
            status = EFI_LOAD_ERROR; goto done;
        }
    }
done:
    file->Close(file);
    return status;
}

/* An installer ESP must win over /bsd on an unrelated installed disk. Keep
 * the separate-ESP development fallback only when this device has no kernel.
 * Propagate read/format failures instead of quietly booting another system. */
static EFI_STATUS
read_boot_kernel(EFI_HANDLE image, VOID **buffer, UINTN *size, UINT8 bootduid[8])
{
    EFI_STATUS status;

    status = efi_read_ffs_kernel(st, image, buffer, size, bootduid, 1);
    if (status == EFI_NOT_FOUND) {
        status = read_kernel(image, buffer, size);
        if (!EFI_ERROR(status)) {
            st->ConOut->OutputString(st->ConOut,
                L"EFI_ESP_KERNEL: loaded /bsd.elf\r\n");
            return status;
        }
        if (status == EFI_NOT_FOUND)
            status = efi_read_ffs_kernel(st, image, buffer, size, bootduid, 0);
    }
    if (!EFI_ERROR(status))
        st->ConOut->OutputString(st->ConOut, L"EFI_FFS_KERNEL: loaded /bsd\r\n");
    return status;
}

/* EFI load options may explicitly request -a, -s, -d or -c. An ordinary firmware
 * boot has no options and must enter multiuser mode. Reject malformed or
 * unsupported options rather than silently changing the requested mode. */
static EFI_STATUS
read_boot_options(EFI_HANDLE image, char *cmdline, UINTN capacity)
{
    EFI_LOADED_IMAGE *loaded;
    EFI_STATUS status;
    const CHAR16 *options;
    UINTN count, i, out = 0;
    int in_flags = 0;

    status = st->BootServices->HandleProtocol(image, &loaded_guid, (VOID **)&loaded);
    if (EFI_ERROR(status)) return status;
    if (loaded->LoadOptionsSize == 0) return EFI_SUCCESS;
    if (loaded->LoadOptions == NULL || loaded->LoadOptionsSize % sizeof(CHAR16))
        return EFI_INVALID_PARAMETER;
    count = loaded->LoadOptionsSize / sizeof(CHAR16);
    if (count >= capacity) return EFI_BAD_BUFFER_SIZE;
    options = loaded->LoadOptions;
    for (i = 0; i < count; i++) {
        CHAR16 c = options[i];
        if (c == 0) {
            while (++i < count)
                if (options[i] != 0) return EFI_INVALID_PARAMETER;
            break;
        }
        if (c == ' ' || c == '\t') {
            in_flags = 0;
            cmdline[out++] = ' ';
        } else if (c == '-' && !in_flags) {
            in_flags = 1;
            cmdline[out++] = '-';
        } else if (in_flags && (c == 'a' || c == 's' || c == 'd' || c == 'c')) {
            cmdline[out++] = c;
        } else return EFI_UNSUPPORTED;
    }
    cmdline[out] = 0;
    return EFI_SUCCESS;
}

/* Retain the symbol/string sections using the MI loadfile ELF layout. */
static EFI_STATUS
copy_symbols(VOID *image, UINTN length, VOID **result, UINTN *result_size)
{
    Elf64_Ehdr *eh = image, *copy;
    Elf64_Shdr *sections, *out;
    UINTN i, total, off, headers;
    EFI_STATUS status;
    int have_symbols = 0;

    *result = NULL; *result_size = 0;
    if (eh->e_shnum == 0) return EFI_SUCCESS; /* stripped recovery kernel */
    if (eh->e_shnum > 4096 || eh->e_shentsize != sizeof(*sections) ||
        eh->e_shoff > length || eh->e_shnum * sizeof(*sections) > length - eh->e_shoff)
        return EFI_LOAD_ERROR;
    sections = (VOID *)((UINT8 *)image + eh->e_shoff);
    headers = sizeof(*eh) + eh->e_shnum * sizeof(*sections);
    total = roundup(headers, 8);
    for (i = 0; i < eh->e_shnum; i++) {
        if (sections[i].sh_type != SHT_SYMTAB && sections[i].sh_type != SHT_STRTAB)
            continue;
        if (sections[i].sh_offset > length || sections[i].sh_size > length - sections[i].sh_offset ||
            roundup(sections[i].sh_size, 8) > LOONGARCH_BOOTINFO_SYMBOLS_MAX - total)
            return EFI_LOAD_ERROR;
        if (sections[i].sh_type == SHT_SYMTAB) {
            if (sections[i].sh_entsize != sizeof(Elf64_Sym) ||
                sections[i].sh_size % sizeof(Elf64_Sym) ||
                sections[i].sh_link >= eh->e_shnum ||
                sections[sections[i].sh_link].sh_type != SHT_STRTAB)
                return EFI_LOAD_ERROR;
            have_symbols = 1;
        }
        total += roundup(sections[i].sh_size, 8);
    }
    if (!have_symbols) return EFI_SUCCESS;
    status = st->BootServices->AllocatePool(EfiLoaderData, total, (VOID **)&copy);
    if (EFI_ERROR(status)) return status;
    memset(copy, 0, total);
    memcpy(copy, eh, sizeof(*eh));
    copy->e_phoff = 0; copy->e_phnum = 0; copy->e_phentsize = 0;
    copy->e_shoff = sizeof(*eh);
    out = (VOID *)((UINT8 *)copy + copy->e_shoff);
    memcpy(out, sections, eh->e_shnum * sizeof(*sections));
    off = roundup(headers, 8);
    for (i = 0; i < eh->e_shnum; i++) {
        if (sections[i].sh_type != SHT_SYMTAB && sections[i].sh_type != SHT_STRTAB) {
            continue;
        }
        memcpy((UINT8 *)copy + off, (UINT8 *)image + sections[i].sh_offset, sections[i].sh_size);
        out[i].sh_offset = off;
        out[i].sh_flags |= SHF_ALLOC;
        off += roundup(sections[i].sh_size, 8);
    }
    *result = copy; *result_size = total;
    st->ConOut->OutputString(st->ConOut, L"EFI_SYMBOLS_OK: retained ELF symbols\r\n");
    return EFI_SUCCESS;
}

/* QEMU 11 virt-fdt-build.c installs this real platform tree as a ROM
 * at FDT_BASE, including firmware boots. Preserve it in loader-owned RAM;
 * EDK2 does not currently publish the standard FDT configuration table. */
static EFI_STATUS
copy_qemu_fdt(struct loongarch_bootinfo *info)
{
    struct fdt_head *fh = (VOID *)0x100000;
    UINT32 size = betoh32(fh->fh_size), offset, length;
    EFI_PHYSICAL_ADDRESS address = 0;
    EFI_STATUS status;
    if (betoh32(fh->fh_magic) != FDT_MAGIC ||
        betoh32(fh->fh_version) != 17 || size < sizeof(*fh) || size > 0x100000)
        return EFI_LOAD_ERROR;
    offset = betoh32(fh->fh_struct_off);
    length = betoh32(fh->fh_struct_size);
    if (offset < sizeof(*fh) || (offset & 3) || length < 4 || (length & 3) ||
        offset > size || length > size - offset) return EFI_LOAD_ERROR;
    offset = betoh32(fh->fh_strings_off);
    length = betoh32(fh->fh_strings_size);
    if (offset > size || length > size - offset) return EFI_LOAD_ERROR;
    status = st->BootServices->AllocatePages(AllocateAnyPages, EfiLoaderData,
        (size + 4095) / 4096, &address);
    if (EFI_ERROR(status)) return status;
    memcpy((VOID *)(UINTN)address, fh, size);
    info->fdt = address;
    info->fdt_size = size;
    return EFI_SUCCESS;
}

/* Keep the mode selected by firmware, including its scan-line padding. */
static EFI_STATUS
copy_framebuffer(struct loongarch_bootinfo *info)
{
    EFI_GRAPHICS_OUTPUT *gop;
    EFI_GRAPHICS_OUTPUT_MODE_INFORMATION *mode;
    struct loongarch_bootfb fb = {0};
    EFI_STATUS status;
    status = st->BootServices->HandleProtocol(st->ConsoleOutHandle,
        &graphics_guid, (VOID **)&gop);
    if (EFI_ERROR(status))
        status = st->BootServices->LocateProtocol(&graphics_guid, NULL,
            (VOID **)&gop);
    if (EFI_ERROR(status)) return status;
    if (gop->Mode == NULL || gop->Mode->Info == NULL ||
        gop->Mode->SizeOfInfo < sizeof(*mode)) return EFI_UNSUPPORTED;
    mode = gop->Mode->Info;
    fb.address = gop->Mode->FrameBufferBase;
    fb.size = gop->Mode->FrameBufferSize;
    fb.width = mode->HorizontalResolution;
    fb.height = mode->VerticalResolution;
    if (mode->PixelsPerScanLine > 0x3fffffff) return EFI_UNSUPPORTED;
    fb.stride = mode->PixelsPerScanLine * 4;
    switch (mode->PixelFormat) {
    case PixelRedGreenBlueReserved8BitPerColor:
        fb.red = 0xff; fb.green = 0xff00; fb.blue = 0xff0000;
        break;
    case PixelBlueGreenRedReserved8BitPerColor:
        fb.red = 0xff0000; fb.green = 0xff00; fb.blue = 0xff;
        break;
    case PixelBitMask:
        fb.red = mode->PixelInformation.RedMask;
        fb.green = mode->PixelInformation.GreenMask;
        fb.blue = mode->PixelInformation.BlueMask;
        break;
    default:
        return EFI_UNSUPPORTED;
    }
    if (!loongarch_bootfb_valid(&fb)) return EFI_UNSUPPORTED;
    info->framebuffer = fb;
    return EFI_SUCCESS;
}

EFI_STATUS
efi_main(EFI_HANDLE image, EFI_SYSTEM_TABLE *system)
{
    EFI_STATUS status;
    VOID *file, *symbols;
    UINTN symbols_size;
    UINTN size, i, j, pages, map_size, key, stride, attempt;
    UINT32 version;
    UINT8 bootduid[8] = { 0 };
    EFI_PHYSICAL_ADDRESS address;
    EFI_MEMORY_DESCRIPTOR *map;
    Elf64_Ehdr *eh;
    Elf64_Phdr *ph;
    UINT64 first = (UINT64)-1, end = 0, entry;
    int executable_entry = 0, random_seeded = 0, random_segments = 0;
    struct loongarch_bootinfo *info;
    st = system;
    st->BootServices->SetWatchdogTimer(0, 0, 0, 0);
    st->ConOut->OutputString(st->ConOut, L"OpenBSD LoongArch64 development EFI loader\r\n");
    status = read_boot_kernel(image, &file, &size, bootduid);
    if (EFI_ERROR(status)) return fail(L"read /bsd.elf", status);
    eh = file;
    if (memcmp(eh->e_ident, "\177ELF\2\1\1", 7) || eh->e_type != ET_EXEC ||
        eh->e_machine != 258 || eh->e_version != EV_CURRENT ||
        eh->e_ehsize != sizeof(*eh) || eh->e_phentsize != sizeof(*ph) ||
        eh->e_phnum == 0 || eh->e_phnum > 64 || eh->e_phoff > size ||
        eh->e_phnum * sizeof(*ph) > size - eh->e_phoff)
        return fail(L"ELF header", EFI_LOAD_ERROR);
    ph = (Elf64_Phdr *)((UINT8 *)file + eh->e_phoff);
    entry = eh->e_entry;
    for (i = 0; i < eh->e_phnum; i++) {
        if (ph[i].p_type != PT_LOAD) continue;
        if (ph[i].p_filesz > ph[i].p_memsz || ph[i].p_offset > size ||
            ph[i].p_filesz > size - ph[i].p_offset ||
            ph[i].p_paddr < 0x200000 || ph[i].p_paddr >= 0x2000000 ||
            ph[i].p_memsz > 0x2000000 - ph[i].p_paddr ||
            ph[i].p_vaddr != 0xffff800000000000ULL + ph[i].p_paddr)
            return fail(L"ELF load segment", EFI_LOAD_ERROR);
        for (j = 0; j < i; j++) {
            if (ph[j].p_type == PT_LOAD && ph[i].p_paddr < ph[j].p_paddr + ph[j].p_memsz &&
                ph[j].p_paddr < ph[i].p_paddr + ph[i].p_memsz)
                return fail(L"overlapping ELF segments", EFI_LOAD_ERROR);
        }
        if (ph[i].p_paddr < first) first = ph[i].p_paddr;
        if (ph[i].p_paddr + ph[i].p_memsz > end) end = ph[i].p_paddr + ph[i].p_memsz;
        if ((ph[i].p_flags & PF_X) && entry >= ph[i].p_paddr &&
            entry - ph[i].p_paddr < ph[i].p_filesz) executable_entry = 1;
    }
    if (first != 0x200000 || end <= first || !executable_entry)
        return fail(L"ELF entry", EFI_LOAD_ERROR);
    pages = (end - first + 4095) / 4096;
    address = first;
    status = st->BootServices->AllocatePages(AllocateAddress, EfiLoaderData, pages, &address);
    if (EFI_ERROR(status)) return fail(L"kernel allocation", status);
    memset((VOID *)(UINTN)first, 0, pages * 4096);
    for (i = 0; i < eh->e_phnum; i++)
        if (ph[i].p_type == PT_LOAD)
            memcpy((VOID *)(UINTN)ph[i].p_paddr, (UINT8 *)file + ph[i].p_offset, ph[i].p_filesz);
    for (i = 0; i < eh->e_phnum; i++) {
        if (ph[i].p_type != PT_OPENBSD_RANDOMIZE) continue;
        if (++random_segments > 1 || ph[i].p_filesz == 0 || ph[i].p_filesz > 1024 * 1024)
            return fail(L"ELF random segment", EFI_LOAD_ERROR);
        for (j = 0; j < eh->e_phnum; j++)
            if (ph[j].p_type == PT_LOAD && !(ph[j].p_flags & PF_X) &&
                ph[i].p_paddr >= ph[j].p_paddr &&
                ph[i].p_paddr - ph[j].p_paddr <= ph[j].p_memsz &&
                ph[i].p_filesz <= ph[j].p_memsz - (ph[i].p_paddr - ph[j].p_paddr))
                break;
        if (j == eh->e_phnum)
            return fail(L"ELF random segment bounds", EFI_LOAD_ERROR);
        status = efi_rng_fill(st, (VOID *)(UINTN)ph[i].p_paddr, ph[i].p_filesz);
        if (!EFI_ERROR(status)) {
            random_seeded = 1;
            st->ConOut->OutputString(st->ConOut, L"EFI_RANDOM_OK: kernel random data seeded\r\n");
        } else {
            memset((VOID *)(UINTN)ph[i].p_paddr, 0, ph[i].p_filesz);
            st->ConOut->OutputString(st->ConOut, L"EFI_RANDOM_UNAVAILABLE\r\n");
        }
    }
    status = copy_symbols(file, size, &symbols, &symbols_size);
    if (EFI_ERROR(status)) return fail(L"kernel symbols", status);
    st->BootServices->FreePool(file);
    address = 0;
    status = st->BootServices->AllocatePages(AllocateAnyPages, EfiLoaderData, 1, &address);
    if (EFI_ERROR(status)) return fail(L"bootinfo allocation", status);
    info = (VOID *)(UINTN)address;
    memset(info, 0, 4096);
    info->magic = LOONGARCH_BOOTINFO_MAGIC;
    info->version = LOONGARCH_BOOTINFO_VERSION;
    info->size = sizeof(*info);
    info->system_table = (UINTN)system;
    info->random_seeded = random_seeded;
    info->symbols = (UINTN)symbols;
    info->symbols_size = symbols_size;
    memcpy(info->bootduid, bootduid, sizeof(bootduid));
    status = read_boot_options(image, info->cmdline, sizeof(info->cmdline));
    if (EFI_ERROR(status)) return fail(L"boot options", status);
    for (i = 0; i < st->NumberOfTableEntries; i++)
        if (!memcmp(&st->ConfigurationTable[i].VendorGuid, &acpi_guid, sizeof(acpi_guid)))
            info->acpi_rsdp = (UINTN)st->ConfigurationTable[i].VendorTable;
    /* Physical firmware describes the platform through ACPI.  In
     * particular, do not touch QEMU's fixed FDT address on that path. */
    if (info->acpi_rsdp != 0) {
        st->ConOut->OutputString(st->ConOut, L"EFI_ACPI_OK: using firmware tables\r\n");
    } else {
        status = copy_qemu_fdt(info);
        if (EFI_ERROR(status)) return fail(L"platform device tree", status);
    }
    if (!EFI_ERROR(copy_framebuffer(info)))
        st->ConOut->OutputString(st->ConOut, L"EFI_FRAMEBUFFER_OK: retained firmware mode\r\n");
    status = st->BootServices->AllocatePool(EfiLoaderData, 65536, (VOID **)&map);
    if (EFI_ERROR(status)) return fail(L"memory map allocation", status);
    st->ConOut->OutputString(st->ConOut, L"EFI_KERNEL_LOADED: exiting boot services\r\n");
    for (attempt = 0; attempt < 4; attempt++) {
        map_size = 65536;
        status = st->BootServices->GetMemoryMap(&map_size, map, &key, &stride, &version);
        if (EFI_ERROR(status)) return fail(L"memory map", status);
        if (version != EFI_MEMORY_DESCRIPTOR_VERSION || stride < sizeof(*map) ||
            map_size % stride) return fail(L"memory descriptor", EFI_LOAD_ERROR);
        info->memory_map = (UINTN)map;
        info->memory_map_size = map_size;
        info->descriptor_size = stride;
        status = st->BootServices->ExitBootServices(image, key);
        if (!EFI_ERROR(status)) {
            efi_enter_kernel(entry, info);
            for (;;) {}
        }
        if (status != EFI_INVALID_PARAMETER) break;
    }
    return fail(L"ExitBootServices", status);
}
