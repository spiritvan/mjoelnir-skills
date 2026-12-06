# Chapter 5: Programming

## Core Idea

QNX OS applications are structured as cooperating user-space processes—each isolated in its own protected address space—containing one or more preemptively scheduled threads that communicate through synchronous kernel message passing. A server creates a channel (`ChannelCreate()`) and blocks in `MsgReceive()`; a client attaches a connection (`ConnectAttach()`) and blocks in `MsgSend()` until the server calls `MsgReply()` or `MsgError()`. POSIX file descriptors are implemented directly as connection IDs, and resource managers wrap this native IPC behind four composable layers—`iofunc`, `resmgr`, `dispatch`, and `thread_pool`—so drivers and services register pathname prefixes with `procnto` and handle standard POSIX I/O without rewriting pathname resolution or message loops from scratch.

## Frameworks Introduced

- **Send/Receive/Reply Native IPC**: Use `ChannelCreate()`, `ConnectAttach()`, `MsgSend*()`, `MsgReceive*()`, `MsgReply*()`, and `MsgError()` for synchronous client-server RPC, priority inheritance, and zero-copy scatter-gather (`iov_t` with `SETIOV()`). Use `MsgRead()`/`MsgWrite()` when payloads exceed the initial receive buffer, pulses (`_pulse`, 8-bit code + 64-bit `sigval`) for non-blocking notifications, and `MsgRegisterEvent()`/`MsgDeliverEvent()` to notify clients asynchronously without reversing the send hierarchy.
- **Resource Manager Four-Layer Stack**:
  - **iofunc layer (`<sys/iofunc.h>`)**: Provides POSIX semantics, default handlers (`iofunc_*_default()`), helper validators (`iofunc_read_verify()`, `iofunc_write_verify()`, `iofunc_open()`), and core structs (`iofunc_ocb_t`, `iofunc_attr_t`, `iofunc_mount_t`).
  - **resmgr layer (`<sys/resmgr.h>`)**: Decodes `_IO_*` messages and dispatches via `resmgr_connect_funcs_t` and `resmgr_io_funcs_t` tables bound with `resmgr_attach()` or `secpol_resmgr_attach()`.
  - **dispatch layer (`<sys/dispatch.h>`)**: Multiplexes `_IO_*` messages, custom message ranges (`message_attach()`), pulses (`pulse_attach()`), and `ionotify()`/`select()` (`select_attach()`) behind `dispatch_create_channel()`, `dispatch_context_alloc()`, `dispatch_block()`, and `dispatch_handler()`.
  - **thread pool layer**: Dynamic worker pool (`thread_pool_create()`, `thread_pool_start()`, `thread_pool_control()`, `thread_pool_destroy()`) driven by `thread_pool_attr_t` watermarks (`lo_water`, `hi_water`, `increment`, `maximum`).
- **Interrupt Service Threads (ISTs)**: Attach a dedicated user thread directly to an IRQ with `InterruptAttachThread()` and wait via `InterruptWait(_NTO_INTR_WAIT_FLAGS_UNMASK, NULL)`, or bridge legacy SDP 7.x code with `InterruptAttachEvent()` (`SIGEV_INTR`) and `InterruptUnmask()`.
- **Procmgr Abilities & Privilege Separation**: Start privileged only as needed, retain minimal `PROCMGR_AID_*` or custom abilities (`procmgr_ability_create()`, `procmgr_ability_lookup()`) in `PROCMGR_ADN_NONROOT` via `procmgr_ability()`, lock/deny unused abilities with `PROCMGR_AOP_DENY | PROCMGR_AOP_LOCK` on `PROCMGR_AID_EOL`, and drop root UID/GID.
- **Multicore Affinity (Clusters & Runmasks)**: Bind threads to processor clusters with `pthread_cluster_set()`, `pthread_cluster_set_and_inherit()`, or `ThreadCtl(_NTO_TCTL_RUNMASK, ...)`, or propagate client affinity across IPC with `_NTO_CHF_INHERIT_RUNMASK`.

## Key Concepts

- **Threads, Priorities, and Scheduling**: Usable priorities run from `1` (lowest) to `255` (`sched_get_priority_min()`, `sched_get_priority_max()`); priority `0` is reserved for the idle thread. A higher-priority `STATE_READY` thread immediately preempts a lower-priority `STATE_RUNNING` thread. Within the same priority, `SCHED_FIFO` runs until blocking, exiting, or `sched_yield()`, while `SCHED_RR` preempts after a timeslice (typically 4x clock period, queried via `sched_rr_get_interval()`). Blocked threads enter specific wait states (`STATE_MUTEX`, `STATE_SEND`, `STATE_RECEIVE`, `STATE_REPLY`, `STATE_INTR`, `STATE_CONDVAR`, `STATE_RWLOCK_READ`, `STATE_RWLOCK_WRITE`) and consume zero CPU cycles.
- **Process Creation & Multithreaded Fork Hazard**: `fork()` duplicates only the calling thread; any mutex held by another thread stays locked in the child with no owner to unlock it. Use `posix_spawn()` / `posix_spawnp()` with `posix_spawnattr_t` and `posix_spawn_file_actions_t` for new processes, or guard unavoidable multithreaded `fork()` with `pthread_atfork()` or `forksafe_mutex_*()` (`libforksafe_mutex`).
- **Synchronization Primitives**:
  - **Mutexes & Condvars**: Pair one mutex with each shared data structure; always test predicates in a `while` loop around `pthread_cond_wait()` because another thread can alter state before wakeup. Use `pthread_cond_signal()` for homogeneous worker pools and `pthread_cond_broadcast()` when threads wait on distinct predicates.
  - **Reader/Writer Locks**: Use `pthread_rwlock_rdlock()` for concurrent readers and `pthread_rwlock_wrlock()` for exclusive writers. Never recurse or upgrade a read lock to a write lock without unlocking first.
  - **Interprocess Synchronization**: Set `PTHREAD_PROCESS_SHARED` on mutex/condvar attributes placed in shared memory, or pass non-zero `pshared` to `sem_init()`.
- **IPC Message Mechanics & Priority Inheritance**: Messages arrive in sender priority order (FIFO within equal priority). A server thread automatically inherits the priority of the highest-priority client sending to or waiting on it unless `_NTO_CHF_FIXED_PRIORITY` is set on `ChannelCreate()`. Note that `MsgReply()` does *not* revert the server's inherited priority—either let the next `MsgReceive()` overwrite it or call `pthread_setschedparam()` / `pthread_setschedprio()` before doing post-reply background work.
- **Client Unblocking (`_NTO_CHF_UNBLOCK`)**: When a client is `STATE_REPLY`-blocked and receives a signal or `TimerTimeout()`, the kernel sends `_PULSE_CODE_UNBLOCK` only if `_NTO_CHF_UNBLOCK` is enabled on the channel. In multithreaded servers, verify `MsgInfo(rcvid, &info)` for `_NTO_MI_UNBLOCK_REQ` before aborting so a normal reply and an unblock handler never double-reply across consecutive client requests.
- **Resource Manager Header & Structure Rules**: Always `#include <sys/iofunc.h>` before `<sys/resmgr.h>` and `<sys/dispatch.h>` so `RESMGR_HANDLE_T`, `RESMGR_OCB_T`, and `THREAD_POOL_PARAM_T` resolve cleanly. When extending `iofunc_attr_t`, `iofunc_ocb_t`, or `iofunc_mount_t` (`IOFUNC_ATTR_T`, `IOFUNC_OCB_T`, `IOFUNC_MOUNT_T`), place the base `iofunc_*_t` struct as the **first member** of the wrapper struct.
- **Cross-Development & Linking**: Compile with `qcc -V gcc_ntoaarch64le` (or target variant). Override makefile flags from the shell via `CCOPTS`, `CXXOPTS`, and `CPPOPTS` (appended after `CCFLAGS`/`CXXFLAGS`/`CPPFLAGS`). Prefer dynamic `.so` libraries over static `.a` archives to reduce binary footprint and allow library upgrades without relinking.

## Mental Models

- **A Process as a House; Threads as Occupants**: A process owns the memory address space, file descriptors, and privileges (the house walls enforced by the MMU/process manager); threads are independent execution contexts sharing everything inside that house. Stepping outside process walls kills the thread; switching threads within the same house avoids an address-space switch.
- **Channel as a Thread-Pool Address**: Clients do not target ephemeral thread IDs; a channel ID (`chid`) represents an entire pool of server threads waiting on `MsgReceive()`. Any free worker in the pool picks up the next highest-priority message.
- **Strict Send Hierarchy (DAG)**: Order threads from outer clients at the top down to low-level drivers at the bottom. Never send messages upward or laterally between peer servers, or two threads can mutually `MsgSend()` into permanent deadlock. Break the hierarchy safely by having the lower server reply immediately and later call `MsgDeliverEvent()` using a client-supplied, `MsgRegisterEvent()`-registered `sigevent`.
- **Open Connect Handler as Gatekeeper**: `io_open` validates access and binds an `iofunc_ocb_t` (per-open session state such as `offset`) to an `iofunc_attr_t` (per-resource state such as permissions, size `nbytes`, and timestamps). Once `open()` succeeds, `fd == coid` routes all subsequent `read()`, `write()`, and `devctl()` calls directly to the resource manager without contacting `procnto` again.
- **Combine Messages as Atomic Transactions**: Operations like `stat()`, `chown()`, and `readblock()` bundle multiple steps (`_IO_CONNECT_COMBINE_CLOSE` + `_IO_STAT`, or `_IO_LSEEK` + `_IO_READ`) into a single `MsgSend()`. The library brackets I/O sub-messages with `lock_ocb` / `unlock_ocb`, and intermediate handlers must check `msg->i.combine_len & _IO_COMBINE_FLAG` and return `EOK` without overwriting the reply.

## Anti-patterns

- **Silently ignoring unknown messages**: Leaving unrecognized message types without `MsgError(rcvid, ENOSYS)` stalls clients and hangs diagnostic tools like `qconn` and `pidin`.
- **Using `_RESMGR_FLAG_SELF` or mutual `MsgSend()`**: Letting a resource manager send messages to itself or having two servers send to each other violates the send hierarchy and invites deadlock.
- **Polling hardware or polling in `MsgReceive()` loops**: Replace busy polling with an IST (`InterruptAttachThread()` + `InterruptWait()`) or event/pulse delivery.
- **Ignoring `nbytes` vs `srcmsglen` bounds in `io_write`**: Trusting `msg->i.nbytes` blindly allows malicious clients to trigger out-of-bounds reads/allocations. Validate `nbytes <= (size_t)ctp->info.srcmsglen - (size_t)ctp->offset - sizeof(io_write_t)` and read payloads with `resmgr_msgget()`.
- **Using `resmgr_msgreply()` outside the synchronous handler**: When replying asynchronously after returning `_RESMGR_NOREPLY`, always use saved `rcvid` with `MsgReply()` / `MsgReplyv()` (never `resmgr_msgreply()`, because `ctp` is reused by subsequent messages).
- **Forgetting `io_close_dup` cleanup for blocked clients**: If a client thread blocks in `read()` while another thread closes the `fd`, the reader stays blocked forever unless `io_close_dup()` walks the blocked list matching `coid` and `scoid` and calls `MsgError(rcvid, EBADF)` (after locking `ocb->attr`, which is unlocked by default in `io_close_dup`).
- **Custom messages in `other_func` or overlapping `_IO_MAX`**: Use values `> _IO_MAX` (`511`) with `message_attach()`, or use `devctl()` / `_IO_MSG`. Never abuse `resmgr_attr.other_func`.
- **Locking and inheriting allowed `procmgr` abilities**: Combining `PROCMGR_AOP_ALLOW | PROCMGR_AOP_LOCK | PROCMGR_AOP_INHERIT_YES` leaks privileged capabilities to child processes. Only combine `LOCK | INHERIT_YES` with `PROCMGR_AOP_DENY`.

## Code Examples

### 1. Minimal Native IPC Client & Server Loop

```c
/* Server (from <sys/neutrino.h>) */
int chid = ChannelCreate(0);
uint16_t msg_type; /* custom types must be > _IO_MAX (511) */
struct _msg_info info;
char buf[512];

while (1) {
    int rcvid = MsgReceive(chid, buf, sizeof(buf), &info);
    if (rcvid == 0) {
        struct _pulse *p = (struct _pulse *)buf;
        /* handle kernel pulses (_PULSE_CODE_UNBLOCK, etc.) or user pulses */
        continue;
    }
    memcpy(&msg_type, buf, sizeof(msg_type));
    if (msg_type == MY_MSG_1) {
        const char *reply = "OK";
        MsgReply(rcvid, EOK, reply, strlen(reply) + 1);
    } else {
        MsgError(rcvid, ENOSYS);
    }
}

/* Client */
int coid = ConnectAttach(0, server_pid, server_chid, _NTO_SIDE_CHANNEL, 0);
long sts = MsgSend(coid, req, req_len, resp, sizeof(resp));
ConnectDetach(coid);
```

### 2. Multithreaded Resource Manager Skeleton (`dispatch` + `thread_pool`)

```c
#define THREAD_POOL_PARAM_T dispatch_context_t
#include <sys/iofunc.h>
#include <sys/dispatch.h>

static resmgr_connect_funcs_t connect_funcs;
static resmgr_io_funcs_t      io_funcs;
static iofunc_attr_t          attr;

int main(int argc, char **argv)
{
    dispatch_t         *dpp = dispatch_create_channel(-1, DISPATCH_FLAG_NOLOCK);
    resmgr_attr_t       resmgr_attr = { .nparts_max = 1, .msg_max_size = 2048 };
    thread_pool_attr_t  pool_attr;
    thread_pool_t      *tpp;

    iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &connect_funcs,
                     _RESMGR_IO_NFUNCS, &io_funcs);
    iofunc_attr_init(&attr, S_IFNAM | 0666, 0, 0);

    if (resmgr_attach(dpp, &resmgr_attr, "/dev/sample", _FTYPE_ANY, 0,
                      &connect_funcs, &io_funcs, &attr) == -1) {
        return EXIT_FAILURE;
    }

    memset(&pool_attr, 0, sizeof(pool_attr));
    pool_attr.handle        = dpp;
    pool_attr.context_alloc = dispatch_context_alloc;
    pool_attr.block_func    = dispatch_block;
    pool_attr.unblock_func  = dispatch_unblock;
    pool_attr.handler_func  = dispatch_handler;
    pool_attr.context_free  = dispatch_context_free;
    pool_attr.lo_water      = 2;
    pool_attr.hi_water      = 4;
    pool_attr.increment     = 1;
    pool_attr.maximum       = 50;

    tpp = thread_pool_create(&pool_attr, POOL_FLAG_EXIT_SELF);
    thread_pool_start(tpp); /* exits calling thread; never returns */
    return EXIT_SUCCESS;
}
```

### 3. Dedicated Interrupt Service Thread (IST)

```c
int const id = InterruptAttachThread(interrupt_number, _NTO_INTR_FLAGS_NO_UNMASK);
for (;;) {
    if (InterruptWait(_NTO_INTR_WAIT_FLAGS_UNMASK, NULL) != -1) {
        /* Service interrupt: read/ack hardware registers, signal worker or deliver pulse */
    } else {
        /* Handle errors */
    }
}
```

## Reference Tables

### Kernel Thread States (`<sys/states.h>`)

| State | Meaning |
| --- | --- |
| `STATE_RUNNING` | Actively executing on a CPU (only state consuming CPU cycles) |
| `STATE_READY` | Runnable, waiting for a CPU occupied by equal/higher-priority threads |
| `STATE_SEND` | Client waiting for server to call `MsgReceive()` |
| `STATE_REPLY` | Client waiting for server to call `MsgReply()` or `MsgError()` |
| `STATE_RECEIVE` | Server waiting in `MsgReceive()` for an incoming message or pulse |
| `STATE_MUTEX` | Blocked acquiring a `pthread_mutex_t` |
| `STATE_CONDVAR` | Blocked in `pthread_cond_wait()` |
| `STATE_RWLOCK_READ` / `STATE_RWLOCK_WRITE` | Blocked acquiring shared read or exclusive write lock |
| `STATE_SEM` / `STATE_BARRIER` / `STATE_JOIN` | Blocked on semaphore, barrier, or `pthread_join()` |
| `STATE_INTR` | IST blocked in `InterruptWait()` |
| `STATE_NANOSLEEP` / `STATE_WAITPAGE` | Sleeping or waiting on `procnto` page-fault resolution |

### `MsgSend*()` Variants

| Function | Send Buffer | Receive Buffer | Cancellation Point |
| --- | --- | --- | --- |
| `MsgSend()` / `MsgSendnc()` | Linear | Linear | Yes / No (`nc`) |
| `MsgSendsv()` / `MsgSendsvnc()` | Linear | IOV (`iov_t *`) | Yes / No (`nc`) |
| `MsgSendvs()` / `MsgSendvsnc()` | IOV (`iov_t *`) | Linear | Yes / No (`nc`) |
| `MsgSendv()` / `MsgSendvnc()` | IOV (`iov_t *`) | IOV (`iov_t *`) | Yes / No (`nc`) |

### Resource Manager Handler Return Conventions

| Return Value | Library Action |
| --- | --- |
| `EOK` / `_RESMGR_NPARTS(0)` | Reply with status (`_IO_SET_READ_NBYTES` / `_IO_SET_WRITE_NBYTES`) and 0 data bytes |
| `_RESMGR_NPARTS(n)` | Reply using `n` IOV entries from `ctp->iov[0..n-1]` |
| `_RESMGR_PTR(ctp, buf, len)` | Convenience for 1-part IOV reply pointing to `buf` |
| `errno` (e.g., `ENOMEM`, `ENOSYS`, `EAGAIN`) | Unblock client via `MsgError(ctp->rcvid, errno)` |
| `_RESMGR_NOREPLY` | Do not reply now; handler already replied or saved `ctp->rcvid` for later `MsgReply()` |
| `_RESMGR_DEFAULT` | Fall through to library default handling (typically `ENOSYS`) |

## Worked Example

**Building `/dev/sample` with `io_read` and `io_write` Handlers (Single-Threaded Resource Manager)**

To turn the `/dev/null`-style `/dev/sample` skeleton into a readable and writable device driver:

1. **Dispatch & attributes setup**: Create the dispatch handle with `dispatch_create()` (or `dispatch_create_channel(-1, DISPATCH_FLAG_NOLOCK)`), populate `resmgr_attr.nparts_max = 1` and `resmgr_attr.msg_max_size = 2048`, initialize default tables via `iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &connect_funcs, _RESMGR_IO_NFUNCS, &io_funcs)`, and override `io_funcs.read = io_read; io_funcs.read64 = io_read; io_funcs.write = io_write;`. Initialize `iofunc_attr_init(&attr, S_IFNAM | 0666, 0, 0)` and set `attr.nbytes = strlen(buffer) + 1` (for `"Hello world\n"`). Register `/dev/sample` with `resmgr_attach(...)`, allocate `ctp = dispatch_context_alloc(dpp)`, and run the `dispatch_block(ctp)` / `dispatch_handler(ctp)` loop.
2. **Handling `_IO_READ` (`io_read`)**:
   - Validate permissions and `O_NONBLOCK` with `iofunc_read_verify(ctp, msg, ocb, NULL)` and reject unsupported `xtype` values (`(msg->i.xtype & _IO_XTYPE_MASK) != _IO_XTYPE_NONE` -> return `ENOSYS`).
   - Compute remaining bytes from the OCB cursor: `nleft = ocb->attr->nbytes - ocb->offset;` and `nbytes = min(_IO_READ_GET_NBYTES(msg), nleft);`.
   - If `nbytes > 0`, point `ctp->iov` at `buffer + ocb->offset` via `SETIOV(ctp->iov, buffer + ocb->offset, nbytes)`, set the client's `read()` return count with `_IO_SET_READ_NBYTES(ctp, nbytes)`, advance `ocb->offset += nbytes` (so 1-byte `read()` loops stream cleanly until EOF), mark `ocb->attr->flags |= IOFUNC_ATTR_ATIME`, and return `_RESMGR_NPARTS(1)`. Otherwise call `_IO_SET_READ_NBYTES(ctp, 0)` and return `_RESMGR_NPARTS(0)` to signal EOF.
3. **Handling `_IO_WRITE` (`io_write`)**:
   - Validate with `iofunc_write_verify(ctp, msg, ocb, NULL)` and check `xtype`.
   - Extract `nbytes = _IO_WRITE_GET_NBYTES(msg)` and guard against forged lengths: `if (nbytes > (size_t)ctp->info.srcmsglen - (size_t)ctp->offset - sizeof(io_write_t)) return EBADMSG;`.
   - Set `_IO_SET_WRITE_NBYTES(ctp, nbytes)`, allocate `nbytes + 1` bytes, pull the client payload safely across combine-message or buffer boundaries with `resmgr_msgget(ctp, buf, nbytes, sizeof(msg->i))`, NUL-terminate, process/print, free `buf`, update `IOFUNC_ATTR_MTIME | IOFUNC_ATTR_CTIME`, and return `_RESMGR_NPARTS(0)`.

## Key Takeaways

- **Structure systems as isolated processes communicating via Send/Receive/Reply**; keep send graphs strictly hierarchical and use `MsgDeliverEvent()` for server-to-client notifications.
- **Let `iofunc` and `dispatch` carry POSIX boilerplate**: initialize tables with `iofunc_func_init()`, verify access with `iofunc_*_verify()`, and use `resmgr_msgget()`/`resmgr_msgwrite()` so combine messages and large payloads work transparently.
- **Size thread pools so at least one thread stays `STATE_RECEIVE`-blocked** (`lo_water`/`hi_water`/`maximum`) to prevent priority inversion on the channel, and handle `_NTO_CHF_UNBLOCK` and `io_close_dup()` whenever requests can remain blocked.
- **Use `InterruptAttachThread()` + `InterruptWait(_NTO_INTR_WAIT_FLAGS_UNMASK, NULL)`** for lowest-latency user-space interrupt handling, `posix_spawn()` instead of multithreaded `fork()`, and `procmgr_ability()` to drop and lock unneeded privileges early.

## Connects To

- **Ch 1 (Quickstart Guide)** & **Ch 2 (System Architecture)**: Microkernel scheduling, priority inheritance, and thread personas underpin QNX OS kernel states, ISTs, and IPC primitives.
- **Ch 3 (OS Components & Operations)**: Built executables and resource managers compiled with `qcc` are packaged into IFS images and configured in startup/buildfiles alongside system drivers and `procnto`.
- **Ch 6 (System Security Guide)**: `secpol_resmgr_attach()`, `procmgr_ability()`, `iofunc_client_info_able()`, and ACLs enforce least-privilege policies on resource managers.
- **Ch 7 (Utilities & Libraries)**: Full C library return-value rules, `devctl()`/`ioctl()`, and diagnostic utilities (`pidin`, `slog2info`).
