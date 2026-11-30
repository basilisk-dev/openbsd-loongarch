#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin
export PATH
mount -u -w /
mkdir /archive-work
cd /archive-work
mkdir input input/sub
printf 'LoongArch archive round trip\n' > input/sub/text
dd if=/bin/ksh of=input/binary bs=4096 count=32 2>/dev/null
ln input/sub/text input/hard
ln -s sub/text input/link
chmod 640 input/sub/text
touch -t 202802291234.56 input/sub/text
# Exercise each release-supported archive format using native creation/extraction.
for format in ustar pax cpio sv4cpio sv4crc tar bcpio; do
    pax -w -x "$format" -f "$format.arc" input
    mkdir "out-$format"
    (cd "out-$format"; pax -r -pe -f "../$format.arc")
    cmp input/sub/text "out-$format/input/sub/text"
    cmp input/binary "out-$format/input/binary"
    test "$(readlink "out-$format/input/link")" = sub/text
    test "$(ls -ln "out-$format/input/sub/text" | cut -c 1-10)" = -rw-r-----
    # Mutating one link must change the other extracted link.
    printf 'hard link preserved\n' >> "out-$format/input/hard"
    cmp "out-$format/input/hard" "out-$format/input/sub/text"
done
# argv[0] selects the release tar/cpio command interfaces.
tar cf tar-interface.arc input
mkdir tar-out
(cd tar-out; tar xpf ../tar-interface.arc)
cmp input/binary tar-out/input/binary
find input -print | cpio -o -H sv4cpio > cpio-interface.arc
mkdir cpio-out
(cd cpio-out; cpio -idmu < ../cpio-interface.arc)
cmp input/binary cpio-out/input/binary
# Pass-through copying and streaming tar exercise pipes and directory traversal.
mkdir pass stream
pax -rw -pe input pass
cmp input/binary pass/input/binary
tar cf - input | (cd stream; tar xpf -)
cmp input/binary stream/input/binary
# Read an archive made by the host Python implementation.
mkdir host
(cd host; tar xpf /etc/host-ustar.tar)
test "$(cat host/host-message)" = 'host-created POSIX archive'
test "$(ls -ln host/host-message | cut -c 1-10)" = -rw-r-----
# Extended pax headers carry names that exceed historical tar limits.
long=$(printf '%0120d' 0)
mkdir extended extended-out
printf 'extended pathname\n' > "extended/$long"
pax -w -x pax -f extended.arc extended
(cd extended-out; pax -r -f ../extended.arc)
cmp "extended/$long" "extended-out/extended/$long"
# Compression helpers are native executables invoked both directly and by tar.
gunzip -c /etc/host-data.gz > host-data
cmp /etc/compression-reference host-data
gzip -t /etc/host-data.gz
if gzip -t /etc/host-bad-crc.gz; then exit 1; fi
if gzip -t /etc/host-truncated.gz; then exit 1; fi
test "$(gzcat /etc/host-members.gz)" = 'first member
second member'
for level in 1 6 9; do
    gzip -n -c -"$level" /etc/compression-reference > "level-$level.gz"
    gunzip -c "level-$level.gz" > decoded
    cmp /etc/compression-reference decoded
done
compress -c /etc/compression-reference > data.Z
uncompress -c data.Z > decoded
cmp /etc/compression-reference decoded
cp /etc/compression-reference inplace
gzip inplace
test ! -e inplace
test -f inplace.gz
gunzip inplace.gz
cmp /etc/compression-reference inplace
test ! -e inplace.gz
mkdir compressed-out
tar czf release.tgz input
(cd compressed-out; tar xzpf ../release.tgz)
cmp input/binary compressed-out/input/binary
printf 'COMPRESSION_OK: gzip/LZW, CRC rejection, concatenation and compressed tar\n'
cd /
rm -r /archive-work
sync
printf 'ARCHIVE_OK: pax formats, tar/cpio interfaces, links and streaming\n'
