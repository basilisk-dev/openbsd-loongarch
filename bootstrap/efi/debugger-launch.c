/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Test-only launcher: give the real loader EFI LoadOptions without changing
 * its ordinary multiuser default or the firmware's persistent boot variables.
 */
#include <sys/param.h>
#include <sys/systm.h>
#include <efi.h>

EFI_STATUS
efi_main(EFI_HANDLE image, EFI_SYSTEM_TABLE *system)
{
    EFI_GUID loaded_guid = LOADED_IMAGE_PROTOCOL;
    EFI_GUID path_guid = DEVICE_PATH_PROTOCOL;
    EFI_LOADED_IMAGE *loaded, *child;
    EFI_DEVICE_PATH *base, *node, *path;
    FILEPATH_DEVICE_PATH *file;
    EFI_HANDLE target;
    EFI_STATUS status;
    UINTN prefix = 0, length, size;
    static const CHAR16 name[] = L"\\EFI\\BOOT\\LOADER.EFI";
#if defined(EFI_TEST_SINGLE_USER)
    static CHAR16 options[] = L"-s";
#elif defined(DDB_BOOT_CONFIG)
    static CHAR16 options[] = L"-sdc";
#else
    static CHAR16 options[] = L"-sd";
#endif

    status = system->BootServices->HandleProtocol(image, &loaded_guid,
        (VOID **)&loaded);
    if (EFI_ERROR(status)) goto failed;
    status = system->BootServices->HandleProtocol(loaded->DeviceHandle,
        &path_guid, (VOID **)&base);
    if (EFI_ERROR(status)) goto failed;
    node = base;
    while (!IsDevicePathEnd(node)) {
        length = DevicePathNodeLength(node);
        if (length < sizeof(*node) || length > 4096 - prefix ||
            IsDevicePathEndType(node)) {
            status = EFI_INVALID_PARAMETER;
            goto failed;
        }
        prefix += length;
        if (prefix > 4096 - sizeof(*node)) {
            status = EFI_INVALID_PARAMETER;
            goto failed;
        }
        node = NextDevicePathNode(node);
    }
    length = __builtin_offsetof(FILEPATH_DEVICE_PATH, PathName) + sizeof(name);
    size = prefix + length + sizeof(*node);
    status = system->BootServices->AllocatePool(EfiLoaderData, size, (VOID **)&path);
    if (EFI_ERROR(status)) goto failed;
    memcpy(path, base, prefix);
    file = (VOID *)((UINT8 *)path + prefix);
    file->Header.Type = MEDIA_DEVICE_PATH;
    file->Header.SubType = MEDIA_FILEPATH_DP;
    SetDevicePathNodeLength(&file->Header, length);
    memcpy(file->PathName, name, sizeof(name));
    node = (VOID *)((UINT8 *)file + length);
    SetDevicePathEndNode(node);
    status = system->BootServices->LoadImage(FALSE, image, path, NULL, 0, &target);
    system->BootServices->FreePool(path);
    if (EFI_ERROR(status)) goto failed;
    status = system->BootServices->HandleProtocol(target, &loaded_guid, (VOID **)&child);
    if (EFI_ERROR(status)) goto failed;
    child->LoadOptions = options;
    child->LoadOptionsSize = sizeof(options);
    system->ConOut->OutputString(system->ConOut, L"EFI_DDB_LAUNCH: ");
    system->ConOut->OutputString(system->ConOut, options);
    system->ConOut->OutputString(system->ConOut, L"\r\n");
    status = system->BootServices->StartImage(target, NULL, NULL);
failed:
    system->ConOut->OutputString(system->ConOut, L"EFI_DDB_LAUNCH_FAILED\r\n");
    return status;
}
