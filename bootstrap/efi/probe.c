/* Firmware ABI probe; not an operating-system loader. */
#include <sys/param.h>
#include <sys/systm.h>
#include <efi.h>
#include "fdt.h"
#include <lib/libkern/libkern.h>
static volatile UINT64 zeroed[32];
static CHAR16 message[] = L"EFI_LOONGARCH64_OK: firmware entry, BSS and relative relocation\r\n";
static CHAR16 *volatile relocated = message;
static EFI_GUID loaded_guid = LOADED_IMAGE_PROTOCOL;
static EFI_GUID filesystem_guid = SIMPLE_FILE_SYSTEM_PROTOCOL;

static EFI_STATUS
check_fdt(EFI_SYSTEM_TABLE *system)
{
    EFI_GUID guid = FDT_TABLE_GUID;
    struct fdt_head *header = 0;
    UINTN i, j;
    UINT32 total, offset, size;
    void *root, *node;
    char *type, *reg;
    int length, found = 0;

    for (i = 0; i < system->NumberOfTableEntries; i++) {
        UINT8 *left = (UINT8 *)&guid;
        UINT8 *right = (UINT8 *)&system->ConfigurationTable[i].VendorGuid;
        for (j = 0; j < sizeof(guid) && left[j] == right[j]; j++) {}
        if (j == sizeof(guid)) {
            header = system->ConfigurationTable[i].VendorTable;
            break;
        }
    }
    if (!header) {
        system->ConOut->OutputString(system->ConOut, L"EFI_FDT_NO_TABLE\r\n");
        return EFI_NOT_FOUND;
    }
    if (betoh32(header->fh_magic) != FDT_MAGIC ||
        betoh32(header->fh_version) != 17) {
        system->ConOut->OutputString(system->ConOut, L"EFI_FDT_BAD_HEADER\r\n");
        return EFI_LOAD_ERROR;
    }
    total = betoh32(header->fh_size);
    if (total < sizeof(*header) || total > 1024 * 1024) return EFI_LOAD_ERROR;
    offset = betoh32(header->fh_struct_off);
    size = betoh32(header->fh_struct_size);
    if (offset < sizeof(*header) || (offset & 3) || size < 4 || (size & 3) ||
        offset > total || size > total - offset) return EFI_LOAD_ERROR;
    offset = betoh32(header->fh_strings_off);
    size = betoh32(header->fh_strings_size);
    if (offset > total || size > total - offset || !fdt_init(header))
        return EFI_LOAD_ERROR;
    root = fdt_find_node("/");
    if (!root) return EFI_LOAD_ERROR;
    for (node = fdt_child_node(root); node; node = fdt_next_node(node)) {
        if (fdt_node_property(node, "device_type", &type) != 7 ||
            strcmp(type, "memory")) continue;
        length = fdt_node_property(node, "reg", &reg);
        if (length <= 0 || length % 16) return EFI_LOAD_ERROR;
        for (i = 0; i < (UINTN)length; i += 16) {
            UINT64 address, bytes;
            memcpy(&address, reg + i, sizeof(address));
            memcpy(&bytes, reg + i + 8, sizeof(bytes));
            address = betoh64(address);
            bytes = betoh64(bytes);
            if ((address | bytes) & 4095 || address + bytes < address)
                return EFI_LOAD_ERROR;
            if (address <= 0x200000 && bytes > 0x200000 - address)
                found = 1;
        }
    }
    if (!found)
        system->ConOut->OutputString(system->ConOut, L"EFI_FDT_NO_MEMORY\r\n");
    return found ? EFI_SUCCESS : EFI_NOT_FOUND;
}

static EFI_STATUS
check_acpi(EFI_SYSTEM_TABLE *system)
{
    EFI_GUID guid = ACPI_20_TABLE_GUID;
    UINT8 *table = 0, sum;
    UINTN i, j;
    UINT32 length;
    UINT64 xsdt;

    for (i = 0; i < system->NumberOfTableEntries; i++) {
        UINT8 *left = (UINT8 *)&guid;
        UINT8 *right = (UINT8 *)&system->ConfigurationTable[i].VendorGuid;
        for (j = 0; j < sizeof(guid) && left[j] == right[j]; j++) {}
        if (j == sizeof(guid)) {
            table = system->ConfigurationTable[i].VendorTable;
            break;
        }
    }
    if (!table) return EFI_NOT_FOUND;
    if (strncmp((char *)table, "RSD PTR ", 8) || table[15] < 2)
        return EFI_LOAD_ERROR;
    for (i = 0, sum = 0; i < 20; i++) sum += table[i];
    if (sum) return EFI_LOAD_ERROR;
    memcpy(&length, table + 20, sizeof(length));
    memcpy(&xsdt, table + 24, sizeof(xsdt));
    if (length < 36 || length > 4096 || !xsdt) return EFI_LOAD_ERROR;
    for (i = 0, sum = 0; i < length; i++) sum += table[i];
    return sum ? EFI_LOAD_ERROR : EFI_SUCCESS;
}

static EFI_STATUS
check_file(EFI_HANDLE image, EFI_BOOT_SERVICES *bs)
{
    EFI_LOADED_IMAGE *loaded;
    EFI_FILE_IO_INTERFACE *filesystem;
    EFI_FILE_HANDLE root, file;
    EFI_STATUS status;
    UINT8 buffer[4096];
    UINT64 position;
    UINTN count, i, offset = 0;

    status = bs->HandleProtocol(image, &loaded_guid, (VOID **)&loaded);
    if (EFI_ERROR(status)) return status;
    status = bs->HandleProtocol(loaded->DeviceHandle, &filesystem_guid,
        (VOID **)&filesystem);
    if (EFI_ERROR(status)) return status;
    status = filesystem->OpenVolume(filesystem, &root);
    if (EFI_ERROR(status)) return status;
    status = root->Open(root, &file, L"\\EFI\\BOOT\\port-test.bin",
        EFI_FILE_MODE_READ, 0);
    root->Close(root);
    if (EFI_ERROR(status)) return status;
    status = file->SetPosition(file, (UINT64)-1);
    if (EFI_ERROR(status)) goto done;
    status = file->GetPosition(file, &position);
    if (EFI_ERROR(status)) goto done;
    if (position != 65553) { status = EFI_LOAD_ERROR; goto done; }
    status = file->SetPosition(file, 0);
    if (EFI_ERROR(status)) goto done;
    while (offset < 65553) {
        count = sizeof(buffer);
        status = file->Read(file, &count, buffer);
        if (EFI_ERROR(status)) goto done;
        if (count == 0 || count > sizeof(buffer) || count > 65553 - offset) {
            status = EFI_LOAD_ERROR;
            goto done;
        }
        for (i = 0; i < count; i++) {
            UINTN index = offset + i;
            if (buffer[i] != (UINT8)(index * 19 + index / 173)) {
                status = EFI_LOAD_ERROR;
                goto done;
            }
        }
        offset += count;
    }
    count = 1;
    status = file->Read(file, &count, buffer);
    if (!EFI_ERROR(status) && count != 0) status = EFI_LOAD_ERROR;
done:
    file->Close(file);
    return status;
}

static EFI_STATUS
check_memory_map(EFI_BOOT_SERVICES *bs)
{
    EFI_MEMORY_DESCRIPTOR *map = 0, *entry;
    EFI_STATUS status;
    UINTN bytes = 0, key, stride = 0, capacity, offset, attempt;
    UINT32 version;
    UINT64 usable = 0;

    status = bs->GetMemoryMap(&bytes, map, &key, &stride, &version);
    if (status != EFI_BUFFER_TOO_SMALL || stride < sizeof(*map))
        return EFI_LOAD_ERROR;
    for (attempt = 0; attempt < 4; attempt++) {
        capacity = bytes + 16 * stride;
        status = bs->AllocatePool(EfiLoaderData, capacity, (VOID **)&map);
        if (EFI_ERROR(status)) return status;
        bytes = capacity;
        status = bs->GetMemoryMap(&bytes, map, &key, &stride, &version);
        if (status != EFI_BUFFER_TOO_SMALL) break;
        bs->FreePool(map);
        map = 0;
    }
    if (EFI_ERROR(status)) goto done;
    if (stride < sizeof(*map) || bytes > capacity || bytes % stride ||
        version != EFI_MEMORY_DESCRIPTOR_VERSION) {
        status = EFI_LOAD_ERROR;
        goto done;
    }
    for (offset = 0; offset < bytes; offset += stride) {
        entry = (EFI_MEMORY_DESCRIPTOR *)((UINT8 *)map + offset);
        if (entry->PhysicalStart & 4095) {
            status = EFI_LOAD_ERROR;
            goto done;
        }
        if (entry->Type == EfiConventionalMemory)
            usable += entry->NumberOfPages;
    }
    if (usable == 0) status = EFI_LOAD_ERROR;
done:
    if (map) bs->FreePool(map);
    return status;
}

EFI_STATUS
efi_main(EFI_HANDLE image, EFI_SYSTEM_TABLE *system)
{
    UINTN i;
    EFI_STATUS status;
    for (i = 0; i < sizeof(zeroed) / sizeof(zeroed[0]); i++)
        if (zeroed[i] != 0) return EFI_LOAD_ERROR;
    if (relocated != message) return EFI_LOAD_ERROR;
    system->ConOut->OutputString(system->ConOut, relocated);
    status = check_fdt(system);
    if (status == EFI_NOT_FOUND) {
        system->ConOut->OutputString(system->ConOut,
            L"EFI_FDT_UNAVAILABLE: no usable published device tree\r\n");
        status = check_acpi(system);
        if (EFI_ERROR(status)) {
            system->ConOut->OutputString(system->ConOut, L"EFI_ACPI_FAILED\r\n");
            system->RuntimeServices->ResetSystem(EfiResetShutdown, status, 0, 0);
            return status;
        }
        system->ConOut->OutputString(system->ConOut,
            L"EFI_ACPI_RSDP_OK: signature, checksums and XSDT pointer\r\n");
    } else if (EFI_ERROR(status)) {
        system->ConOut->OutputString(system->ConOut, L"EFI_FDT_FAILED\r\n");
        system->RuntimeServices->ResetSystem(EfiResetShutdown, status, 0, 0);
        return status;
    } else {
        system->ConOut->OutputString(system->ConOut,
            L"EFI_FDT_OK: firmware configuration table and memory nodes\r\n");
    }
    status = check_file(image, system->BootServices);
    if (EFI_ERROR(status)) {
        system->ConOut->OutputString(system->ConOut, L"EFI_FILE_FAILED\r\n");
        return status;
    }
    system->ConOut->OutputString(system->ConOut,
        L"EFI_FILE_OK: boot-volume read, seek, payload and EOF\r\n");
    status = check_memory_map(system->BootServices);
    if (EFI_ERROR(status)) {
        system->ConOut->OutputString(system->ConOut, L"EFI_MEMORY_MAP_FAILED\r\n");
        return status;
    }
    system->ConOut->OutputString(system->ConOut,
        L"EFI_MEMORY_MAP_OK: pool allocation and descriptor validation\r\n");
    system->RuntimeServices->ResetSystem(EfiResetShutdown, EFI_SUCCESS, 0, 0);
    return EFI_SUCCESS;
}
