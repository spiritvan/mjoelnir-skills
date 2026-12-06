# Chapter 2: System Architecture

## Core Idea

Build QNX OS systems as a small, preemptible microkernel paired with the Process Manager in `procnto`, coordinating a team of MMU-protected user-space processes via synchronous message-passing IPC. Instead of compiling drivers, filesystems, and network stacks into kernel space, run them as standard processes that adopt regions of the pathname space and inherit the priority of the requesting client thread. This keeps nonpreemptible kernel paths to hundreds of nanoseconds, isolates faults to individual address spaces, and scales a single POSIX codebase from minimal embedded images to multicore, high-availability systems.

## Frameworks Introduced

- **Microkernel + Process Manager (`procnto`) Split**: The microkernel is never scheduled as a thread; CPUs enter it only on a kernel call, hardware interrupt, or exception. Only operations with short execution paths live in the microkernel (threads, message passing, signals, clocks, timers, interrupt handling, semaphores, mutexes, condvars, barriers). Process creation, memory management, and pathname management live in the Process Manager portion of `procnto`, invoked by user threads via `MsgSend*()`.
- **Send-Receive-Reply & Unified Event Subsystem**: Native IPC runs over kernel channels and connections that map directly to file descriptors (FDs). Asynchronous notifications (pulses, POSIX/UNIX signals, timer expirations, `MsgDeliverEvent()`, and `ionotify()`) share one kernel event subsystem driven by `sigevent` cookies (and `MsgRegisterEvent()` handles when security is required).
- **Resource Manager Framework (`resmgr_*()` / `iofunc_*()`)**: User-space servers register mountpoints in `procnto`'s prefix tree and handle connect and I/O messages in an event loop. Use the POSIX-layer `iofunc_*()` library with context (`iofunc_ocb_t`), attribute (`iofunc_attr_t`), and optional mount (`iofunc_mount_t`) structures instead of reimplementing POSIX semantics manually.
- **Modular Subsystem Stacks**: Block storage (`devb-*` + `io-blk.so` + filesystem `.so` plugins such as Power-Safe `fs-qnx6.so`, QCFS `fs-qcfs.so`, and QTD `fs-qtd.so`), character I/O (`devc-*` + `io-char`), networking (`io-sock` + FreeBSD TCP/IP stack + `devs-*.so`), microkernel tracing (`procnto-smp-instr` + `tracelogger` + `TraceEvent()`), and High Availability (HAM + Guardian over `/proc/ham`).

## Key Concepts

### Threads, Processes, and Scheduling
- **Thread vs. Process**: A thread is the minimum unit of execution and the unit of scheduling; a process is a nonschedulable, MMU-protected address-space container holding one or more threads. Threads switch from user persona to kernel persona (elevated privilege, kernel address space visible, kernel stack) on kernel calls while keeping their priority and scheduling policy. In-kernel Interrupt Service Threads (ISTs) from `InterruptAttachEvent()` run in kernel persona only.
- **Prefer POSIX Wrappers**: Use `pthread_*()` calls (`pthread_create()`, `pthread_mutex_lock()`, `pthread_setschedparam()`, `pthread_sigmask()`) over raw microkernel calls (`ThreadCreate()`, `SyncMutexLock()`, `SchedSet()`, `SignalProcmask()`), and use `ThreadCtl()` for QNX-specific controls (`_NTO_TCTL_IO` with `PROCMGR_AID_IO`, `_NTO_TCTL_RUNMASK`). Use `_Thread_local` (C11) or `thread_local` (C++11) for per-thread static storage rather than `pthread_setspecific()`.
- **Priority Model**: QNX OS provides 256 priority levels (`0`–`255`). Scheduling decisions happen per CPU across clusters (groups of associated processors) whenever a thread blocks, is preempted, or yields. Higher-priority `READY` threads always preempt lower-priority threads immediately. Unprivileged processes cap below `priority` (default `63`, tunable via `procnto-smp-instr -P priority`); privileged ranges (`priority`–`253`) require `PROCMGR_AID_PRIORITY`.
- **Scheduling Policies**: Configure per thread:
  - **FIFO**: Runs until blocking or preemption by a higher-priority thread.
  - **Round-robin**: FIFO plus preemption after consuming a timeslice of `4 ×` the clock period.
  - **Sporadic**: Caps CPU consumption in Rate Monotonic Analysis (RMA) using initial budget `C`, normal priority `N`, low priority `L`, and replenishment period `T` (max one pending replenishment per thread). Set `_NTO_CHF_FIXED_PRIORITY` on channels where sporadic server threads must suppress priority inheritance.
- **CPU Offlining**: Lower the clock IST priority from `254` to at most `253` with `procnto -C`, pin a thread per offline CPU via `ThreadCtl(_NTO_TCTL_RUNMASK, ...)`, switch to `SCHED_OFFLINING` at priority `254` (requiring the `runstate` ability), offload timers with `TimerDelegate(_NTO_TIMER_DELEGATE)`, and call `SchedCtl(SCHED_PROCESSOR_OFFLINE)`. Reverse with `_NTO_TIMER_RECLAIM` and `SCHED_PROCESSOR_ONLINE`.

### Synchronization, Clocks, Timers, and Interrupts
- **Mutexes vs. Other Primitives**: Uncontested mutex lock/unlock runs in user space via compare-and-swap (x86) or load/store conditional (ARM) and enters the kernel only on contention. Mutexes default to `PTHREAD_PRIO_INHERIT` (or configure `PTHREAD_PRIO_PROTECT` / `pthread_mutexattr_setrobust()`). Always wrap `pthread_cond_wait()` in a `while (!condition)` loop, and never combine `PTHREAD_MUTEX_RECURSIVE` with a condvar. Reader/writer locks lack priority inheritance and suit frequent-read, rare-write structures. Semaphores (`sem_open()` named, `sem_init()` unnamed) are async-signal-safe and portable across processes, though slower than mutexes (`PTHREAD_PROCESS_SHARED` in shared memory) because every operation enters the kernel.
- **Clocks & Atomic Timeouts**: Time uses unsigned 64-bit nanosecond counters from Jan 1, 1970 (`ClockTime()`, `ClockCycles()` backed by x86 `RDTSC` or ARM `CNTVCT_EL0`, and gradual skewing via `ClockAdjust()`). Arm blocking timeouts atomically with `TimerTimeout()` so preemption before a blocking call cannot drop the timeout. Each clock tick budgets at most 50 timer firings across the `MON` (`CLOCK_MONOTONIC` and relative timers) and `TOD` (`CLOCK_REALTIME` absolute timers) queues: up to 25 `MON`, then up to `max(25, remaining)` `TOD`, then leftover `MON`.
- **Interrupts via ISTs**: QNX OS schedules user-level ISTs rather than legacy ISRs. Attach via `InterruptAttachThread()` (preferred) and loop on `InterruptWait()`. On exception, the kernel posts an internal semaphore to ready the IST, masks the interrupt, issues EOI to the PIC, and lets normal scheduling run the IST; worst-case interrupt latency equals minimum latency (`Til`) plus the longest interrupt-disabled window. On AArch64 GICv2/GICv3, add `[ module=gicv2 ]` or `[ module=gicv3 ]` to `procnto` and verify via `/proc/config` and `/proc/ker/intr`.

### IPC, Memory Management, and Dynamic Linking
- **Native Synchronous Messaging**: `MsgSend()` copies directly between address spaces (optimized via an intermediate buffer for short messages) and supports scatter/gather IOVs up to `524288` parts (`sum <= SSIZE_MAX`). `MsgReply()` and `MsgError()` are nonblocking. Pulses (`MsgSendPulse()`) send nonblocking 8-bit code + 64-bit data payloads. Secure client events by registering `sigevent` cookies with `MsgRegisterEvent()` (adding `SIGEV_FLAG_UPDATEABLE` only if the server may update the value).
- **Signals & Queues**: 64 signals span POSIX regular (`1..40`), POSIX realtime (`41..56`), and 8 always-masked, queued special-purpose signals (`57..64`, including `SIGSELECT`). POSIX message queues (`mqueue` under `/dev/mqueue`) and pipes/FIFOs (`pipe`) layer asynchronous store-and-forward queuing on top of native IPC.
- **Shared & Typed Memory**: Use `shm_open()` + `ftruncate()`/`shm_ctl()` + `mmap()` (4096-byte pages on x86/ARM) for high-bandwidth IPC, using `PROT_NOCACHE` for dual-ported/hardware memory and `MAP_PHYS | MAP_ANON` for contiguous DMA buffers. Use `posix_typed_mem_open()` to map `asinfo` physical regions (`memory`, `ram`, `sysram`, plus `&` intersections and `|` unions). All memory is superlocked (`MAP_LAZY` is ignored). Track private and shared reservations via `/proc/pid/vmstat` (`as_stats.anon_rsv`), `/proc/pid/pmap` (`rsv`), `/proc/pid/mappings`, or `DCMD_PROC_PAGEDATA`.
- **Process Creation & ELF Loading**: Prefer `posix_spawn()` or QNX `spawn()` over `fork()` + `exec*()` to avoid copying and tearing down address spaces. `procnto` and runtime linker `ldqnx-64.so` map ELF execution-view load segments (typically two: text and data) via `mmap()`, resolving symbols in order: `LD_PRELOAD`, the library itself, the global list, and dependent objects (`RTLD_GLOBAL`, `RTLD_GROUP`, `RTLD_WORLD` on `dlopen()`).

### Pathname Space, Filesystems, Character I/O, and High Availability
- **Pathname Space & Resource Managers**: `procnto` routes `open()` calls through its prefix tree longest-match first (and orders identical mountpoints via `before`/`after`). Directory opens (`opendir()`) fan out to all matching servers (unioned mountpoints). Use `ln -Ps` for non-persistent, in-memory procmgr symlinks (requiring `PATHSPACE` ability). Combine messages pack multi-step operations (such as `readblock()` = `io_lseek` + `io_read`, or `stat()` = `open` + `fstat` + `close`) into one atomic IPC.
- **Filesystems & I/O**: `io-blk.so` provides a shared buffer cache (synchronous reads, asynchronous data writes, synchronous metadata writes, optional builtin `blk ramdisk=size`, and `inotify_*()` events). Power-Safe (`fs-qnx6.so`) uses copy-on-write (COW) for all data and metadata, alternating between stable and working superblocks with periodic snapshots (every 10 s by default), foreground/background defragmentation, and AES-256 (`XTS`/`CBC`) encryption domains (`0..119`) managed via `fsencrypt`. Use `fs-qcfs.so` (`lz4hc`/`zstd`) for compressed read-only images, `fs-qtd.so` for Merkle-tree integrity, `devf-*` (FFS3) for NOR flash with wear-leveling and atomic rename, and `io-char` for serial/console/pty drivers (`raw` mode with `MIN`/`TIME`/`TIMEOUT`/`FORWARD`, or `canonical` edited mode).
- **Networking, Tracing & HA**: `io-sock` runs the FreeBSD-derived TCP/IP stack in user space. `procnto-smp-instr` records kernel/CPU-ID events in fast or wide mode (8 vs. 24 bytes for `MsgSendv()`) into circular ring buffers for `tracelogger` / `traceprinter` and accepts custom user events via `TraceEvent()`. The High Availability Manager (HAM) tracks self-attached, externally attached, and global entities as `/proc/ham` (`Entities` -> `Conditions` -> `Actions`), pairs with a shared-memory `Guardian` mirror process so neither is a single point of failure, and executes ordered multistage recoveries (`ham_action_restart()`, `ham_action_waitfor()`, `ham_action_execute()`, and `ham_action_fail*()`).

## Mental Models

- **OS as a Software Bus**: Think of `procnto` as a backplane bus where filesystems, drivers, and network stacks plug in as peer processes—not a monolithic privilege ring.
- **Message Passing as Execution Handoff**: Think of `MsgSend()` as transferring both payload and scheduling priority to the server while the client waits in `REPLY`-blocked state; synchronization and data transfer happen in one step.
- **Prefix Tree as Longest-Match Router**: Think of pathname resolution as longest-prefix routing: `open()` walks from most specific mountpoint to root until one server claims the path, while `opendir()` aggregates all matching servers.
- **Worker Reports Up, Server Replies Work Down**: When a server needs a worker thread to do work without inverting the send hierarchy, have the worker `MsgSend()` to report ready and let the server withhold `MsgReply()` until a job arrives.

## Anti-patterns

- **Cyclic `MsgSend()` Between Peers**: Never allow two threads to `MsgSend()` to each other. Arrange threads in a tree where sends flow strictly upward, using `MsgDeliverEvent()` or deferred `MsgReply()` for downward callbacks.
- **Empty `RECEIVE`-Blocked Server Pool**: Never let a multithreaded server run out of `RECEIVE`-blocked threads on its channel; fallback single-thread `Server boost` cannot prevent priority inversion among queued `SEND`-blocked clients.
- **Separate `alarm()` Before Blocking Calls**: Never arm a timer and then invoke a blocking call; preemption between the two calls can expire the timer before blocking begins. Always use `TimerTimeout()`.
- **Uncached Sync Objects & Mixed `MAP_SHARED` + `write()`**: Never place mutexes, condvars, semaphores, or atomic targets in uncached memory (hardware faults on atomic opcodes), never pass `PTHREAD_MUTEX_RECURSIVE` to `pthread_cond_wait()`, and never mix a writable `MAP_SHARED` file mapping with `write()` on the same file.
- **Calling `fork()` in Multithreaded Processes**: Avoid `fork()` when threads exist or when immediately calling `exec*()`; use `posix_spawn()` or `spawn()` instead.

## Code Examples

Server receive/reply loop using channels and IOVs (`02-system-architecture.txt`, Channels and connections):
```c
chid = ChannelCreate(flags);
SETIOV(&iov, &msg, sizeof(msg));
for(;;) {
    rcv_id = MsgReceivev( chid, &iov, parts, &info );

    switch( msg.type ) {
        /* Perform message processing here */
        }

    MsgReplyv( rcv_id, &iov, rparts );
    }
```

Client library `lseek64()` building a stack-allocated native IPC message (`02-system-architecture.txt`, Message copying):
```c
off64_t lseek64(int fd, off64_t offset, int whence) {
    io_lseek_t msg;
    off64_t off;

    msg.i.type = _IO_LSEEK;
    msg.i.combine_len = sizeof msg.i;
    msg.i.offset = offset;
    msg.i.whence = whence;
    msg.i.zero = 0;
    if(MsgSend(fd, &msg.i, sizeof msg.i, &off, sizeof off) == -1) {
        return -1;
    }
    return off;
}
```

User-space Interrupt Service Thread (IST) loop (`02-system-architecture.txt`, Interrupt calls):
```c
void* hardware_ist(void *unused)
{
    // Attach this thread to the interrupt source.
    int const id = InterruptAttachThread(IRQ_NUM, _NTO_INTR_FLAGS_NO_UNMASK);
    if (id == -1) {
        // Handle errors.
    }

    for (;;) {
        // Wait for the interrupt to assert.
        // The FAST flag is more efficient, but cannot handle timeouts.
        int const rc = InterruptWait(_NTO_INTR_WAIT_FLAGS_UNMASK |
                                     _NTO_INTR_WAIT_FLAGS_FAST, NULL);
        if (rc == -1) {
            // Handle errors.
        }

        // Handle the interrupt. The interrupt is masked and will not be asserted
        // again until InterruptWait() is called again with the UNMASK flag.
    }
}
```

## Reference Tables

### Scheduling Priority Levels (256 Total)

| Priority Range | Owner / Requirement |
| --- | --- |
| `0` | Idle threads |
| `1` through `priority − 1` | Unprivileged or privileged processes (`priority` defaults to `63`, set via `procnto -P`) |
| `priority` through `253` | Privileged processes with `PROCMGR_AID_PRIORITY` |
| `254` | Per-processor clock ISTs and other in-kernel ISTs |
| `255` | Per-processor interprocessor interrupt (IPI) ISTs |

### IPC & Synchronization Selection

| Mechanism | Implemented In | Blocking / Inheritance | Best Used For |
| --- | --- | --- | --- |
| Native `MsgSend*()` / `MsgReceive*()` / `MsgReply*()` | Microkernel | Synchronous send/receive, nonblocking reply; priority inheritance | Primary client/server RPC and driver I/O |
| Pulses (`MsgSendPulse()`) | Microkernel | Nonblocking; 8-bit code + 64-bit data; priority-ordered | Lightweight async server/timer/IRQ notifications |
| `MsgDeliverEvent()` + `sigevent` | Microkernel | Nonblocking; supports `MsgRegisterEvent()` handles | Server-to-client async callbacks (`ionotify()`, `select()`) |
| POSIX message queues (`mq_*()`) | Kernel + `mqueue` | Nonblocking store-and-forward; no priority inheritance | Portable, decoupled named priority queues |
| Shared memory (`shm_open()` + `mmap()`) | `procnto` | Unsynchronized alone; pair with `MsgSend()` or mutexes | Maximum-bandwidth bulk block transfers |
| Mutexes (`pthread_mutex_*()`) | User atomic + Kernel on contention | Priority-ordered; `PTHREAD_PRIO_INHERIT` default | Short critical sections; interprocess via `PTHREAD_PROCESS_SHARED` |
| Semaphores (`sem_open()` / `sem_init()`) | Microkernel | Always enters kernel; async-signal-safe; no inheritance | Signal-handler wakeups and portable IPC sync |

### Core Thread States

| State | Meaning |
| --- | --- |
| `STATE_RUNNING` / `STATE_READY` | Executing on a CPU / runnable and queued by priority |
| `STATE_SEND` / `STATE_REPLY` | `MsgSend()` waiting for `MsgReceive()` / waiting for `MsgReply()` |
| `STATE_RECEIVE` / `STATE_SEND_NOTIFY` | Server waiting on channel / waiting for notification of `SEND`-blocked client |
| `STATE_MUTEX` / `STATE_CONDVAR` / `STATE_SEM` | Blocked on mutex / condition variable / semaphore |
| `STATE_INTR` / `STATE_WAITPAGE` / `STATE_DEAD` | Waiting in `InterruptWait()` / waiting for physical page / awaiting `pthread_join()` |

## Worked Example

**Message-Driven Priority Inheritance Across Concurrent Clients** (`02-system-architecture.txt`, Priority inheritance and messages):

Consider a channel with a server thread initially at priority `22`, a client thread `T1` at priority `13`, a client thread `T2` at priority `10`, and an unrelated thread `T3` at priority `11`.

1. **Client `T2` sends to the waiting server**: The server is `RECEIVE`-blocked on its channel. `T2` (priority `10`) calls `MsgSend()`. Because the server is already waiting on `MsgReceive()`, `T2` skips `STATE_SEND` and enters `STATE_REPLY` immediately. Without priority inheritance, `T2`'s request would run at priority `22`, inverting priority. Instead, when the server receives `T2`'s message, its effective priority drops to `10` to match `T2`. (If the server lacked `PROCMGR_AID_PRIORITY` and received from a privileged client, it would cap at the highest unprivileged priority.)
2. **Higher-priority `T1` sends while the server is busy at priority `10`**: Before the server finishes `T2`'s work, `T1` (priority `13`) calls `MsgSend()` and blocks in `STATE_SEND`. Because `13 > 10`, the kernel boosts the server's effective priority to `13` *at send time*—before `MsgReceive()` is called. If the kernel waited until `MsgReceive()`, thread `T3` (priority `11`) becoming `READY` would preempt the priority-`10` server and delay `T1` (priority `13`).
3. **Server replies and receives next request**: When the server calls `MsgReply()` to unblock `T2` (moving `T2` to `STATE_READY`), the server's priority does *not* revert automatically on reply. It executes at `13`, calls `MsgReceive()`, immediately dequeues `T1`'s request from the priority-ordered send list, and only lowers its priority later if it receives a message or pulse from a lower-priority sender or explicitly calls `pthread_setschedparam()` / `pthread_setschedprio()`. (If multiple threads had been `SEND`-blocked with no `RECEIVE`-blocked server thread available, the kernel's fallback `Server boost` would boost one channel-associated server thread and restore original priorities once no `SEND`-blocked threads remain.)

## Key Takeaways

- Keep the microkernel minimal and unscheduled; place drivers, filesystems, and network stacks in MMU-isolated user-space resource managers communicating via native IPC.
- Use `MsgSend*()`/`MsgReceive*()`/`MsgReply*()` as both data transport and synchronization, structuring sends strictly upward in a thread hierarchy and delegating downward notifications to `MsgDeliverEvent()` or deferred replies.
- Preserve real-time determinism by keeping at least one `RECEIVE`-blocked server thread per channel, arming timeouts atomically with `TimerTimeout()`, handling hardware interrupts via ISTs (`InterruptAttachThread()`/`InterruptWait()`), and choosing `FIFO`, `Round-robin`, or `Sporadic` scheduling per thread.
- Pair `shm_open()`/`mmap()` with message passing for bulk data, monitor memory reservations with `/proc/pid/pmap` and `vmstat`, and use Power-Safe COW (`fs-qnx6.so`) plus HAM/Guardian for fault-resilient systems.

## Connects To

- **Ch 3 (OS Components & Operations)**: Startup `asinfo` segments, kernel callouts, `mkifs` buildfiles, `io-sock`, HAM multistage recovery, and `tracelogger` / `traceprinter` analysis.
- **Ch 5 (Programming)**: Practical programming walkthroughs for processes, threads, message passing, interrupts, SMP clusters/runmasks, and writing resource managers (`resmgr_attach()`, `dispatch_*()`, `iofunc_*()`).
- **Ch 6 (System Security Guide)**: `procmgr_ability()`, `secpol`, QTD, and least-privilege enforcement.
