# Chapter 6: System Security Guide

## Core Idea
Never ship a QNX OS production system without both **security policies** (centralized privilege control) and **POSIX access controls** (permissions and ACLs). Instead of an all-powerful UID 0 (`root`), QNX OS isolates drivers and services in userspace and gates kernel/process-manager operations behind roughly 70 static **process manager (`procmgr`) abilities** plus extensible **custom abilities**. Pair centralized security policies (`secpolgenerate`, `secpolcompile`, `secpolpush`) with **Pathtrust** (`procnto -qt`), **QNX Trusted Disk (QTD)**, hardened `/proc` (`procnto -d 0777 -u 0777`), and compile-time binary defenses (`-fstack-protector-strong`, Full RELRO, PIE/ASLR, `-D_FORTIFY_SOURCE=2`) to enforce least privilege end-to-end.

## Frameworks Introduced
- **Centralized Security Policy Lifecycle**: Assign every long-lived process a unique security type (`on -T <type>`), generate baseline rules in unrestricted/monitored mode with `secpolgenerate` + `secpol-preload.so` + `libsecpol-gen.so.1`, audit and tighten rules (removing overly broad abilities like `iofunc/read`), compile on host with `secpolcompile`, embed at `/proc/boot/secpol.bin`, and enforce at boot with `secpolpush`.
- **Two-Stage Privilege Drop (`init` -> `run`)**: Start services with non-root UIDs/GIDs where possible (`on -u <uid>:<gid>`) or let legacy services drop privileges after initialization; call `secpol_transition_type(NULL, NULL, 0)` (which transitions `<type>` to `<type>__run` via `derive_type`) and fall back to `set_ids_from_arg()` / `procmgr_ability()` only when no security policy is active.
- **Layered Execution Trust (Secure Boot -> QTD -> Pathtrust)**: Verify boot stages cryptographically from hardware root of trust (MRK/CVK in OTP/EEPROM) through the IFS, extend integrity to read-only filesystems via `mount -t qtd`, and restrict binary/`dlopen()` execution with `procnto -qt` plus `PROCMGR_AID_PATH_TRUST` and `PROCMGR_AID_UNTRUSTED_EXEC`.
- **Resource Manager Defense-in-Depth**: Guard mountpoints with `secpol_resmgr_attach()`, enforce `IOFUNC_PC_CHOWN_RESTRICTED` and `IOFUNC_PC_ACL`, validate client message bounds strictly via `ctp->size` and `resmgr_msgget()`, and check per-request read/write modes or custom `secpol_check_permission()` policies on `_IO_DEVCTL`, `_IO_MSG`, and `message_attach()` handlers.

## Key Concepts
- **Abilities (`procmgr_ability`)**: Every process carries a **root set** (checked when effective UID is 0, all abilities enabled by default) and a **non-root set** (checked when effective UID is non-zero, non-privileged subset by default). Static constants use `PROCMGR_AID_<NAME>` (e.g., `PROCMGR_AID_MEM_PHYS`, `PROCMGR_AID_CHANNEL_CONNECT`, `PROCMGR_AID_SETTYPEID`); custom abilities are created/resolved at runtime via `procmgr_ability_create()` or `procmgr_ability_lookup()`. Abilities support **subranges** (numeric ranges or type-name lists for `settypeid` and `channel_connect`); spanning requests must fit inside a single subrange, and `secpolcompile` merges contiguous/overlapping ranges.
- **Security Policy Language**: Statements end in `;`, comments start with `#`:
  - `type <name>;` declares a security type (`default` is type ID 0—never assign it to real processes; `self` refers to the acting process's own type; `default_rules` applies defaults to any type with an `allow` rule).
  - `attribute <attr>;` groups types (`type foo_t, attr;`) so rules apply across sets.
  - `allow <ptype> <otype>:<class> <perm>;` grants abilities (`self:ability { nonroot ... }`), channel connections (`channel connect`), or custom class permissions (`class file { read write ... };`). Add `unlock` to permit runtime `procmgr_ability()` modifications, and `noinherit` (or `default_spawn_type`) to stop inheritance across spawns.
  - `allow_attach <ptype> [<ftype>+:]<path> [<chan_type>];` restricts `resmgr_attach()` / `name_attach()` paths (`*` wildcard, `...` subtree ellipsis, optional `_FTYPE_` prefix without `_FTYPE_`, e.g., `mount:/`). `allow_link` governs `pathmgr_symlink()` and cross-process `pathmgr_link()`.
  - `derive_type <src_type> <name> <dst_type>;` maps `secpol_transition_type()` and `secpol_posix_spawnattr_settypeid()` string names (`"run"`, `"child"`) to system-specific types.
  - `gain_priv:<ability>` or `gain_priv:<class>:<perm>:<type>` explicitly authorizes non-root type transitions that acquire higher privileges; prefer `secpollaunch` instead of granting `gain_priv`.
  - `mount_point <uid>:<gid> <perms_or_acl> <path>;` controls ownership, POSIX modes, and ACLs for `secpol_resmgr_attach()` paths without requiring the rest of secpol.
  - **Named Ranges**: Declare `range <name>;`, resolve device addresses/interrupts at boot from a range file (`ability_list : range_name : syspage:/memory/gpu`) via `secpolpush -r`. Define `asinfo` regions with `as_find()` + `as_add()` rather than `as_add_containing()` so regions do not split across hierarchy boundaries.
- **Pathtrust & QTD**: Enabling `procnto -qt` restricts execution and `dlopen()` to trusted filesystems (primary IFS is implicitly trusted; secondary filesystems require `-o trusted` and a provider holding `PROCMGR_AID_PATH_TRUST`, locked across UID drops). Untrusted filesystems ignore `setuid`/`setgid` (implicit `-o nosuid`) and require `PROCMGR_AID_UNTRUSTED_EXEC` to run binaries. Never store interpreters (such as Python) on trusted filesystems—pathtrust validates the interpreter binary, not the script it runs.
- **Hardened `/proc` & Application Groups**: Pass `-d 0777 -u 0777` to `procnto` to strip default `/proc/<pid>/*` access, then grant `PROCMGR_AID_XPROCESS_QUERY`, `PROCMGR_AID_XPROCESS_MEM_READ` (needed by `dumper`), or `PROCMGR_AID_XPROCESS_DEBUG` with UID subranges. Use `POSIX_SPAWN_NEWAPP` (requires `PROCMGR_AID_CHILD_NEWAPP`) and `SignalKill()` with `SIG_APPID` to isolate and signal application groups.
- **Fortified System Functions (`_FORTIFY_SOURCE=2`)**: Compile with `-D_FORTIFY_SOURCE=2` and `-O2` or `-Os` (disabled at `-O0`; avoid `-fno-builtin`). Level `2` checks struct member bounds (not just enclosing struct bounds) and blocks `%n` in format strings. Runtime violations write diagnostics to `/dev/tty` (override to stderr via `LIBC_FATAL_STDERR_`) and abort. Use `qchecksec` to inspect binaries and `.GCC.command.line` ELF sections to audit build flags.
- **Compiler & Runtime Defenses**: `qcc` enables `-fstack-protector-strong`, `-fpic`/`-fPIE`/`-pie`, and Full RELRO (`-Wl,-z,relro -Wl,-z,now`) by default; raw `ntoaarch64-gcc`/`ntox86_64-gcc` invocations do not enable `-fstack-protector-strong` implicitly. On AArch64, add `-mbranch-protection=pac-ret+leaf` (with startup `-U`) against ROP. Use `-Wvla-larger-than=4096` to prevent VLAs from jumping the stack guard page. Enable ASan (`-fsanitize=address -lasan`) and UBSan (`-fsanitize=undefined -lubsan`) in test builds, but never run ASan with ASLR enabled. Use `qcrypto` (with `NULL` tag) and `/dev/random`/`/dev/urandom` instead of `libc` RNG functions.
- **Monitoring (`libsecpolev` & `mkqnximage`)**: Build reference images with `mkqnximage` flags (`--pathtrust=yes`, `--qtd=yes`, `--secure-procfs=yes`, `--secpol=open|secure`, `--policy=...`, `--ablelock=yes`) and `diff` `output/build`. Programmatically capture policy events with `libsecpolev` (`secpolev_init()`, `secpolev_wait_event()`, `secpolev_get_dropped_count()`), assigning `PROCMGR_AID_TRACE` manually because `secpolgenerate` cannot auto-discover it.

## Mental Models
- **UID 0 is Legacy; Types + Abilities are Truth**: Treat `root` as a bootstrap convenience, not a security boundary. Every persistent service needs its own unique UID/GID *and* its own security type so neither POSIX checks nor policy rules bleed across services.
- **Path Permissions Do Not Protect Resource Managers**: Unlike traditional UNIX mountpoints backed by directory inodes, QNX pathname attachments live in `procnto`'s prefix space. Restricting `/dev` directory permissions will not stop a client from connecting to `/dev/serial`—only `allow_attach`, `channel connect` rules, and handler-level permission checks do.
- **Generated Policies are Drafts, Not Ship-Ready Artifacts**: `secpolgenerate` records *observed* behavior, including misconfigurations (e.g., granting `iofunc/read` when a file's POSIX permissions were too tight) and missing rare paths (which belong in compiled `.event` files via `secpolcompile -e` + `secpolgenerate -C load`). Always audit `/dev/secpolgenerate/policy`, `/dev/secpolgenerate/errors`, and `/dev/secpolgenerate/unused` before shipping.
- **Combine Messages Shift the Frame**: In a resource manager, `ctp->info.msglen` covers the *whole* combined message buffer, whereas `ctp->size` covers only the *current* embedded message. Mixing them up causes buffer overreads or truncated replies.

## Anti-patterns
- **Sharing a security type or UID across services**: Weakens isolation by merging privileges and disabling cross-UID kernel checks. Give every long-lived daemon its own UID, GID, and `<service>_t` type.
- **Using `scp` to fetch `/dev/secpolgenerate/policy`**: `scp` relies on `stat()` file size, which is meaningless for dynamically generated secpol files. Use `sftp` or `ssh root@<ip> cat /dev/secpolgenerate/policy`.
- **Relying on `ctp->info.msglen`, `msg->i.combine_len`, or `iofunc_devctl_verify()` in resource managers**: Use `ctp->size` for current message bounds, `ctp->rcvid != 0` to check if a reply is valid in a combine message, `resmgr_msgget()` instead of `MsgRead()`, and sanity-check `msg->i.nbytes` and signed `ocb->offset` explicitly.
- **Using `msg + 1` or deprecated `_DEVCTL_DATA()` for payloads**: Triggers `_FORTIFY_SOURCE=2` false-positive aborts. Use a C flexible array member (`char data[];`) or `_PAYLOAD_OF()`.
- **Using `procmgr_ability()` inside apps instead of `secpol`**: Hardcodes privilege assumptions inside binaries where integrators cannot audit them without source code, and cannot restrict `resmgr_attach()` paths or `ConnectAttach()` targets.
- **Putting interpreters on trusted filesystems or enabling `setuid` inside `chroot()`**: Untrusted scripts bypass pathtrust via trusted interpreters, and a chrooted `setuid` binary can read `/new_root/etc/shadow` or load malicious shared libraries. Also never ship `qconn` or `procnto -m~r` (ASLR disabled) in production, and avoid unioned filesystems (re-mount IFS at `/ifs`).

## Code Examples

### 1. Security Policy Language (`secpol.txt`)
```text
type random_t;
type sshd_t;
type sshd_run_t;
attribute net_service;
type sshd_worker_t, net_service;

# Derive post-init reduced-privilege type
derive_type sshd_t run sshd_run_t;

# Allow non-root random service to attach /dev/random and use I/O privileges
allow random_t self:ability {
    nonroot
    io
};
allow_attach random_t /dev/random;

# Allow sshd_t (and post-init sshd_run_t) to connect to random_t's channel
allow { sshd_t sshd_run_t } random_t:channel connect;

# Set mountpoint ownership and ACL via secpol_resmgr_attach()
mount_point 1000:1001 {
    rw-r--r--
    u:99:rw
    g:100:rw
} /dev/random;
```

### 2. Resource Manager Hardening (`libsecpol` + Bounds Validation)
```c
#include <secpol/secpol.h>
#include <sys/iofunc.h>
#include <sys/resmgr.h>

iofunc_attr_t io_attr;
iofunc_mount_t mattr;

iofunc_attr_init(&io_attr, S_IFREG | 0600, 0, 0);
iofunc_mount_init(&mattr, sizeof(mattr));
mattr.conf |= IOFUNC_PC_CHOWN_RESTRICTED | IOFUNC_PC_ACL;
io_attr.mount = &mattr;

bool perms_set = false;
int link_id = secpol_resmgr_attach(NULL, dpp, &resmgr_attr, "/dev/mydev",
                                   _FTYPE_ANY, 0, &connect_funcs, &io_funcs,
                                   &io_attr, &perms_set);

/* Drop initialization privileges via policy; fall back if no policy is active */
if (secpol_transition_type(NULL, NULL, 0) != 0) {
    /* Fallback: set_ids_from_arg(uid_arg) + procmgr_ability() */
}

/* Inside a message handler: validate ctp->size, not ctp->info.msglen */
if (ctp->size < (sizeof(msg->i) + extra)) {
    return EBADMSG;
}
```

### 3. Enabling Pathtrust + QTD in Mount Script
```sh
# Start devb-eide with locked path_trust ability so it survives UID drop
on -A allow,all,lock,path_trust devb-eide cam user=20:20 blk ...

# Mount integrity-protected QTD container, then QNX6 filesystem as trusted
mount -t qtd -o key=/proc/boot/qtd_public_key.pem -o trusted /dev/hd0t185 /dev/hd0t185-qnx6
mount -t qnx6 -o sync=optional,noatime -o trusted /dev/hd0t185-qnx6 /system
```

## Reference Tables

### Security Matrix (Threats -> QNX OS Mitigations)
| Security Problem / Attack | Mitigation in QNX OS |
|---|---|
| Data confidentiality at rest | File-based encryption (`fs-qnx6.so` encryption domains) |
| Data integrity and code signing | QNX Trusted Disk (QTD), Secure boot |
| Unrestricted access to resource managers | Security Policies, POSIX permissions / ACLs |
| Filesystem object access control | POSIX permissions / ACLs (`setfacl`, `umask`) |
| Untrusted code execution | Pathtrust (`procnto -qt`) |
| Redirect control flow | Full RELRO (`-Wl,-z,relro -Wl,-z,now`), AArch64 PAC (`-mbranch-protection=pac-ret+leaf`) |
| Repeatability of memory exploits | ASLR (`procnto -mr`, `-fPIE` / `-pie`) |
| Buffer / stack overflows | Fortified system functions (`-D_FORTIFY_SOURCE=2`), stack canaries (`-fstack-protector-strong`) |
| Revealing sensitive process info | Secure `/proc` (`procnto -d 0777 -u 0777`), Security Policies |
| Least-privilege execution | Security Policies, `procmgr` Abilities, POSIX permissions / ACLs |
| Device DMA to arbitrary memory | QNX System Memory Management Unit Manager (SMMUMAN) |
| Denial of Service / MITM | Resource limits (`setrlimit()`/`prlimit()`), network jails (`jail`) |

### Essential Abilities Reference
| Ability Name / Constant | Privileged | Purpose / Subrange |
|---|---|---|
| `pathspace` / `PROCMGR_AID_PATHSPACE` | Yes | Register names (`resmgr_attach()`) or `pathmgr_symlink()` |
| `channel_connect` / `PROCMGR_AID_CHANNEL_CONNECT` | Yes | Connect to channels with non-zero type ID; subrange = type IDs |
| `settypeid` / `PROCMGR_AID_SETTYPEID` | Yes | Transition own type or set child type on spawn; subrange = type IDs |
| `path_trust` / `PROCMGR_AID_PATH_TRUST` | Yes | Provide or request `-o trusted` filesystem mounts |
| `untrusted_exec` / `PROCMGR_AID_UNTRUSTED_EXEC` | No | Execute binaries from untrusted filesystems |
| `prot_exec` / `PROCMGR_AID_PROT_EXEC` | No | `mmap()` file with `PROT_EXEC` without `PROT_WRITE` |
| `prot_write_and_exec` / `PROCMGR_AID_PROT_WRITE_AND_EXEC` | No | `mmap()` / `mprotect()` with writable + executable mapping |
| `xprocess_query` / `PROCMGR_AID_XPROCESS_QUERY` | Yes | Read `/proc/<pid>/*` (except `as`) across UIDs; subrange = UIDs |
| `xprocess_mem_read` / `PROCMGR_AID_XPROCESS_MEM_READ` | Yes | Read `/proc/<pid>/as` (`dumper`, `pidin`, debugger); subrange = UIDs |
| `xprocess_debug` / `PROCMGR_AID_XPROCESS_DEBUG` | Yes | Write `/proc/<pid>/as` or `ctl` for debugging; subrange = UIDs |
| `iofunc/read` / `IOFUNC_ABILITY_READ` (custom) | Custom | Bypass POSIX read permissions—audit and eliminate via ACLs/GIDs |
| `iofunc/exec` / `IOFUNC_ABILITY_EXEC` (custom) | Custom | Bypass POSIX directory search/exec permissions—audit and eliminate |

## Worked Example
**Bootstrapping, Auditing, and Enforcing a Security Policy with `secpolgenerate`**

1. **Label every persistent process in the IFS startup script** (assigning unique non-root UIDs/GIDs and types):
   ```sh
   secpolgenerate -u -t 100
   LD_PRELOAD=secpol-preload.so
   procmgr_symlink /proc/boot/libsecpol-gen.so.1 /proc/boot/libsecpol.so.1
   secpolpush

   on -T slogger2_t slogger2 -U 20:20
   on -u 21:21 -T pipe_t pipe
   on -u 22:21 -T random_t random
   on -T devb_t -u 23 devb-eide blk cache=64M,auto=partition,vnode=2000,ncache=2000,noatime,commit=low
   ```
   Here `-u` runs unrestricted so normal boot and test workloads succeed, `-t 100` reserves type slots (rule of thumb: `2 * services + 20`), `secpol-preload.so` logs paths requiring `iofunc/read` or `iofunc/exec`, and `libsecpol-gen.so.1` stubs `libsecpol.so.1` so `secpol_transition_type()` calls record `<type>__run` transitions.
2. **Verify type coverage and extract the generated policy**:
   Run `pidin -f a_n` on the target to confirm every persistent process has a type (processes calling `secpol_transition_type(NULL, NULL, 0)` appear as `slogger2_t__run`, `devb_t__run`). Exercise all production code paths, then pull `/dev/secpolgenerate/policy` onto the host with `sftp` or `ssh root@<ip-address> cat /dev/secpolgenerate/policy > policy` (avoid `scp`, which breaks on dynamic zero-size `stat()`).
3. **Audit and compile**:
   Inspect `policy` for `iofunc/read` or `iofunc/exec` (fix file ownership, supplementary GIDs, or ACLs instead of keeping bypass abilities) and collapse repetitive device paths with wildcards (`allow_attach devc_pty_t { /dev/ttyp* /dev/ptyp* };`). Inject rare-event abilities (e.g., `path_trust` for occasional trusted mounts) via `secpolcompile -e -o devb_pt.event devb_pt.txt` and `secpolgenerate -C load devb_pt.event`. Compile the final policy on the host:
   ```sh
   secpolcompile -o secpol.bin policy
   ```
4. **Enforce and iterate**:
   Place `secpol.bin` at `/proc/boot/secpol.bin` in the IFS, remove the three `secpolgenerate` / `LD_PRELOAD` / `procmgr_symlink` lines, rebuild, and reboot with `secpolpush`. For incremental updates on a new service (`gps_track_t`), selectively unrestrict only that type via `secpolgenerate.cfg` (`type gps_track_t unrestricted`) and `secpolgenerate -t 0 -c /etc/secpolgenerate.cfg`, then merge deltas from `/dev/secpolgenerate/policy`, diagnose denials in `/dev/secpolgenerate/errors`, and prune stale rules flagged in `/dev/secpolgenerate/unused`.

## Key Takeaways
- Ship production QNX systems only with **both** an enforced security policy (`secpolpush`) and POSIX permissions/ACLs; never run persistent services as UID 0 or type `default`.
- Prefer centralized security policies + `libsecpol` (`secpol_transition_type()`, `secpol_resmgr_attach()`, `secpol_posix_spawnattr_settypeid()`) over hardcoded `procmgr_ability()` calls.
- Harden binaries at build time (`-D_FORTIFY_SOURCE=2` with `-O2`/`-Os`, `-fstack-protector-strong`, Full RELRO, PIE/ASLR) and verify with `qchecksec` and `elfnote -t QNT_STACK`.
- Lock down the execution surface with `procnto -qt` (Pathtrust + QTD), `procnto -d 0777 -u 0777` (secure `/proc`), and `mkqnximage` comparison diffs before deployment.
- In resource managers, validate `ctp->size` (not `ctp->info.msglen`), guard signed `ocb->offset` and `msg->i.nbytes`, and enforce explicit permission checks on `_IO_DEVCTL`, `_IO_MSG`, and `message_attach()` handlers.

## Connects To
- **Ch 2 (System Architecture)**: User-space driver isolation, `procnto` command-line flags (`-mr`, `-qt`, `-d 0777 -u 0777`), `ChannelCreate()` / `_NTO_CHF_PRIVATE`, `pathmgr_symlink()`, and `sigevent` registration (`MsgRegisterEvent()`).
- **Ch 3 (OS Components & Operations)**: IFS buildfiles (`[prefix=]`, `[mount=/ifs]`), `mkqnximage`, SMMUMAN DMA containment, and `slm` / `plms`.
- **Ch 5 (Programming)**: `resmgr_attach()` vs. `secpol_resmgr_attach()`, combine message layout (`ctp->size`, `ctp->offset`, `resmgr_msgget()`), and `iofunc_mount_t` flags (`IOFUNC_PC_CHOWN_RESTRICTED`, `IOFUNC_PC_ACL`).
- **Ch 7 (Utilities & Libraries)**: `on`, `pidin -f a_n`, `qchecksec`, `elfnote`, `mount`, `setfacl`/`getfacl`, and `qcrypto`.
