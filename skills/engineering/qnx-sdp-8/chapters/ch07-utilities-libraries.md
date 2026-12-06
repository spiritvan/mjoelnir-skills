# Chapter 7: Utilities & Libraries

## Core Idea

QNX SDP 8.0 ships twelve distinct reference manuals in this volume—not as isolated API catalogs, but as four operational toolkits you combine every day when building, securing, and debugging a target image:

1. **Runtime diagnostics, launch, and build utilities** (`Utilities Reference`, `Introspection API Reference`, `QNX Helpers Developer's Guide`) to inspect threads, capture `slogger2` logs, enforce process abilities at launch, build IFS images, and eliminate boilerplate in C services.
2. **Microkernel C and IPC primitives** (`C Library Reference`) pairing POSIX 1003.1 and C99/C11 APIs with QNX OS extensions (`ChannelCreate()`, `ConnectAttach()`, `MsgSend()`, `ThreadCtl()`, `procmgr_ability()`, `devctl()`).
3. **Structured data, security, and wireless libraries** (`JSON Library Reference`, `QNX Cryptography Library`, `QNX devcrypto Service`, `PAM Reference`, `WPA Control Interface Reference`) for configuration parsing, plugin-routed cryptography, pluggable authentication, and Wi-Fi station control.
4. **Hardware bus and device-control frameworks** (`Devctl and Ioctl Commands`, `GPIO Framework`, `SPI Framework Technote`) defining typed `devctl()`/`ioctl()` contracts and resource-manager driver architectures for peripherals.

Use this chapter as an action-oriented router: pick the right tool or library layer first, verify its exact error-return contract and safety classification, and avoid mixing legacy compatibility layers into new production code.

## Frameworks Introduced

- **Process Launch & Diagnostics Stack (`on`, `pidin`, `slog2info`, `slay`, `hogs`, `top`, `tracelogger`)**: Launch processes with explicit CPU affinity, scheduling policy, security type (`-T`), and abilities (`-A`); inspect live thread blocking states and memory mappings (`pidin`), stream kernel-timestamped shared-memory logs (`slog2info`), and profile CPU consumers (`hogs`, `top`, `tracelogger`).
- **System Introspection & Dumper API (`libintrospection`)**: Query PIDs, process/thread status, registers, virtual/physical regions, and process memory via `<sys/introspection.h>` without walking `/proc`, and register custom core-dump handlers via `_PROC_COREDUMP_REGISTER_EVENT` and `_PROC_COREDUMP_CONT_TERM`.
- **QNX Helpers (`qh`)**: Standardize `slogger2` context setup (`QH_LOG_DEFAULT_CONTEXT_INIT()`), bounds-checked integer string parsing (`qh_str_to_int32()`), `errno`-safe file closing (`qh_close()`), compile-time constant endian macros (`ENDIAN_*_CONST`), and GCC attribute wrappers (`<qh/attr.h>`).
- **Typed Device Control (`devctl()` / `ioctl()` + `__DIO*`)**: Send direction- and size-encoded commands (`__DION`, `__DIOF`, `__DIOT`, `__DIOTF`) to resource managers; `ioctl()` is built on top of `devctl()` and shares the same two high-order direction bits.
- **GPIO Framework (`libgpio` + `io-gpio` + `gpio_hw_xxx.so`)**: Separate client calls (`<hw/gpio_api.h>`) from board-specific register manipulation (`<hw/gpio_hw.h>`, `gpio_hwmod_t`, `hwmod_funcs_t`) across an IPC resource-manager boundary.
- **SPI Framework (`io-spi` + `spi-XXX`)**: Compile the `io-spi` resource manager directly into a single board driver binary (`spi-XXX`) configured by `/etc/system/config/spi/spi.conf`, exposing `/dev/io-spi/spi0/dev0` via POSIX I/O and `DCMD_SPI_*` `devctl()` commands.
- **QNX Cryptography Shim (`libqcrypto` / `qcrypto`) & Legacy `devcrypto`**: Route cryptographic primitives (`aes-128-cbc`, `sha256`, `rsa-with-sha256`) at runtime through `/etc/qcrypto.conf` tag matching to plugins (`qcrypto-openssl-3.so`, `qcrypto-certicom.so`, TomCrypt). Reserve `/dev/crypto` (`devcr`, `<dev/crypto/cryptodev.h>`) strictly for legacy OpenBSD-style `ioctl()` compatibility.
- **JSON Encoder/Decoder (`libjson`)**: Parse and generate JSON trees (`<sys/json.h>`) using a deferred-error-status state machine (`json_decoder_get_status()`, `json_encoder_get_status()`) or one-shot `jsnprintf()` formatting.
- **OpenPAM (`libpam.so`) & WPA Control (`libwpactrl-ver.so`)**: Stack `auth`, `account`, `session`, and `password` module chains in `/etc/pam.d/` without recompiling login services; control `wpa_supplicant` or `hostapd` over Unix domain sockets via `<wpa_ctrl.h>`.

## Key Concepts

### 1. C Library Return-Value, `errno`, and Safety Disciplines
- **Never assume undocumented success values**: Many QNX C library functions document only `-1` on error (for instance, `MsgReply()`). Test `if (fn() == -1)` rather than `if (fn() == EOK)` unless `EOK` is explicitly specified as the return value (as in `devctl()`, `procmgr_ability()`, and `qh_str_to_*()`).
- **`MsgSend()` vs. `_r` kernel-call variants**: Standard kernel calls (`ChannelCreate()`, `ConnectAttach()`, `MsgSend()`, `ThreadCtl()`) return `-1` and set `errno`. Their `_r` twins (`ChannelCreate_r()`, `ConnectAttach_r()`, `MsgSend_r()`, `ThreadCtl_r()`) return the negative error code directly and never touch `errno`—use `_r` variants in low-level libraries or signal-sensitive paths where preserving `errno` matters.
- **Microkernel `errno` propagation**: Because much of `libc` rides on `MsgSend()`, functions interacting with resource managers can surface `MsgSend()` errors (`ESRCH`, `EBADF`, `ETIMEDOUT`, `ESRVRFAULT`) or any error code a server passes to `MsgError()`.
- **Three-axis function safety**: Every entry reports **Cancellation point**, **Signal handler**, and **Thread** safety. Even signal-safe functions can overwrite `errno` on failure, so signal handlers that call library routines must save `errno` on entry and restore it on exit. Note that the kernel saves and restores FPU context around signal handlers, making floating-point math safe inside handlers.

### 2. Connection Space, Channels, and Priority Inheritance
- **Side-channel isolation**: When calling `ConnectAttach()`, pass `_NTO_SIDE_CHANNEL` as the `index` parameter. Without it, `ConnectAttach()` allocates from POSIX file descriptor space—risking collisions with `stdin`/`stdout`/`stderr` (fds `0`, `1`, `2`) and causing `fork()`/`exec*()` to duplicate the connection and send an unexpected `_IO_DUP` (`0x115`) message to the server.
- **Channel flags shape server behavior**: `ChannelCreate()` enables priority inheritance by default so receivers run at the sender's priority and avoid priority inversion; pass `_NTO_CHF_FIXED_PRIORITY` only when you explicitly want to disable inheritance. Pass `_NTO_CHF_PRIVATE` to block external `ConnectAttach()` calls with `EPERM`, and `_NTO_CHF_DISCONNECT` if the server tracks per-client state—but remember that when `_NTO_CHF_DISCONNECT` is set, the server **must** call `ConnectDetach(scoid)` upon receiving `_PULSE_CODE_DISCONNECT` or leak server connection IDs until exhaustion.

### 3. `devctl()` vs. `ioctl()` and the 16 KB Payload Ceiling
- `devctl()` returns `EOK` on success or an `errno` value directly (not `-1`), whereas `ioctl()` returns `-1` and sets `errno`.
- Both `__DIO*` (`__DION`, `__DIOF`, `__DIOT`, `__DIOTF`) and `_IO*` (`_IO`, `_IOR`, `_IOW`, `_IOWR`) encode the transfer direction in the upper two bits of the command word. Consequently, **the structure passed as the third macro argument must be strictly smaller than `2^14 == 16 KB`**; larger structs corrupt the direction bits.

### 4. Least-Privilege Launch and Policy vs. `procmgr_ability()`
- Prefer `on -T type` with a compiled security policy (`/proc/boot/secpol.bin`) over ad-hoc `procmgr_ability()` calls in C or `on -A` flags. Run `secpolmonitor` to discover which abilities a binary actually exercises before locking down its policy.
- In `pidin`, the depth of visible process state scales with caller abilities: unprivileged callers see basic process rows, `PROCMGR_AID_XPROCESS_QUERY` unlocks extended state, and adding `PROCMGR_AID_XPROCESS_MEM_READ` grants full memory/environment inspection.

## Mental Models

1. **"Everything is a `MsgSend` over an fd or side channel"**: POSIX `open()`/`read()`/`write()`, `devctl()`, `libgpio` (`gpio_*`), `io-spi` (`DCMD_SPI_*`), and `libintrospection` all serialize requests into `MsgSend()` messages to a resource manager or `procnto`. Blocking states in `pidin` (`SEND`, `REPLY`, `RECEIVE`) are direct x-rays of that message exchange.
2. **"Tag-driven plugin routing" (`qcrypto`)**: Application code names *what* it needs (`"sha256"`, `"aes-128-ecb"`); `/etc/qcrypto.conf` decides *who* provides it (`certicom`, `openssl-3`, `tomcrypt`) by matching either an explicit tag or `__progname` top-to-bottom down to a catch-all `tags=*` line.
3. **"Deferred status ledger" (`libjson` and `qcrypto`)**: In `libjson`, intermediate getter/push calls record failures onto the decoder/encoder object so you can parse an entire object tree—skipping missing `optional = true` fields with pre-initialized defaults—and check `json_decoder_get_status(dec, true)` once at the end.
4. **"Process-local control vs. system-wide forensics"**: Use `hogs` or `pidin` for quick triage on the target, but never trust `hogs`'s `SYS` column on multicore CPUs (it sums to roughly `cores * 100%`) or `pidin times` for microsecond-accurate accounting (timer-interrupt sampling skew); switch to `top` for per-core CPU or `tracelogger` + SAT when precision matters.

## Anti-patterns

- **Calling `ConnectAttach(..., 0, ...)` without `_NTO_SIDE_CHANNEL`**: Allocates low fd numbers (`0`–`2`) and causes `printf()` or child `exec*()` calls to fire raw strings or `_IO_DUP` messages into your IPC channel.
- **Checking `devctl() == -1` or `MsgReply() == EOK`**: `devctl()` returns `EOK` on success and a positive `errno` on failure; `MsgReply()` documents `-1` on failure and any non-`-1` return as success. Inverting these checks silently masks errors or breaks working calls.
- **Omitting a facility chain in `/etc/pam.d/<service>`**: OpenPAM requires all four facility chains (`auth`, `account`, `session`, `password`) to appear in the service's config file even if unused; missing any one causes `pam_start()` to fail with `PAM_SYSTEM_ERR`.
- **Using `slay -P` or `DCMD_PROC_STOP`/`DCMD_PROC_RUN` in production**: `slay -P` manipulates thread priorities via debug `devctl()` commands intended only for debugging, and `slay`'s exit status encodes matched process counts modulo 256 in ways the docs warn are nonstandard and ambiguous.
- **Combining `slay` flags into one token (`slay -uv proc`)**: `slay` rejects multi-character option clusters; pass separate flags (`slay -u -v proc`).
- **Using legacy `devcrypto` (`/dev/crypto`) or `on -C` + `-c` together**: New cryptographic code should target `libqcrypto` (`<qcrypto/qcrypto.h>`), and `on` returns an error if `-c cluster-name` is combined with `-C` or `-R`.
- **Single-connection command+event multiplexing in `libwpactrl` without a callback**: Mixing commands and unsolicited `CTRL-EVENT-*` messages on one `wpa_ctrl_open()` handle forces you to supply a callback to `wpa_ctrl_request()`; opening two connections (one for commands, one for `wpa_ctrl_attach()` events) avoids interleaving races.

## Code Examples

### 1. Live Target Triage & Controlled Launch (`pidin`, `slog2info`, `on`, `hogs`)
```sh
# Inspect thread states, priorities, and what threads are blocked on; append -v for coid/scoid detail
pidin threads
pidin -p my_server mapinfo

# Print all buffered slogger2 messages with human-readable severity and thread IDs, then stream new ones
slog2info -S -t -w

# Ignore old logs and livestream only new events for a specific buffer set
slog2info -W -b my_test_buff

# Launch a driver bound to a security type, or wait up to 5s for a device node before starting a client
on -T serial_driver_t devc-ser8250
on -W 5 -w /dev/ser2 -p 20f my_realtime_client

# Filter CPU consumers >= 10% (use `top` on multicore for accurate system-wide %)
hogs -% 10c
```

### 2. Typed `devctl()` Call on a Character Device (`<devctl.h>`, `<sys/dcmd_chr.h>`)
```c
#include <devctl.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/dcmd_chr.h>

int set_rts(const char *dev)
{
    int fd = open(dev, O_RDONLY);
    if (fd == -1) {
        perror("open");
        return -1;
    }

    int data = _CTL_RTS_CHG | _CTL_RTS;
    int err = devctl(fd, DCMD_CHR_SERCTL, &data, sizeof(data), NULL);
    if (err != EOK) {
        fprintf(stderr, "devctl DCMD_CHR_SERCTL: %s\n", strerror(err));
    }
    close(fd);
    return err;
}
```

### 3. Zero-Boilerplate `slogger2` Setup via QNX Helpers (`<qh/log.h>`)
```c
/* Makefile: CCFLAGS += -DQH_LOG_USER_CONTEXT_NAME="\"$(NAME)\"" */
#include <qh/log.h>

/* Declare once at file scope (no trailing semicolon) */
QH_LOG_DEFAULT_CONTEXT_INIT()
```
Control destination routing at runtime without spaces using `qh_log_update_config()` syntax such as `default:slog2=info;all:~stdout=none;qh:stdout=default`.

### 4. Symmetrical SPI Transfer via `DCMD_SPI_DATA_XCHNG` (`<hw/io-spi.h>`)
```c
#include <devctl.h>
#include <hw/io-spi.h>
#include <stdint.h>
#include <stdlib.h>

int spi_exchange(int spi_fd, const uint8_t *tx, uint8_t *rx, uint32_t len)
{
    size_t msg_sz = sizeof(spi_xchng_t) + len;
    spi_xchng_t *x = malloc(msg_sz);
    if (!x) return -1;

    x->nbytes = len;
    memcpy(x->data, tx, len);

    int err = devctl(spi_fd, DCMD_SPI_DATA_XCHNG, x, msg_sz, NULL);
    if (err == EOK) {
        memcpy(rx, x->data, len);
    }
    free(x);
    return err;
}
```

## Reference Tables

### Table 1: The 12 Sub-References in Guide 7 — When to Reach for Which
| Reference | Primary Headers / Binaries | Library / `-l` Flag | Use When You Need To |
| :--- | :--- | :--- | :--- |
| **C Library Reference** | `<sys/neutrino.h>`, `<sys/procmgr.h>`, `<devctl.h>` | `libc` (`-l c`, auto-linked) | Call POSIX APIs, QNX IPC (`MsgSend*`, `ChannelCreate`), abilities, or `ThreadCtl()` |
| **Devctl and Ioctl Commands** | `<devctl.h>`, `<sys/dcmd_*.h>`, `<sys/ioctl.h>` | `libc` | Look up command codes (`DCMD_CHR_*`, `CAN_DEVCTL_*`, `DCMD_SPI_*`, `BIOC*`) |
| **GPIO Framework** | `<hw/gpio_api.h>`, `<hw/gpio_hw.h>`, `io-gpio` | `libgpio` | Drive GPIO pins from client apps or implement `gpio_hw_xxx.so` modules |
| **Introspection API Reference** | `<sys/introspection.h>` | `libintrospection` (`-l introspection`) | Query PIDs/mappings/registers without `/proc` or write a custom `dumper` |
| **JSON Library Reference** | `<sys/json.h>` | `libjson` | Encode/decode JSON configs or OTA payloads in C |
| **PAM Reference** | `/etc/pam.d/*`, `pam_*.so` | `libpam.so` | Configure pluggable `auth`/`account`/`session`/`password` stacks |
| **QNX Cryptography Library** | `<qcrypto/qcrypto.h>`, `/etc/qcrypto.conf` | `libqcrypto.so.1`, `libqcrypto_dyn.so` | Hash, cipher, sign, HMAC, KDF, or RNG via configurable provider plugins |
| **QNX devcrypto Service** | `<dev/crypto/cryptodev.h>`, `<dev/crypto/devcrypto_plugin.h>` | `devcr` | Maintain legacy OpenBSD `/dev/crypto` `ioctl()` code or plugins |
| **QNX Helpers Developer's Guide** | `<qh/log.h>`, `<qh/string.h>`, `<qh/error.h>`, `<qh/io.h>` | `qh` | Reuse `slog2` logging setup, safe integer parsing, `qh_close()`, `_CONST` endian macros |
| **SPI Framework Technote** | `<hw/io-spi.h>`, `/etc/system/config/spi/spi.conf`, `spi-XXX` | `io-spi` (compiled into `spi-XXX`) | Configure SPI buses/devices or talk to `/dev/io-spi/spiN/devM` |
| **Utilities Reference** | `pidin`, `slog2info`, `on`, `slay`, `hogs`, `qcc`, `mkifs` | Target & host CLI tools | Build images, compile binaries, launch with abilities, and debug live targets |
| **WPA Control Interface Reference** | `<wpa_ctrl.h>`, `/var/run/wpa_supplicant` | `libwpactrl-ver.so` (`-l wpactrl-2.11`) | Send control commands to `wpa_supplicant` or monitor `CTRL-EVENT-*` |

### Table 2: Essential Host & Target Utilities
| Utility | Runs On | Key Options Verified in Docs | Primary Practitioner Task |
| :--- | :--- | :--- | :--- |
| **`pidin`** | Target | `-p pid`, `-P pid`, `-F`/`-f` formats, `-l -d tenths -k`, shorthands (`threads`, `mapinfo`, `memory`, `irqs`, `fds`, `syspage=asinfo`, `rlimits`, `abilities`) | Snapshot processes, thread blocking states, virtual mappings, and system page layout |
| **`slog2info`** | Target | `-b bset`, `-l file`, `-S` (text severity), `-s` (numeric), `-t` (TID), `-f` (epoch), `-w` (dump + stream), `-W` (live only), `-V level`, `-r` (post-reset), `-c` (clear) | Read, filter, colorize (`-a`), and dynamically adjust `slogger2` buffer verbosity |
| **`on`** | Target | `-T type`, `-A ability-spec`, `-p prio[f\|r\|o\|s:...]`, `-c cluster`, `-C cpunum`, `-R runmask`, `-u uid`, `-h` (HELD), `-d` (detach), `-W nsec[:msec] -w dev` | Spawn processes with explicit security type, abilities, affinity, scheduling, or device-wait |
| **`slay`** | Target | `-s sig`, `-f` (force), `-h` (SIGSTOP), `-u` (SIGCONT), `-T tid`, `-m name\|pid`, `-S` (skip parents) | Signal or hold processes/threads by name or PID (separate single-letter flags) |
| **`hogs`** | Target | `-% num[c\|m]`, `-S [c\|m\|p]`, `-s sec`, `-i iter`, `-m [e][t][p][s]` | Spot top CPU or memory consumers quickly (prefer `top` for multicore `SYS%`) |
| **`qcc` / `q++`** | Host | `-V` (target), `-l short_name`, `-l:filename`, `-Bstatic`/`-Bdynamic`, `-N stack[K]`, `-M` (mapfile), `-bootstrap` | Cross-compile C/C++ binaries and link target-architecture libraries |
| **`mkifs`** | Host | `-r rootdir`, `-o dir`, `-p patchfile`, `-l inputline`, `-n` / `-nn` (zero timestamps for deterministic checksums), `-v` | Assemble bootable OS Image Filesystems (IFS) from a buildfile |

### Table 3: Key QNX C & Framework API Families
| Domain | Core Functions / Macros | Key Semantics |
| :--- | :--- | :--- |
| **Microkernel IPC** | `ChannelCreate()`, `ConnectAttach()`, `MsgSend()`, `MsgReceive()`, `MsgReply()`, `MsgError()` | Synchronous send/receive/reply with priority inheritance; use `_NTO_SIDE_CHANNEL` on client `ConnectAttach()` |
| **Capabilities & Threads** | `procmgr_ability()`, `ThreadCtl()`, `ThreadCtlExt()` | Drop/lock `PROCMGR_AID_*` abilities (`PROCMGR_AID_EOL`-terminated); set `_NTO_TCTL_IO_LEVEL`, `_NTO_TCTL_RUNMASK`, `_NTO_TCTL_NAME` |
| **Device Control** | `devctl()`, `devctlv()`, `iofunc_devctl()`, `__DIO*` | Struct payload `< 16 KB`; `iofunc_devctl_default()` handles `DCMD_ALL_GETFLAGS`/`SETFLAGS` |
| **Introspection** | `introspection_get_all_pids()`, `introspection_get_proc_info()`, `introspection_read_process_memory()` | Production-safe `/proc`-free inspection accepting `pid64_t` (or `getpid64(pid)`) |
| **JSON** | `json_decoder_create()`, `json_decoder_push_object()`, `json_decoder_get_status()`, `jsnprintf()` | Accumulates status across calls; `:c:` prefix in `jsnprintf()` emits compact JSON |
| **Cryptography** | `qcrypto_init()`, `qcrypto_digest_request()`, `qcrypto_cipher_request()`, `qcrypto_release_ctx()`, `qcrypto_uninit()` | `qcrypto_*_final()` with `NULL` buffer returns required size; use `qcrypto_memcmp()` for constant-time compare |
| **GPIO & SPI** | `gpio_open()`, `gpio_set_dir()`, `gpio_set_level()`, `DCMD_SPI_DATA_XCHNG` | GPIO via `libgpio` -> `io-gpio` -> `gpio_hw_xxx.so`; SPI via `open()` + `devctl()` on `/dev/io-spi/spiN/devM` |

## Worked Example

Consider a target telemetry agent that receives a JSON descriptor over a message or OTA channel, extracts configuration fields with `libjson`, and computes a SHA-256 digest of the payload path with `libqcrypto` so it can verify or tag downstream artifacts. Both APIs follow QNX's explicit lifecycle and status-ledger conventions.

### Step 1: Decode JSON Safely with Optional Defaults (`<sys/json.h>`)
Pre-initialize optional struct fields before calling `json_decoder_push_object()` and `json_decoder_get_*()`, then check `json_decoder_get_status(dec, true)` once before destroying the decoder:

```c
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <sys/json.h>

typedef struct {
    const char *path;
    int type;
    long long size;
} info_t;

typedef struct {
    int id;
    info_t info;
} file_t;

bool extract_file_info(const char *str, file_t *file_info)
{
    json_decoder_t *dec = json_decoder_create();
    json_decoder_parse_json_str(dec, str);

    /* Pre-initialize defaults for optional fields */
    memset(file_info, 0, sizeof(*file_info));
    file_info->info.type = 1;

    json_decoder_push_object(dec, NULL, false);
    json_decoder_get_int(dec, "id", &file_info->id, false);

    json_decoder_push_object(dec, "info", false);
    json_decoder_get_string(dec, "path", &file_info->info.path, false);
    json_decoder_get_int(dec, "type", &file_info->info.type, true);     /* optional */
    json_decoder_get_int_ll(dec, "size", &file_info->info.size, true);  /* optional */

    json_decoder_error_t status = json_decoder_get_status(dec, true);
    json_decoder_destroy(dec);

    if (status != JSON_DECODER_OK) {
        printf("Data extraction failed\n");
        return false;
    }
    return true;
}
```
Notice why `file_info->info.path` must be copied if it outlives `dec`: string pointers returned by `libjson` getters are invalidated when `json_decoder_destroy(dec)` runs.

### Step 2: Compute a Plugin-Routed SHA-256 Digest (`<qcrypto/qcrypto.h>`)
Initialize `qcrypto` lazily (`QCRYPTO_INIT_LAZY`), verify algorithm availability against `/etc/qcrypto.conf` (using `NULL` for the tag so it resolves via `__progname`), query the output digest length dynamically with `qcrypto_digestsize()`, and always release the context and library:

```c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <qcrypto/qcrypto.h>

int hash_payload(const char *input_buffer)
{
    const char *sha256 = "sha256";
    int ret;
    qcrypto_ctx_t *ctx = NULL;
    size_t dsize = 0;
    uint8_t *output_buffer = NULL;

    ret = qcrypto_init(QCRYPTO_INIT_LAZY, NULL);
    if (ret != QCRYPTO_R_EOK) {
        fprintf(stderr, "qcrypto_init() failed (%d:%s)\n", ret, qcrypto_strerror(ret));
        goto done;
    }

    ret = qcrypto_digest_supported(sha256, NULL, 0);
    if (ret != QCRYPTO_R_EOK) {
        fprintf(stderr, "qcrypto_digest_supported() failed (%d:%s)\n", ret, qcrypto_strerror(ret));
        goto done;
    }

    ret = qcrypto_digest_request(sha256, NULL, 0, &ctx);
    if (ret != QCRYPTO_R_EOK) {
        fprintf(stderr, "qcrypto_digest_request() failed (%d:%s)\n", ret, qcrypto_strerror(ret));
        goto done;
    }

    dsize = qcrypto_digestsize(ctx);
    output_buffer = malloc(dsize);
    if (output_buffer == NULL) {
        goto done;
    }

    ret = qcrypto_digest(ctx, (const uint8_t *)input_buffer,
                         strlen(input_buffer), output_buffer, &dsize);
    if (ret != QCRYPTO_R_EOK) {
        fprintf(stderr, "qcrypto_digest() failed (%d:%s)\n", ret, qcrypto_strerror(ret));
        goto done;
    }

    for (size_t i = 0; i < dsize; i++) {
        printf("%02x", output_buffer[i]);
    }
    printf("\n");

done:
    free(output_buffer);
    qcrypto_release_ctx(ctx);
    qcrypto_uninit();
    return ret;
}
```
If `qcrypto_digest_request()` fails at runtime, inspect `/etc/qcrypto.conf` (or `_CS_CONFIG_PATH`) to ensure either a matching `__progname` tag or a fallback `tags=*` entry points to an installed plugin (such as `openssl-3`, `certicom`, or `tomcrypt`), and check `slog2info` since `libqcrypto` logs diagnostics through `libqh` to `slogger2` by default.

## Key Takeaways

- **Verify each API's exact error idiom**: Standard QNX calls return `-1` + `errno`, `_r` kernel calls return negative `errno`, `devctl()` returns `EOK` or positive `errno`, and `qcrypto_*` returns `QCRYPTO_R_EOK` or `qcrypto_errno`.
- **Protect connection namespaces and channel lifetimes**: Always OR `_NTO_SIDE_CHANNEL` into `ConnectAttach()`, and pair `_NTO_CHF_DISCONNECT` with `ConnectDetach(scoid)` on `_PULSE_CODE_DISCONNECT`.
- **Keep `devctl()`/`ioctl()` structs under 16 KB**: Exceeding `2^14 == 16 KB` in `__DIO*` or `_IO*` corrupts the upper two direction bits; use `devctlv()` scatter-gather IOVs for larger transfers.
- **Prefer declarative policy and shims over hardcoded privilege or crypto**: Use `on -T` + `secpol` over `procmgr_ability()`, `libqcrypto` + `/etc/qcrypto.conf` over `/dev/crypto`, and `libintrospection` over `/proc` scraping in production services.
- **Match the diagnostic tool to the measurement**: Use `pidin` for thread blocking/mappings, `slog2info -w`/`-W` for `slogger2` streams, `top` instead of `hogs` on multicore systems, and `tracelogger` when sampling skew is unacceptable.

## Connects To

- **Ch 2 (System Architecture)** & **Ch 5 (Programming)**: `ChannelCreate()`, `ConnectAttach()`, `MsgSend()`, and priority inheritance underpin resource managers, `io-gpio`, `io-spi`, and `libc` I/O.
- **Ch 3 (OS Components & Operations)**: `mkifs`, `qcc`, `on`, `spi.conf`, and `tracelogger` drive IFS image assembly, target startup scripts, and system-wide kernel forensics.
- **Ch 6 (System Security Guide)**: `on -T`, `procmgr_ability()`, `secpolmonitor`, `pam_secpol.so`, and `qcrypto` enforce least privilege and cryptographic hygiene.
