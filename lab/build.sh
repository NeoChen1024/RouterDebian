#!/bin/sh
# Build the lab of lab/README.md: the management network, the disks, the cloud-init seeds and the four VMs.
# It stops if a VM, a network or a disk exists already; it never overwrites them.
set -eu
: "${RD_DIR:?set RD_DIR to the image directory}"
: "${RD_SSH_KEY:?set RD_SSH_KEY to an SSH public key file}"
CHR_VER=${RD_CHR_VERSION:-7.25.3}
# The fat-chr build (https://github.com/tikoci/fat-chr) of the CHR image: its boot partition is FAT16, so it boots
# with UEFI. The zip holds one raw image.
CHR_ZIP=${RD_CHR_ZIP:-chr-$CHR_VER-fat.img.zip}
DEB_IMG=${RD_DEB_IMAGE:-debian-13-genericcloud-amd64.qcow2}
NET=${RD_MGMT_NET:-192.168.253}   # first three octets of a /24
# A second lab on the same host needs its own name prefix, management range and UDP ports. The defaults give the
# first lab. The guest host names and the MAC addresses are the same in each lab.
L=${RD_LAB:-rd}
P=${RD_PORT_BASE:-41000}
VIRSH="virsh -c qemu:///system"

base=$RD_DIR/base
vm=$RD_DIR/vm
seed=$RD_DIR/seed
mkdir -p "$vm" "$seed"
# The QEMU user of libvirt must reach the images.
chmod 755 "$RD_DIR" "$base" "$vm" "$seed"

die() { echo "build.sh: $*" >&2; exit 1; }
exists_vm() { $VIRSH dominfo "$1" >/dev/null 2>&1; }

for d in $L-chr $L-deb $L-probe $L-peer; do
	exists_vm "$d" && die "VM $d exists"
	[ -e "$vm/$d.qcow2" ] && die "disk $vm/$d.qcow2 exists"
done
$VIRSH net-info $L-mgmt >/dev/null 2>&1 && die "network $L-mgmt exists"
ip -4 addr | grep -q "inet $NET\." && die "$NET.0/24 is already on a host interface"

# Each base file must have its line in third-party.lock, with the same SHA-256.
lock=$(dirname "$0")/../third-party.lock
for f in "$CHR_ZIP" "$DEB_IMG"; do
	want=$(awk -v f="$f" '!/^#/ && $3 == f { print $1 }' "$lock")
	[ -n "$want" ] || die "$f has no line in third-party.lock"
	[ "$(sha256sum < "$base/$f" | cut -d' ' -f1)" = "$want" ] || die "$f does not match third-party.lock"
done

# CHR base image: the raw image from the zip, converted once to qcow2. The zip and the base images stay unchanged.
chr_base=$base/${CHR_ZIP%.img.zip}.qcow2
if [ ! -e "$chr_base" ]; then
	[ "$(unzip -Z1 "$base/$CHR_ZIP" | wc -l)" -eq 1 ] || die "$CHR_ZIP must hold exactly one image"
	unzip -p "$base/$CHR_ZIP" > "$vm/chr.raw.part"
	qemu-img convert -f raw -O qcow2 "$vm/chr.raw.part" "$chr_base.part"
	rm -f "$vm/chr.raw.part"
	mv "$chr_base.part" "$chr_base"
fi
# libvirt gives a backing image to its QEMU user while a VM runs, so a second build can no longer change the mode.
for f in "$chr_base" "$base/$DEB_IMG"; do
	[ "$(stat -c %a "$f")" = 444 ] || chmod 444 "$f"
done

qemu-img create -q -f qcow2 -F qcow2 -b "$chr_base" "$vm/$L-chr.qcow2"
for d in $L-deb $L-probe $L-peer; do
	qemu-img create -q -f qcow2 -F qcow2 -b "$base/$DEB_IMG" "$vm/$d.qcow2" 8G
done

# Management network: host address .1, no DHCP, no DNS, no forwarding.
cat > "$vm/$L-mgmt.xml" <<EOF
<network>
  <name>$L-mgmt</name>
  <bridge name='${L}mgmt' stp='off'/>
  <dns enable='no'/>
  <ip address='$NET.1' prefix='24'/>
</network>
EOF
$VIRSH net-define "$vm/$L-mgmt.xml" >/dev/null
$VIRSH net-start $L-mgmt >/dev/null

# cloud-init seed for a Debian VM: user "rd" with the SSH key, a static management address, no default route.
# make_seed DOMAIN HOSTNAME ADDRESS MAC
make_seed() {
	name=$1 host=$2 addr=$3 mac=$4
	dir=$seed/$name
	mkdir -p "$dir"
	printf 'instance-id: %s\nlocal-hostname: %s\n' "$host" "$host" > "$dir/meta-data"
	cat > "$dir/user-data" <<EOF
#cloud-config
users:
  - name: rd
    shell: /bin/bash
    sudo: ALL=(ALL) NOPASSWD:ALL
    lock_passwd: true
    ssh_authorized_keys:
      - $(cat "$RD_SSH_KEY")
ssh_pwauth: false
package_update: false
package_upgrade: false
EOF
	cat > "$dir/network-config" <<EOF
version: 2
ethernets:
  mgmt:
    match:
      macaddress: "$mac"
    set-name: mgmt
    addresses: [$NET.$addr/24]
EOF
	genisoimage -quiet -output "$seed/$name.iso" -volid cidata -joliet -rock \
		"$dir/user-data" "$dir/meta-data" "$dir/network-config"
	chmod 644 "$seed/$name.iso"
}

# A test link end: a QEMU UDP socket on 127.0.0.1 (local port, remote port).
udp_if() {
	cat <<EOF
    <interface type='udp'>
      <mac address='$1'/>
      <source address='127.0.0.1' port='$3'>
        <local address='127.0.0.1' port='$2'/>
      </source>
      <model type='virtio'/>
    </interface>
EOF
}

mgmt_if() {
	cat <<EOF
    <interface type='network'>
      <mac address='$1'/>
      <source network='$L-mgmt'/>
      <model type='virtio'/>
    </interface>
EOF
}

# define_vm NAME MEMORY_MIB VCPUS DISK SEED_ISO(or -) INTERFACES_XML FIRMWARE(bios or efi)
define_vm() {
	seed_disk=""
	if [ "$5" != - ]; then
		# A read-only virtio disk: cloud-init NoCloud finds the seed by its label "cidata" on any block device.
		seed_disk="<disk type='file' device='disk'><driver name='qemu' type='raw'/><source file='$5'/><target dev='vdb' bus='virtio'/><readonly/></disk>"
	fi
	os_attr="" fw=""
	if [ "$7" = efi ]; then
		# UEFI without secure boot: the CHR boot loader is not signed. Without these features libvirt can select the
		# secure-boot firmware, because its descriptor has a higher priority.
		os_attr=" firmware='efi'"
		fw="<firmware><feature enabled='no' name='secure-boot'/><feature enabled='no' name='enrolled-keys'/></firmware>"
	fi
	cat > "$vm/$1.xml" <<EOF
<domain type='kvm'>
  <name>$1</name>
  <memory unit='MiB'>$2</memory>
  <vcpu>$3</vcpu>
  <os$os_attr><type arch='x86_64' machine='q35'>hvm</type>$fw<boot dev='hd'/></os>
  <features><acpi/><apic/></features>
  <cpu mode='host-passthrough'/>
  <on_poweroff>destroy</on_poweroff>
  <devices>
    <disk type='file' device='disk'><driver name='qemu' type='qcow2'/><source file='$4'/><target dev='vda' bus='virtio'/></disk>
    $seed_disk
$6
    <channel type='unix'><target type='virtio' name='org.qemu.guest_agent.0'/></channel>
    <serial type='pty'><target port='0'/></serial>
    <console type='pty'><target type='serial' port='0'/></console>
    <graphics type='vnc' listen='127.0.0.1' autoport='yes'/>
    <video><model type='virtio'/></video>
  </devices>
</domain>
EOF
	$VIRSH define "$vm/$1.xml" >/dev/null
}

make_seed $L-deb rd-deb 12 52:54:00:4c:02:00
make_seed $L-probe rd-probe 10 52:54:00:4c:00:00
make_seed $L-peer rd-peer 13 52:54:00:4c:03:00

define_vm $L-chr 1024 1 "$vm/$L-chr.qcow2" - "$(mgmt_if 52:54:00:4c:01:00)
$(udp_if 52:54:00:4c:01:01 $((P + 11)) $((P + 12)))
$(udp_if 52:54:00:4c:01:02 $((P + 21)) $((P + 22)))
$(udp_if 52:54:00:4c:01:03 $((P + 51)) $((P + 52)))" efi

define_vm $L-deb 2048 2 "$vm/$L-deb.qcow2" "$seed/$L-deb.iso" "$(mgmt_if 52:54:00:4c:02:00)
$(udp_if 52:54:00:4c:02:01 $((P + 31)) $((P + 32)))
$(udp_if 52:54:00:4c:02:02 $((P + 41)) $((P + 42)))
$(udp_if 52:54:00:4c:02:03 $((P + 61)) $((P + 62)))" bios

define_vm $L-probe 2048 2 "$vm/$L-probe.qcow2" "$seed/$L-probe.iso" "$(mgmt_if 52:54:00:4c:00:00)
$(udp_if 52:54:00:4c:00:01 $((P + 12)) $((P + 11)))
$(udp_if 52:54:00:4c:00:02 $((P + 22)) $((P + 21)))
$(udp_if 52:54:00:4c:00:03 $((P + 32)) $((P + 31)))
$(udp_if 52:54:00:4c:00:04 $((P + 42)) $((P + 41)))" bios

define_vm $L-peer 1024 1 "$vm/$L-peer.qcow2" "$seed/$L-peer.iso" "$(mgmt_if 52:54:00:4c:03:00)
$(udp_if 52:54:00:4c:03:01 $((P + 52)) $((P + 51)))
$(udp_if 52:54:00:4c:03:02 $((P + 62)) $((P + 61)))" bios

for d in $L-chr $L-deb $L-probe $L-peer; do $VIRSH start "$d" >/dev/null; done
$VIRSH list --all | grep -E " $L-"
