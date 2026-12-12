#!/usr/bin/env bash
# liner2go: Volumio in a small KVM VM on a Kubuntu laptop, reachable by a
# Liner display (or a phone) over whatever network the laptop is on,
# with the VM's audio going to the laptop's default output (e.g. Bluetooth).
#
#   ./install.sh                 install / repair (safe to re-run)
#   ./install.sh start|stop|status
#   ./install.sh uninstall       undo everything this script changed
#   ./install.sh --dry-run ...   print what would happen, change nothing
#   ./install.sh --help
#
# Design notes (see README.md for the long version):
#   * The VM runs in libvirt *session* mode (qemu:///session), as you, not root.
#     That is what lets QEMU talk to your PipeWire session, so the VM's sound
#     follows whatever the desktop's default output is (your BT speaker).
#   * Networking is QEMU user-mode NAT with a host port forward (3000 -> 3000).
#     No bridge, so it works on iPhone hotspot Wi-Fi, and the forward listens
#     on every host address, so a changing hotspot IP does not matter.
#   * Liner / the phone reach Volumio at http://<laptop-hostname>.local:3000

set -euo pipefail

# ---------------------------------------------------------------- defaults ---
VERSION="0.1.0"
VM_NAME="liner2go-volumio"
# Volumio's own "Get started" page, checked 2026-12-12. Override with --image-url.
IMAGE_URL="https://updates2.volumio.org/x86_amd64/volumio/4.262/Volumio-4.262-2026-11-30-x86_amd64.zip"
MEM_MIB=1024
CPUS=2
DISK_GB=16
HOST_PORT=3000
GUEST_PORT=3000            # Volumio's REST API / web UI port inside the VM
NET_MODE="slirp"           # slirp (default) | passt
AUDIO_MODE="pipewire"      # pipewire (default) | pulseaudio | none
USE_UEFI=0
PUBLISH_MDNS=1
MDNS_NAME="liner2go"
WITH_VIRT_MANAGER=0
DRY_RUN=0
ASSUME_YES=0
ACTION="install"
DOMAIN_UUID=""

LIBVIRT_URI="qemu:///session"
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/liner2go"
STATE_FILE="$DATA_DIR/state"
DISK_PATH="$DATA_DIR/volumio.qcow2"
AVAHI_FILE="/etc/avahi/services/liner2go-volumio.service"
UFW_COMMENT="liner2go volumio"

# --------------------------------------------------------------- helpers ----
if [[ -t 1 ]]; then B=$'\e[1m'; G=$'\e[32m'; Y=$'\e[33m'; R=$'\e[31m'; N=$'\e[0m'; else B=""; G=""; Y=""; R=""; N=""; fi
say()  { printf '%s==>%s %s\n' "$B$G" "$N" "$*"; }
info() { printf '    %s\n' "$*"; }
warn() { printf '%s!!%s  %s\n' "$B$Y" "$N" "$*" >&2; }
die()  { printf '%sxx%s  %s\n' "$B$R" "$N" "$*" >&2; exit 1; }

# run CMD...      : run, or print under --dry-run
run() {
  if (( DRY_RUN )); then printf '    [dry-run] %s\n' "$*"; else "$@"; fi
}
# srun CMD...     : same, with sudo
srun() { run sudo "$@"; }

# confirm "question"  -> 0 yes / 1 no.  --yes and --dry-run answer yes.
confirm() {
  if (( ASSUME_YES || DRY_RUN )); then info "$1 [auto-yes]"; return 0; fi
  local a
  read -r -p "    $1 [y/N] " a </dev/tty || return 1
  [[ $a =~ ^[Yy]([Ee][Ss])?$ ]]
}

virsh_s() { virsh -q -c "$LIBVIRT_URI" "$@"; }

# Hard requirement: fatal normally, a warning under --dry-run so a preview runs anywhere.
need() { if (( DRY_RUN )); then warn "$1 (ignored for --dry-run)"; else die "$1"; fi; }

CLEANUP_DIR=""
trap '[[ -n $CLEANUP_DIR ]] && rm -rf -- "$CLEANUP_DIR"; rm -f -- "${DISK_PATH}.part"' EXIT

state_get() { [[ -f $STATE_FILE ]] && grep -E "^$1=" "$STATE_FILE" | tail -n1 | cut -d= -f2- || true; }
state_set() {
  (( DRY_RUN )) && { info "[dry-run] record $1=$2"; return; }
  mkdir -p "$DATA_DIR"
  touch "$STATE_FILE"
  grep -vE "^$1=" "$STATE_FILE" > "$STATE_FILE.tmp" || true
  printf '%s=%s\n' "$1" "$2" >> "$STATE_FILE.tmp"
  mv "$STATE_FILE.tmp" "$STATE_FILE"
}

usage() {
  cat <<EOF
liner2go $VERSION: Volumio VM on this laptop for Liner on the go.

Usage: $0 [action] [options]

Actions:
  install     (default) install or repair; safe to re-run
  start       start the VM and wait for Volumio to answer
  stop        shut the VM down cleanly
  status      VM state, the URL for Liner, current IPs, audio output
  uninstall   remove the VM and undo the system changes this script made

Options:
  --dry-run            print every change instead of making it
  -y, --yes            answer yes to every prompt
  --image-url URL      Volumio x86 .zip (default: $IMAGE_URL)
  --mem MIB            VM memory in MiB (default $MEM_MIB)
  --cpus N             VM vCPUs (default $CPUS)
  --disk GB            VM disk size in GB (default $DISK_GB)
  --host-port N        laptop port forwarded to Volumio's 3000 (default $HOST_PORT)
  --net slirp|passt    user-mode network backend (default $NET_MODE)
  --audio pipewire|pulseaudio|none   VM sound backend (default $AUDIO_MODE)
  --uefi               boot the VM with UEFI (OVMF) instead of BIOS
  --mdns-name NAME     name announced as a Volumio device (default $MDNS_NAME)
  --no-mdns            don't announce the VM as a Volumio device over mDNS
  --virt-manager       also install virt-manager (GUI)
  -h, --help           this help
EOF
}

# --------------------------------------------------------------- args -------
while (( $# )); do
  case "$1" in
    install|start|stop|status|uninstall) ACTION="$1" ;;
    --dry-run) DRY_RUN=1 ;;
    -y|--yes) ASSUME_YES=1 ;;
    --image-url) IMAGE_URL="${2:?}"; shift ;;
    --mem) MEM_MIB="${2:?}"; shift ;;
    --cpus) CPUS="${2:?}"; shift ;;
    --disk) DISK_GB="${2:?}"; shift ;;
    --host-port) HOST_PORT="${2:?}"; shift ;;
    --net) NET_MODE="${2:?}"; shift ;;
    --audio) AUDIO_MODE="${2:?}"; shift ;;
    --uefi) USE_UEFI=1 ;;
    --mdns-name) MDNS_NAME="${2:?}"; shift ;;
    --no-mdns) PUBLISH_MDNS=0 ;;
    --virt-manager) WITH_VIRT_MANAGER=1 ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; die "unknown argument: $1" ;;
  esac
  shift
done

[[ $NET_MODE =~ ^(slirp|passt)$ ]] || die "--net must be slirp or passt"
[[ $AUDIO_MODE =~ ^(pipewire|pulseaudio|none)$ ]] || die "--audio must be pipewire, pulseaudio or none"
for n in MEM_MIB CPUS DISK_GB HOST_PORT; do
  [[ ${!n} =~ ^[0-9]+$ ]] || die "$n must be a number"
done
(( HOST_PORT >= 1024 )) || die "--host-port must be 1024 or higher (the VM runs unprivileged)"
(( HOST_PORT == 3000 )) || warn "Liner before v1.10 only polls port 3000; v1.10+ picks up port $HOST_PORT from its network search, or add it as host:$HOST_PORT"
[[ $MDNS_NAME =~ ^[A-Za-z0-9\ ._-]+$ ]] || die "--mdns-name: letters, digits, space . _ - only"
[[ $IMAGE_URL =~ ^https:// ]] || die "--image-url must be https"

# Re-runs reuse what the first install chose, unless overridden on the command line.
if [[ $ACTION != install ]]; then
  s=$(state_get HOST_PORT); [[ -n $s ]] && HOST_PORT=$s
  s=$(state_get UEFI);      [[ -n $s ]] && USE_UEFI=$s
fi

# ------------------------------------------------------------ preflight -----
preflight() {
  say "Checking this machine"
  (( EUID != 0 )) || need "run as your normal user (not root/sudo); the script asks for sudo when it needs it"
  [[ $(uname -m) == x86_64 ]] || need "x86_64 only (Volumio's PC image is amd64)"
  command -v apt-get >/dev/null || die "this script expects an apt-based system (Kubuntu/Ubuntu/Debian)"
  if [[ -r /etc/os-release ]]; then
    # shellcheck disable=SC1091
    . /etc/os-release; info "OS: ${PRETTY_NAME:-unknown}"
  fi
  grep -Eqw 'vmx|svm' /proc/cpuinfo || need "CPU virtualization (VT-x/AMD-V) is off or missing; turn it on in the ThinkPad BIOS (Security > Virtualization)"
  [[ -e /dev/kvm ]] || warn "/dev/kvm not present yet (the kvm modules load with qemu-system-x86)"
  if [[ $AUDIO_MODE != none ]]; then
    local rt; rt="/run/user/$(id -u)"
    if [[ $AUDIO_MODE == pipewire && ! -S $rt/pipewire-0 ]]; then
      warn "no PipeWire socket at $rt/pipewire-0; run this from your desktop session (Konsole), or use --audio pulseaudio"
    fi
  fi
}

# ------------------------------------------------------------- packages -----
PKGS_WANTED=()
want_packages() {
  PKGS_WANTED=(qemu-system-x86 qemu-utils qemu-system-gui libvirt-daemon libvirt-daemon-driver-qemu
               libvirt-clients unzip curl avahi-daemon avahi-utils)
  [[ $NET_MODE == passt ]] && PKGS_WANTED+=(passt)
  (( USE_UEFI )) && PKGS_WANTED+=(ovmf)
  (( WITH_VIRT_MANAGER )) && PKGS_WANTED+=(virt-manager)
  return 0
}
pkg_installed() { dpkg-query -W -f='${Status}' "$1" 2>/dev/null | grep -q 'install ok installed'; }

install_packages() {
  want_packages
  local missing=() p
  for p in "${PKGS_WANTED[@]}"; do pkg_installed "$p" || missing+=("$p"); done
  if (( ${#missing[@]} == 0 )); then say "Packages: all present"; return; fi
  say "Packages to install: ${missing[*]}"
  confirm "Install them with apt?" || die "can't continue without them"
  srun apt-get update
  srun apt-get install -y --no-install-recommends "${missing[@]}"
  # remember only what *we* installed, for uninstall
  local prev; prev=$(state_get INSTALLED_PKGS)
  # shellcheck disable=SC2086
  state_set INSTALLED_PKGS "$(printf '%s\n' $prev "${missing[@]}" | sort -u | xargs)"
}

check_versions() {
  (( DRY_RUN )) && ! command -v virsh >/dev/null && { info "[dry-run] skipping libvirt/QEMU version checks (not installed yet)"; return; }
  local lv; lv=$(virsh --version 2>/dev/null || echo 0)
  info "libvirt $lv"
  if [[ $AUDIO_MODE == pipewire ]] && [[ $(printf '%s\n%s\n' "9.10.0" "$lv" | sort -V | head -n1) != 9.10.0 ]]; then
    warn "libvirt $lv is older than 9.10, which added the PipeWire audio backend; switching to --audio pulseaudio"
    AUDIO_MODE=pulseaudio
  fi
  if [[ $NET_MODE == passt ]] && [[ $(printf '%s\n%s\n' "9.0.0" "$lv" | sort -V | head -n1) != 9.0.0 ]]; then
    die "libvirt $lv is too old for --net passt (needs 9.0+); use the default --net slirp"
  fi
  if [[ $AUDIO_MODE != none ]]; then
    local drv="$AUDIO_MODE"; [[ $drv == pulseaudio ]] && drv=pa
    if qemu-system-x86_64 -audiodev help 2>/dev/null | grep -qx "$drv"; then
      info "QEMU audio driver '$drv' available"
    else
      warn "QEMU doesn't list the '$drv' audio driver (package qemu-system-gui provides it); the VM may start without sound"
    fi
  fi
}

# ------------------------------------------------------------- kvm access ---
ensure_kvm_access() {
  if [[ -w /dev/kvm ]]; then say "KVM: /dev/kvm is usable by $USER"; return; fi
  if id -nG "$USER" | grep -qw kvm; then
    warn "you're in the kvm group but this login predates it; log out and back in, then re-run"
    return
  fi
  say "KVM: $USER can't open /dev/kvm"
  if confirm "Add $USER to the 'kvm' group? (takes effect after you log out and in)"; then
    srun usermod -aG kvm "$USER"
    state_set ADDED_KVM_GROUP 1
    warn "log out and back in (or reboot), then re-run: $0"
    (( DRY_RUN )) || exit 0
  else
    die "the VM needs /dev/kvm"
  fi
}

# ------------------------------------------------------------- image --------
fetch_image() {
  if [[ -f $DISK_PATH ]]; then
    say "Disk: keeping existing $DISK_PATH (uninstall first for a fresh Volumio)"
    return
  fi
  local zip="$DATA_DIR/${IMAGE_URL##*/}" tmpdir
  run mkdir -p "$DATA_DIR"
  if [[ -f $zip ]] && unzip -tq "$zip" >/dev/null 2>&1; then
    say "Image: using cached $zip"
  else
    say "Downloading Volumio x86 image"
    info "$IMAGE_URL"
    info "(Volumio doesn't publish a checksum for it; the zip's own CRCs are checked)"
    run curl -fL --retry 3 --proto '=https' -o "$zip.part" "$IMAGE_URL"
    run unzip -tq "$zip.part"
    run mv "$zip.part" "$zip"
  fi
  say "Building the VM disk (${DISK_GB}G qcow2)"
  if (( DRY_RUN )); then
    info "[dry-run] unzip the .img from $zip, qemu-img convert to $DISK_PATH, resize to ${DISK_GB}G"
    return
  fi
  tmpdir=$(mktemp -d "$DATA_DIR/extract.XXXXXX")
  CLEANUP_DIR="$tmpdir"
  unzip -q "$zip" -d "$tmpdir"
  local img; img=$(find "$tmpdir" -maxdepth 2 -type f -name '*.img' | head -n1)
  [[ -n $img ]] || die "no .img inside $zip"
  qemu-img convert -p -f raw -O qcow2 "$img" "$DISK_PATH.part"
  qemu-img resize -q "$DISK_PATH.part" "${DISK_GB}G"
  mv "$DISK_PATH.part" "$DISK_PATH"
  rm -rf -- "$tmpdir"; CLEANUP_DIR=""
  info "disk ready: $DISK_PATH"
}

# ------------------------------------------------------------- domain -------
domain_xml() {
  local rt os_attr="" net_dev="" qemu_cmd="" sound="" audio=""
  rt="/run/user/$(id -u)"
  (( USE_UEFI )) && os_attr=" firmware='efi'"

  if [[ $NET_MODE == passt ]]; then
    net_dev="    <interface type='user'>
      <backend type='passt'/>
      <model type='e1000e'/>
      <portForward proto='tcp'>
        <range start='$HOST_PORT' to='$GUEST_PORT'/>
      </portForward>
    </interface>"
  else
    # libvirt's <portForward> only exists for passt, so slirp's hostfwd goes in directly.
    qemu_cmd="  <qemu:commandline>
    <qemu:arg value='-netdev'/>
    <qemu:arg value='user,id=l2gnet,hostfwd=tcp::$HOST_PORT-:$GUEST_PORT'/>
    <qemu:arg value='-device'/>
    <qemu:arg value='e1000e,netdev=l2gnet,bus=pcie.0,addr=0x10'/>
  </qemu:commandline>"
  fi

  case $AUDIO_MODE in
    pipewire)   audio="    <audio id='1' type='pipewire' runtimeDir='$rt'/>" ;;
    pulseaudio) audio="    <audio id='1' type='pulseaudio' serverName='unix:$rt/pulse/native'/>" ;;
  esac
  [[ $AUDIO_MODE != none ]] && sound="    <sound model='ich9'>
      <codec type='output'/>
      <audio id='1'/>
    </sound>"

  cat <<EOF
<domain type='kvm' xmlns:qemu='http://libvirt.org/schemas/domain/qemu/1.0'>
  <name>$VM_NAME</name>
${DOMAIN_UUID:+  <uuid>$DOMAIN_UUID</uuid>
}  <description>Volumio for Liner on the go. Managed by liner2go install.sh; edits get overwritten on re-run.</description>
  <memory unit='MiB'>$MEM_MIB</memory>
  <vcpu>$CPUS</vcpu>
  <os$os_attr>
    <type arch='x86_64' machine='q35'>hvm</type>
    <boot dev='hd'/>
  </os>
  <features><acpi/><apic/></features>
  <cpu mode='host-passthrough'/>
  <clock offset='utc'/>
  <on_poweroff>destroy</on_poweroff>
  <on_reboot>restart</on_reboot>
  <on_crash>destroy</on_crash>
  <devices>
    <disk type='file' device='disk'>
      <driver name='qemu' type='qcow2' discard='unmap'/>
      <source file='$DISK_PATH'/>
      <target dev='sda' bus='sata'/>
    </disk>
$net_dev
$sound
$audio
    <serial type='pty'/>
    <console type='pty'/>
    <graphics type='vnc' listen='127.0.0.1' autoport='yes'/>
    <video><model type='vga'/></video>
    <memballoon model='none'/>
  </devices>
$qemu_cmd
</domain>
EOF
}

define_domain() {
  say "Defining VM '$VM_NAME' (libvirt session, runs as $USER)"
  # Keep the existing UUID, or libvirt refuses to redefine a domain of the same name.
  DOMAIN_UUID=$(virsh_s domuuid "$VM_NAME" 2>/dev/null | xargs || true)
  local xml; xml=$(mktemp)
  domain_xml > "$xml"
  if (( DRY_RUN )); then
    info "[dry-run] virsh -c $LIBVIRT_URI define <<"
    sed 's/^/        /' "$xml"
  else
    virsh_s define "$xml" >/dev/null
    if [[ $(virsh_s domstate "$VM_NAME" 2>/dev/null) == running ]]; then
      warn "VM is running; config changes apply after: $0 stop && $0 start"
    fi
  fi
  rm -f "$xml"
  state_set HOST_PORT "$HOST_PORT"
  state_set UEFI "$USE_UEFI"
}

# ------------------------------------------------------------- firewall -----
open_firewall() {
  command -v ufw >/dev/null || { info "ufw not installed; nothing to open"; return; }
  if (( DRY_RUN )); then info "[dry-run] if ufw is active: ufw allow $HOST_PORT/tcp comment '$UFW_COMMENT'"; return; fi
  say "Firewall: checking ufw (needs sudo to read)"
  local st; st=$(sudo ufw status 2>/dev/null || true)
  if ! grep -q 'Status: active' <<<"$st"; then info "ufw inactive; nothing to open"; return; fi
  if grep -Eq "^$HOST_PORT/tcp +ALLOW" <<<"$st"; then info "port $HOST_PORT/tcp already allowed"; return; fi
  if confirm "ufw is active. Allow incoming TCP $HOST_PORT so Liner and your phone can reach Volumio?"; then
    srun ufw allow "$HOST_PORT/tcp" comment "$UFW_COMMENT"
    state_set UFW_RULE "$HOST_PORT/tcp"
  else
    warn "left closed; Liner won't reach Volumio until $HOST_PORT/tcp is allowed"
  fi
}

# ------------------------------------------------------------- mDNS ---------
# Volumio announces itself as _Volumio._tcp on port 3000 (TXT volumioName, UUID).
# Inside NAT that announcement never reaches the hotspot, so the laptop's Avahi
# announces it on the VM's behalf. Liner (with discovery) and the Volumio app
# can then find it by name; plain http://<host>.local:PORT works either way.
volumio_uuid() {
  curl -fsS --max-time 3 "http://127.0.0.1:$HOST_PORT/api/v1/getSystemInfo" 2>/dev/null \
    | sed -n 's/.*"id":"\([^"]*\)".*/\1/p' | head -n1 | tr -cd 'A-Za-z0-9-' || true
}
avahi_xml() {
  local uuid="${1:-}"
  cat <<EOF
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<!-- written by liner2go install.sh; removed by: install.sh uninstall -->
<service-group>
  <name>$MDNS_NAME</name>
  <service>
    <type>_Volumio._tcp</type>
    <port>$HOST_PORT</port>
    <txt-record>volumioName=$MDNS_NAME</txt-record>
EOF
  [[ -n $uuid ]] && printf '    <txt-record>UUID=%s</txt-record>\n' "$uuid"
  cat <<EOF
  </service>
</service-group>
EOF
}
publish_mdns() {
  (( PUBLISH_MDNS )) || { info "mDNS announcement skipped (--no-mdns)"; return; }
  local uuid=""; (( DRY_RUN )) || uuid=$(volumio_uuid)
  local tmp; tmp=$(mktemp); avahi_xml "$uuid" > "$tmp"
  if [[ -f $AVAHI_FILE ]] && cmp -s "$tmp" "$AVAHI_FILE"; then
    info "mDNS: already announcing '$MDNS_NAME' as a Volumio device"; rm -f "$tmp"; return
  fi
  say "mDNS: announce the VM as Volumio device '$MDNS_NAME' via Avahi"
  if confirm "Write $AVAHI_FILE?"; then
    srun install -m 0644 "$tmp" "$AVAHI_FILE"
    state_set AVAHI_FILE 1
    [[ -z $uuid ]] && info "(UUID gets added on a later run once Volumio is up)"
  fi
  rm -f "$tmp"
}

# ------------------------------------------------------------- start/stop ---
wait_for_volumio() {
  local i
  say "Waiting for Volumio on port $HOST_PORT (first boot can take a few minutes)"
  for ((i = 0; i < 60; i++)); do
    if curl -fsS --max-time 2 -o /dev/null "http://127.0.0.1:$HOST_PORT/api/v1/getState"; then
      info "Volumio is answering"; return 0
    fi
    sleep 5
  done
  warn "no answer yet; check with: $0 status  (or virt-manager / virsh -c $LIBVIRT_URI console $VM_NAME)"
  return 1
}

do_start() {
  if (( DRY_RUN )); then info "[dry-run] virsh -c $LIBVIRT_URI start $VM_NAME, then wait for port $HOST_PORT"; return; fi
  virsh_s dominfo "$VM_NAME" >/dev/null 2>&1 || die "VM not defined; run: $0 install"
  if [[ $(virsh_s domstate "$VM_NAME") == running ]]; then say "VM already running"
  else say "Starting $VM_NAME"; run virsh_s start "$VM_NAME" >/dev/null; fi
  (( DRY_RUN )) && return
  wait_for_volumio || true
  # fill in the UUID in the mDNS announcement once Volumio can tell us
  if (( PUBLISH_MDNS )) && [[ -f $AVAHI_FILE ]] && ! grep -q 'UUID=' "$AVAHI_FILE" && [[ -n $(volumio_uuid) ]]; then
    publish_mdns
  fi
}

do_stop() {
  virsh_s dominfo "$VM_NAME" >/dev/null 2>&1 || { info "VM not defined"; return; }
  [[ $(virsh_s domstate "$VM_NAME") == running ]] || { info "VM not running"; return; }
  say "Shutting down $VM_NAME"
  run virsh_s shutdown "$VM_NAME" >/dev/null
  (( DRY_RUN )) && return
  local i
  for ((i = 0; i < 24; i++)); do
    [[ $(virsh_s domstate "$VM_NAME") == running ]] || { info "stopped"; return; }
    sleep 5
  done
  warn "still running after 2 minutes; forcing off"
  virsh_s destroy "$VM_NAME" >/dev/null
}

do_status() {
  local host st sink=""
  host="$(hostname).local"
  st=$(virsh_s domstate "$VM_NAME" 2>/dev/null || echo "not defined")
  say "liner2go status"
  info "VM:        $st"
  if curl -fsS --max-time 2 -o /dev/null "http://127.0.0.1:$HOST_PORT/api/v1/getState" 2>/dev/null; then
    info "Volumio:   answering on port $HOST_PORT"
  else
    info "Volumio:   not answering on port $HOST_PORT"
  fi
  if (( HOST_PORT == 3000 )); then info "For Liner: Volumio server $host"; else info "For Liner: Volumio server $host:$HOST_PORT"; fi
  (( PUBLISH_MDNS )) && info "           (or 'Find Volumio on this network' in Liner's dashboard finds '$MDNS_NAME')"
  info "Web UI:    http://$host:$HOST_PORT"
  info "IPs now:   $(hostname -I 2>/dev/null | xargs || echo unknown)  (iPhone hotspot hands out 172.20.10.x)"
  if command -v wpctl >/dev/null; then
    sink=$(wpctl inspect @DEFAULT_AUDIO_SINK@ 2>/dev/null | sed -n 's/.*node.description = "\(.*\)"/\1/p' | head -n1 || true)
  elif command -v pactl >/dev/null; then
    sink=$(pactl get-default-sink 2>/dev/null || true)
  fi
  info "Audio out: ${sink:-unknown} (the VM plays to whatever this is; pair the speaker in KDE's Bluetooth settings)"
  if systemctl is-active --quiet avahi-daemon 2>/dev/null; then info "Avahi:     running"
  else warn "avahi-daemon not running, so $host won't resolve"; fi
}

# ------------------------------------------------------------- uninstall ----
do_uninstall() {
  say "Uninstalling liner2go"
  if virsh_s dominfo "$VM_NAME" >/dev/null 2>&1; then
    if confirm "Remove VM '$VM_NAME'?"; then
      [[ $(virsh_s domstate "$VM_NAME") == running ]] && run virsh_s destroy "$VM_NAME" >/dev/null
      if [[ $(state_get UEFI) == 1 ]]; then run virsh_s undefine --nvram "$VM_NAME" >/dev/null
      else run virsh_s undefine "$VM_NAME" >/dev/null; fi
    fi
  else
    info "VM not defined"
  fi

  local rule; rule=$(state_get UFW_RULE)
  if [[ -n $rule ]] && confirm "Remove the ufw rule this script added ($rule)?"; then
    srun ufw delete allow "$rule"
  fi
  if [[ $(state_get AVAHI_FILE) == 1 && -f $AVAHI_FILE ]] && confirm "Remove $AVAHI_FILE?"; then
    srun rm -f "$AVAHI_FILE"
  fi
  if [[ $(state_get ADDED_KVM_GROUP) == 1 ]]; then
    info "You were added to the 'kvm' group by this script. Left as is (other VMs may need it)."
    info "To undo: sudo gpasswd -d $USER kvm"
  fi
  local pk; pk=$(state_get INSTALLED_PKGS)
  if [[ -n $pk ]]; then
    info "Packages this script installed: $pk"
    if confirm "Remove those packages too? (say no if you use KVM/virt-manager for anything else)"; then
      # shellcheck disable=SC2086
      srun apt-get remove -y $pk
    fi
  fi
  if [[ -d $DATA_DIR ]] && confirm "Delete $DATA_DIR (VM disk, cached image, state)?"; then
    run rm -rf -- "$DATA_DIR"
  fi
  say "Done"
}

# ------------------------------------------------------------- main ---------
main() {
  (( DRY_RUN )) && say "DRY RUN: nothing will be changed"
  case $ACTION in
    install)
      preflight
      install_packages
      check_versions
      ensure_kvm_access
      fetch_image
      define_domain
      open_firewall
      publish_mdns
      if confirm "Start Volumio now?"; then do_start; fi
      (( DRY_RUN )) || do_status
      cat <<EOF

Next:
  1. Open http://$(hostname).local:$HOST_PORT and run Volumio's first-run wizard.
     Output device: pick the "HDA Intel" card. Tidal needs a MyVolumio plan.
  2. Join Liner to the iPhone hotspot. In its dashboard, under Volumio
     servers, use "Find Volumio on this network" (finds "$MDNS_NAME") or
     add $(hostname).local by address.
  3. Pair your Bluetooth speaker in KDE (System Settings > Bluetooth);
     the VM's sound follows the laptop's default output.
  Day to day: $0 start | stop | status
EOF
      ;;
    start)  preflight; do_start; do_status ;;
    stop)   do_stop ;;
    status) do_status ;;
    uninstall) do_uninstall ;;
  esac
}

main
