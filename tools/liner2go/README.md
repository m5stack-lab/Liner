# liner2go

Volumio in a small VM on a Kubuntu laptop, so Liner can show what's playing anywhere: laptop and Liner both on the iPhone hotspot, sound out to a Bluetooth speaker.

```
iPhone hotspot (172.20.10.x)
 ├── Liner (ESP32 e-paper)  ──polls──▶  thinkpad.local:3000
 └── ThinkPad (Kubuntu / m0n0)
      ├── port 3000 ──forward──▶ Volumio VM :3000
      └── PipeWire ◀── VM sound card ── Volumio ──▶ default output (BT speaker)
```

## Quick start

```bash
chmod +x install.sh
./install.sh --dry-run     # see every change first
./install.sh               # install; asks before each system change
./install.sh status        # the host/port to give Liner
```

Then open `http://<laptop>.local:3000`, run Volumio's first-run wizard, pick the **HDA Intel** output, and sign in to MyVolumio for Tidal (paid plan). Join Liner to the hotspot, then in its dashboard under **Volumio servers** use **Find Volumio on this network** (it shows up as `liner2go`) or **Add one by address** with `<laptop>.local`. With Liner's auto-switch on, it falls back to this server when your home Volumio isn't reachable.

Day to day: `./install.sh start`, `./install.sh stop`, `./install.sh status`.

## Options

| Flag | Default | What it does |
|---|---|---|
| `--dry-run` | off | Print every change, make none |
| `-y`, `--yes` | off | Answer yes to every prompt |
| `--image-url URL` | Volumio 4.262 x86 zip | Different Volumio image (https only) |
| `--mem MIB` / `--cpus N` / `--disk GB` | 1024 / 2 / 16 | VM size |
| `--host-port N` | 3000 | Laptop port forwarded to Volumio's 3000. Liner v1.10+ picks the port up from its network search, or add the server as `host:port`; older Liner polls 3000 only |
| `--net slirp\|passt` | slirp | User-mode network backend |
| `--audio pipewire\|pulseaudio\|none` | pipewire | VM sound backend |
| `--uefi` | off | Boot with OVMF instead of BIOS |
| `--mdns-name NAME` | liner2go | Name it's announced under as a Volumio device |
| `--no-mdns` | off | Skip the mDNS announcement |
| `--virt-manager` | off | Also install the virt-manager GUI |

## What it changes

Every item below is asked about first, and is skipped if it's already in place, so re-running is safe.

- **Packages (apt):** `qemu-system-x86 qemu-utils qemu-system-gui libvirt-daemon libvirt-daemon-driver-qemu libvirt-clients unzip curl avahi-daemon avahi-utils`, plus `passt`, `ovmf` or `virt-manager` when those flags are used. Only missing ones are installed, and only those are offered for removal on uninstall.
- **kvm group:** adds you to it only if `/dev/kvm` isn't already usable. Needs a log out and in.
- **ufw:** if ufw is active, `ufw allow <port>/tcp comment 'liner2go volumio'`.
- **Avahi:** `/etc/avahi/services/liner2go-volumio.service` announces the VM as a `_Volumio._tcp` device (the same service Volumio itself announces), so discovery-aware clients can find it through the NAT.
- **Your home dir:** `~/.local/share/liner2go/` holds the cached image zip, the VM disk (`volumio.qcow2`) and a small `state` file recording what the script changed.
- **libvirt (session):** one VM, `liner2go-volumio`, in `qemu:///session`. It doesn't show under the system connection; in virt-manager add a "QEMU/KVM User session" connection to see it.

Nothing else on the system is touched: no bridges, no iptables/nftables rules, no libvirt hooks, no root-owned VM.

## How it works, and why

- **Session-mode VM.** QEMU runs as you, not as `libvirt-qemu`. That's what lets it join your PipeWire session, so the VM's sound card plays to whatever KDE's default output is. Pair the Bluetooth speaker in KDE and the VM follows it; nothing Bluetooth runs inside the VM.
- **User-mode NAT with a port forward.** Bridging doesn't work over Wi-Fi client links like a hotspot, so the VM sits behind QEMU's own NAT and port 3000 on every laptop address forwards to it. When the hotspot hands out a new IP, nothing needs changing. Liner uses the `.local` name that Avahi already announces for the laptop, which is also what its network search saves.
- **Disk.** Volumio's x86 image is used directly as the VM's SATA disk (converted to qcow2 and grown to 16 GB), the same approach as the Volumio community's Proxmox guide.

## Uninstall

```bash
./install.sh uninstall            # asks about each piece
./install.sh uninstall --dry-run  # see what it would remove
```

It removes the VM, the ufw rule and Avahi file it added, optionally the packages it installed, and `~/.local/share/liner2go`. It leaves you in the kvm group and prints the command to undo that.

## Tested vs untested

Checked in a cloud Ubuntu 24.04 box (same base as Kubuntu 24.04), not on the ThinkPad:

- `shellcheck` clean; dry-runs of install, uninstall and status.
- The generated VM definition validates against libvirt's schema for all option combinations.
- In libvirt session mode the VM defines, re-defines (re-run) and starts; port 3000 listens on the host; QEMU joins a running PipeWire as an audio node.
- The mDNS service file is well-formed and picks up Volumio's UUID from a mock API.

Not tested, because the sandbox has no KVM and couldn't download Volumio's image:

- Volumio actually booting from the image in this VM, and its first-boot resize.
- Real sound to a Bluetooth speaker (PipeWire routing via WirePlumber).
- Liner finding and polling it over a real iPhone hotspot.
- Whether the Volumio phone app lists the mDNS-announced device.
- `--net passt` start (Ubuntu's AppArmor has had passt issues) and `--uefi` boot.

## Notes

- Start the VM from your desktop session. With `--audio pipewire`, QEMU refuses to start if PipeWire isn't running for you.
- Tidal through Volumio needs a paid MyVolumio plan, and streams over the hotspot's cellular data.
- Volumio's image URL is pinned to 4.262 (from Volumio's Get Started page, December 2026); Volumio publishes no checksum for it, so only the zip's own CRCs are checked. Pass `--image-url` for a newer build.
- Volumio announces itself as `_Volumio._tcp`, but that announcement stays inside the VM's NAT. The Avahi file announces it again from the laptop, with the laptop's `.local` name, the forwarded port and `volumioName`, which is what Liner v1.10's server search reads. Without it (`--no-mdns`), add the server to Liner by address.
