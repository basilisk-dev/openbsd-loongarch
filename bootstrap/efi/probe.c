/* Firmware ABI probe; not an operating-system loader. */
#include <efi.h>
static volatile UINT64 zeroed[32];
static CHAR16 message[] = L"EFI_LOONGARCH64_OK: firmware entry, BSS and relative relocation\r\n";
static CHAR16 *volatile relocated = message;
EFI_STATUS
efi_main(EFI_HANDLE image, EFI_SYSTEM_TABLE *system)
{
    UINTN i;
    (void)image;
    for (i = 0; i < sizeof(zeroed) / sizeof(zeroed[0]); i++)
        if (zeroed[i] != 0) return EFI_LOAD_ERROR;
    if (relocated != message) return EFI_LOAD_ERROR;
    system->ConOut->OutputString(system->ConOut, relocated);
    system->RuntimeServices->ResetSystem(EfiResetShutdown, EFI_SUCCESS, 0, 0);
    return EFI_SUCCESS;
}
