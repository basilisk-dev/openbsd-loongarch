/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <openssl/bn.h>
#include <openssl/evp.h>
#include <err.h>
#include <stdio.h>
#include <string.h>
#ifndef STATIC_CHECK
#include <link.h>
static int loaded(struct dl_phdr_info *info, size_t size, void *arg)
{
    (void)size;
    if (info->dlpi_name && strstr(info->dlpi_name, "/usr/lib/libcrypto.so."))
        *(int *)arg = 1;
    return 0;
}
#endif
#define REQUIRE(x) do { if (!(x)) errx(1, "line %d: %s", __LINE__, #x); } while (0)
int main(void)
{
#ifndef STATIC_CHECK
    int found = 0;
    dl_iterate_phdr(loaded, &found);
    REQUIRE(found);
#endif
    static const unsigned char expected[] = {
        0xba,0x78,0x16,0xbf,0x8f,0x01,0xcf,0xea,0x41,0x41,0x40,0xde,0x5d,0xae,0x22,0x23,
        0xb0,0x03,0x61,0xa3,0x96,0x17,0x7a,0x9c,0xb4,0x10,0xff,0x61,0xf2,0x00,0x15,0xad};
    unsigned char digest[EVP_MAX_MD_SIZE];
    unsigned int digest_length;
    REQUIRE(EVP_Digest("abc", 3, digest, &digest_length, EVP_sha256(), NULL));
    REQUIRE(digest_length == sizeof(expected) && !memcmp(digest, expected, sizeof(expected)));
    BN_CTX *bnctx = BN_CTX_new();
    BIGNUM *a = BN_new(), *b = BN_new(), *m = BN_new(), *r = BN_new();
    REQUIRE(bnctx && a && b && m && r);
    REQUIRE(BN_set_word(a, 4) && BN_set_word(b, 13) && BN_set_word(m, 497));
    REQUIRE(BN_mod_exp(r, a, b, m, bnctx) && BN_get_word(r) == 445);
    REQUIRE(BN_one(a) && BN_lshift(a, a, 130) && BN_add_word(a, 17));
    REQUIRE(BN_sqr(b, a, bnctx) && BN_div(r, m, b, a, bnctx));
    REQUIRE(BN_cmp(a, r) == 0 && BN_is_zero(m));
    BN_free(a); BN_free(b); BN_free(m); BN_free(r); BN_CTX_free(bnctx);
    unsigned char key[16] = {0}, iv[12] = {0}, plaintext[16] = {0};
    unsigned char encrypted[32], recovered[32], tag[16];
    int length, tail;
    EVP_CIPHER_CTX *cipher = EVP_CIPHER_CTX_new();
    REQUIRE(cipher && EVP_EncryptInit_ex(cipher, EVP_aes_128_gcm(), NULL, key, iv));
    REQUIRE(EVP_EncryptUpdate(cipher, encrypted, &length, plaintext, sizeof(plaintext)));
    REQUIRE(length == 16 && EVP_EncryptFinal_ex(cipher, encrypted + length, &tail) && tail == 0);
    REQUIRE(EVP_CIPHER_CTX_ctrl(cipher, EVP_CTRL_GCM_GET_TAG, sizeof(tag), tag));
    for (int tamper = 0; tamper < 2; tamper++) {
        REQUIRE(EVP_CIPHER_CTX_reset(cipher));
        REQUIRE(EVP_DecryptInit_ex(cipher, EVP_aes_128_gcm(), NULL, key, iv));
        REQUIRE(EVP_DecryptUpdate(cipher, recovered, &length, encrypted, 16));
        tag[0] ^= tamper;
        REQUIRE(EVP_CIPHER_CTX_ctrl(cipher, EVP_CTRL_GCM_SET_TAG, sizeof(tag), tag));
        int ok = EVP_DecryptFinal_ex(cipher, recovered + length, &tail);
        REQUIRE(tamper ? ok <= 0 : ok == 1 && !memcmp(recovered, plaintext, 16));
    }
    EVP_CIPHER_CTX_free(cipher);
    unsigned char seed[32] = {1}, signature[64];
    size_t signature_length = sizeof(signature);
    EVP_PKEY *signkey = EVP_PKEY_new_raw_private_key(EVP_PKEY_ED25519, NULL, seed, sizeof(seed));
    EVP_MD_CTX *sign = EVP_MD_CTX_new(), *verify = EVP_MD_CTX_new();
    REQUIRE(signkey && sign && verify);
    REQUIRE(EVP_DigestSignInit(sign, NULL, NULL, NULL, signkey));
    REQUIRE(EVP_DigestSign(sign, signature, &signature_length, (const unsigned char *)"message", 7));
    REQUIRE(EVP_DigestVerifyInit(verify, NULL, NULL, NULL, signkey));
    REQUIRE(EVP_DigestVerify(verify, signature, signature_length, (const unsigned char *)"message", 7) == 1);
    signature[0] ^= 1;
    REQUIRE(EVP_DigestVerify(verify, signature, signature_length, (const unsigned char *)"message", 7) != 1);
    EVP_MD_CTX_free(sign); EVP_MD_CTX_free(verify); EVP_PKEY_free(signkey);
#ifdef STATIC_CHECK
    puts("CRYPTO_STATIC_OK: SHA256, big integers, AES-GCM and Ed25519");
#else
    puts("CRYPTO_SHARED_OK: loaded shared libcrypto, SHA256, big integers, AES-GCM and Ed25519");
#endif
    return 0;
}
