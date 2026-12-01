/* Firmware ABI probe; not an operating-system loader. */
#include <efi.h>
static volatile UINT64 zeroed[32];
static CHAR16 message[] = L"EFI_LOONGARCH64_OK: firmware entry, BSS and relative relocation\r\n";
static CHAR16 *volatile relocated = message;
static EFI_GUID loaded_guid = LOADED_IMAGE_PROTOCOL;
static EFI_GUID filesystem_guid = SIMPLE_FILE_SYSTEM_PROTOCOL;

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
