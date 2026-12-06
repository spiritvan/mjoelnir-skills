# Design Patterns & Workflows — QNX SDP 8.0

Actionable architectural and implementation patterns extracted across all 8 guides.

## Hierarchical Send/Receive/Reply with Event Back-Channel
**When to use**: Cooperating QNX servers and clients need bidirectional notifications without risking mutual-send IPC deadlock.
**How**: Arrange threads and processes in a strict DAG so `MsgSend*()` calls go strictly upward toward lower-level or parent servers. When a lower server must notify a client asynchronously, have the client register a `sigevent` via `MsgRegisterEvent()` and pass it to the server so the server replies immediately and later calls nonblocking `MsgDeliverEvent()`. For worker pools, have workers `MsgSend()` upward to report ready and let the server withhold `MsgReply()` until work arrives.
**Trade-offs**: Eliminates cyclic IPC deadlocks by construction, at the cost of tracking deferred `rcvid_t` handles or `sigevent` cookies. (Ch 2, Ch 5)

## Side-Channel IPC Isolation
**When to use**: Attaching custom client IPC connections with `ConnectAttach()`.
**How**: Pass `_NTO_SIDE_CHANNEL` as the `index` parameter (and `_NTO_COF_CLOEXEC` when appropriate) so the connection ID allocates outside POSIX file descriptor space.
**Trade-offs**: Prevents `printf()`/fd `0`–`2` collisions and stops `fork()`/`exec*()` from duplicating the connection and firing unexpected `_IO_DUP` messages, though side channels cannot be passed to POSIX `read()` or `select()`. (Ch 7)

## Resource Manager Extension by Wrapper Structs
**When to use**: A resource manager needs custom per-device state or per-open session state alongside `iofunc_*_default()` POSIX handlers.
**How**: `#define IOFUNC_ATTR_T struct my_dev` and `IOFUNC_OCB_T struct my_ocb` before `#include <sys/iofunc.h>`, place `iofunc_attr_t` / `iofunc_ocb_t` as the **first member** of each wrapper struct, include `<sys/resmgr.h>` and `<sys/dispatch.h>` afterward, and attach custom `ocb_calloc`/`ocb_free` via `iofunc_mount_t`.
**Trade-offs**: Zero extra pointer indirection and full compatibility with `iofunc_*_default()` combine-message handling, at the cost of strict header include ordering and struct layout discipline. (Ch 2, Ch 5)

## Deferred Blocking I/O with Safe Unblock & Close Cleanup
**When to use**: A resource manager cannot satisfy `read()`, `write()`, or `devctl()` immediately and the client did not open with `O_NONBLOCK`.
**How**: Call `iofunc_read_verify(..., &nonblock)` (returning `EAGAIN` if `nonblock != 0`); otherwise enqueue `(rcvid, ctp->info.coid, ctp->info.scoid)` and return `_RESMGR_NOREPLY`. Enable `_NTO_CHF_UNBLOCK` on the channel, implement `io_unblock` (checking `MsgInfo()` for `_NTO_MI_UNBLOCK_REQ` after `iofunc_unblock_default()`), and implement `io_close_dup` (locking `ocb->attr`, then calling `MsgError(rcvid, EBADF)` on matching `coid`/`scoid`). Later replies must call `MsgReply()` with the saved `rcvid_t`—never `resmgr_msgreply()`.
**Trade-offs**: Supports blocking POSIX clients without stalling the thread pool, at the cost of explicit queue synchronization and double-reply guards. (Ch 5)

## Shared Memory Synchronized by Message Passing
**When to use**: Moving high-bandwidth bulk buffers (video frames, sensor arrays, graphics buffers) across processes where inline IPC copying is too expensive.
**How**: Allocate shared memory with `shm_open()` + `ftruncate()`/`shm_ctl()` (`SHMCTL_SEAL` when passing FDs externally) + `mmap()`, then pass offsets inside a `MsgSend()` request. Because the client stays `STATE_REPLY`-blocked until `MsgReply()`, the server can read or fill the shared region without extra locks; for interprocess locks, initialize mutexes/condvars with `PTHREAD_PROCESS_SHARED` in cached memory.
**Trade-offs**: Maximizes throughput and avoids synchronization overhead on large transfers, while requiring offset-based addressing across virtual address spaces. (Ch 2, Ch 4)

## Two-Stage Service Privilege Drop (`secpol_transition_type`)
**When to use**: Services and drivers need elevated startup abilities (`mem_phys`, `pathspace`, `io`) during initialization but must run unprivileged afterward, both with and without security policies.
**How**: Start non-root via `on -u <uid>:<gid> -T <init_type>` (or `-U` if single-phase), attach paths with `secpol_resmgr_attach()`, and call `secpol_transition_type(NULL, NULL, 0)` once init completes (or write `drop_privileges` to `/dev/screen/command` for Screen). Fall back to `set_ids_from_arg()` and `procmgr_ability()` (`PROCMGR_AOP_DENY | PROCMGR_AOP_LOCK | PROCMGR_AID_EOL`) only when no policy is active.
**Trade-offs**: Centralizes privilege auditing in `secpol.txt` and prevents post-start `chmod`/`chown` race conditions, at the cost of maintaining `derive_type` rules per service. (Ch 4, Ch 5, Ch 6, Ch 8)

## Incremental Security Policy Generation
**When to use**: Bootstrapping a system security policy or adding a new service without guessing abilities by hand.
**How**: Boot with `secpolgenerate -u -t <N>`, `LD_PRELOAD=secpol-preload.so`, and `libsecpol-gen.so.1` symlinked to `libsecpol.so.1`; pull `/dev/secpolgenerate/policy` via `sftp` or `ssh ... cat` (never `scp`), eliminate `iofunc/read` and `iofunc/exec` by fixing POSIX ownership/ACLs, inject rare paths via `secpolcompile -e`, compile with `secpolcompile`, and enforce with `secpolpush`. Update existing policies selectively using `secpolgenerate.cfg` (`type <t> unrestricted`).
**Trade-offs**: Captures real runtime dependencies rapidly, but requires careful auditing of `policy`, `errors`, and `unused` so dev shortcuts never ship. (Ch 6)

## Trusted Execution Chain (Secure Boot + QTD + Pathtrust)
**When to use**: Production targets where compromising one userspace daemon must not allow execution of arbitrary binaries or `dlopen()` libraries from writable storage.
**How**: Verify boot stages through the IFS, sign secondary read-only partitions with QTD (`mount -t qtd -o trusted`), start `procnto -qt`, grant `devb-*` locked `PROCMGR_AID_PATH_TRUST` across UID drops, mount system partitions `-o trusted`, keep interpreters off trusted mounts, and reserve `PROCMGR_AID_UNTRUSTED_EXEC` for isolated third-party runners.
**Trade-offs**: Blocks native binary injection and neutralizes `setuid` on untrusted mounts, while adding image-signing overhead. (Ch 6)

## Minimal Primary IFS + Interleaved Boot & Deferred Launch
**When to use**: Boot latency is dominated by flash-to-RAM IFS copy or `waitfor` polling stalls.
**How**: Keep the primary IFS minimal (`startup-*`, `procnto-smp-instr`, `libc.so`, `ldqnx-64.so.2`, serial/flash/display drivers), redirect `stdin`/`stdout`/`stderr` early with `reopen /dev/ser1`, launch independent hardware drivers before issuing `waitfor` checks so their 100 ms `stat()` polls overlap, and move remaining apps to secondary IFS, `mkefs` (odd `spare_blocks`), or `fs-qnx6.so` launched via `slm`/`plms`.
**Trade-offs**: Cuts cold-boot copy time and UART interrupt stalls, at the cost of per-binary flash reads when launching secondary apps. (Ch 3)

## Multi-Stack `io-sock` Partitioning & Explicit Bring-Up
**When to use**: Isolating network planes across NICs or migrating `io-pkt` startup scripts to `io-sock`.
**How**: Launch isolated stacks with `-o prefix=/alt`, disable Plug and Play via `sysctl qnx.pnp.pci=0` (or `ofw`/`usb`), attach specific devices with `mount -T io-sock -o prefix=/alt qnxdev=... devs-*.so`, and synchronize interfaces with `if_up -p <iface>` before `ifconfig` (or run `dhcpcd -bqq` backed by `toybox` utilities and writable `/var/run`).
**Trade-offs**: Isolates fault domains and eliminates `waitfor /dev/socket` races, at the cost of explicit module/device configuration. (Ch 3, Ch 8)

## Double-Buffered Screen Loop & `wfd-server` Partitioning
**When to use**: Rendering Screen UI/GPU frames cleanly, or sharing one display across safety-critical direct WFD clients and Screen.
**How**: Set `SCREEN_PROPERTY_USAGE` before `screen_create_window_buffers(win, 2)`, query `SCREEN_PROPERTY_RENDER_BUFFERS` at the top of every loop iteration, draw into `buf[0]`, and call `screen_post_window()`. For mixed-criticality displays, start `wfd-server -c graphics.conf` before `screen`, set `wfd-dlls = libWFDclient.so`, partition pipelines across `wfd-server-config-device1` and `device2+`, and move `alloc-config` to `wfd-server-alloc-config`.
**Trade-offs**: Prevents buffer-rotation bugs and isolates critical display pipelines, while requiring single-thread window ownership and explicit pipeline partitioning. (Ch 4)

## Deferred-Status & Tag-Routed Libraries (`libjson`, `libqcrypto`)
**When to use**: Parsing JSON configs cleanly or integrating cryptographic algorithms without hardcoding OpenSSL/Certicom backends.
**How**: In `libjson`, pre-initialize optional fields, push/read keys, and check `json_decoder_get_status(dec, true)` once before `json_decoder_destroy()`. In `libqcrypto`, initialize with `qcrypto_init(QCRYPTO_INIT_LAZY, NULL)`, request primitives by lowercase name, query digest/output sizes dynamically, and route to `openssl-3`/`certicom`/`tomcrypt` via `/etc/qcrypto.conf` tags.
**Trade-offs**: Eliminates boilerplate and decouples crypto providers from compiled binaries, provided `libjson` strings are copied before decoder destruction and `/etc/qcrypto.conf` is deployed. (Ch 7, Ch 8)
