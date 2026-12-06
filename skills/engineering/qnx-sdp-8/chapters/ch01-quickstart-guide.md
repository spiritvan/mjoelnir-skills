# Chapter 1: Quickstart Guide

## Core Idea
QNX SDP is a cross-compiling and debugging environment for building binary images and programs for target boards running QNX OS 8.0. Use an x86-based Windows or Linux development host to run the QNX Tool Suite, and deploy compiled programs to a separate virtual or embedded target system running QNX OS. Choose between the QNX Toolkit for VS Code (recommended option), the QNX Momentics IDE, or the command-line workflow initialized via `qnxsdp-env` scripts, `mkqnximage`, and `qcc`.

## Frameworks Introduced
- **Host-Target Split**: Separate the build/debug environment (development host running the QNX Tool Suite) from the runtime environment (target system running QNX OS and user programs).
- **License-and-Installer Gate**: Deploy a QNX SDP 8 license to a `myQNX` account via `myQNX License Manager` before creating a QNX SDP 8 installation with `QNX Software Center`.
- **Dual-Mode Development Workflow**: Use `QNX Toolkit for VS Code` (recommended) or `QNX Momentics IDE` for integrated project/target management, or source `qnxsdp-env.bat`/`qnxsdp-env.sh` to drive `mkqnximage`, `qcc`, and `scp` from the shell.

## Key Concepts
- **Development Host Requirements**: Use a supported x86-based PC running Windows or Linux (consult *QNX SDP Release Notes* for supported OS versions). QNX SDP is not supported on hosts with ARM processors, and QNX SDP 8.0 does not support macOS.
- **Target System Options**: Run QNX OS on a virtual machine target hosted on your development PC (`VMware`, `Virtual Box`, `QEMU` (Quick EMUlator), or `qvm` (QNX virtual machine, a QNX Hypervisor product)), or on a supported embedded hardware target using a BSP.
- **Host-to-Target Connectivity**: Connect to physical targets via a hard wired USB/serial cable or a network connection (see the BSP documentation and *Working with QNX BSPs* in *Building Embedded Systems*). Communicate with VM targets over IP (`mkqnximage --getip`, `ping`, `scp`, SSH).
- **Licensing Model**: Use `myQNX License Manager` to accept and deploy a license when you are both owner and user (evaluation, non-commercial, or direct software order); otherwise have your company's license administrator deploy the QNX SDP 8 license to your `myQNX` account.
- **IDE and Toolkit Utilities**: Install `QNX Momentics IDE` or `QNX Toolkit for VS Code` after installing QNX SDP 8; both tools frequently invoke QNX OS utilities.

## Mental Models
- **Per-Window Shell Initialization**: Treat `qnxsdp-env.bat` (Windows) and `qnxsdp-env.sh` (Linux) as mandatory per-terminal activation steps. Each command-line window needs its environment variables set from `base_directory` before `mkqnximage` or `qcc` works.
- **Virtual Machine as Networked Board**: Treat a generated VM (`mkqnximage`) the same as remote hardware—boot it (`--run`), discover its IP (`--getip`), verify reachability (`ping`), copy binaries (`scp` to `/tmp`), and execute remotely over SSH or the VM terminal.

## Anti-patterns
- **Using ARM or macOS development hosts**: QNX SDP 8.0 does not support macOS or host systems using ARM processors; provision an x86 Windows or Linux host instead.
- **Generating or running a VM before installing hypervisor software**: Download and install the VM software (for example, VMware) before attempting to run virtual guests.
- **Skipping license deployment before installation**: Ensure a valid QNX SDP 8 license is deployed to your `myQNX` account before attempting to access and install QNX SDP 8 through QNX Software Center.
- **Assuming persistent shell state across terminals**: Do not omit `base_directory\qnxsdp-env.bat` or `source base_directory/qnxsdp-env.sh` when opening a new command-line window.

## Code Examples
Set environment variables from your QNX SDP `base_directory`:

```bat
REM Windows
base_directory\qnxsdp-env.bat
```

```sh
# Linux
source base_directory/qnxsdp-env.sh
```

Minimal target test program (`hello.c`) and `qcc` cross-compilation:

```c
#include <stdio.h>

int main() {
            printf("Hello QNX!\n");
            return 0;
            }
```

```sh
qcc -o hello hello.c
```

## Reference Tables

| Component | Supported / Valid Options | Notes & Constraints |
|---|---|---|
| Development host | Supported x86-based PC (Windows or Linux OS) | ARM-processor hosts and macOS are unsupported in QNX SDP 8.0 |
| Virtual target | `VMware`, `Virtual Box`, `QEMU`, `qvm` | Install VM software (e.g., VMware) before running virtual guests |
| Physical target | Supported embedded hardware target | Requires BSP; connect via USB/serial cable or network |
| Licensing & install | `myQNX` account + `myQNX License Manager` + `QNX Software Center` | License must be deployed before accessing QNX SDP 8 |
| Development UI / CLI | `QNX Toolkit for VS Code` (recommended), `QNX Momentics IDE`, or CLI | Both UI options frequently use QNX OS utilities |

| QNX Toolkit for VS Code Guide Section | Operations Covered |
|---|---|
| *Using the Target Navigator* | Creating a QNX target or QNX virtual machine target; remote file system operations |
| *Developing QNX Projects* | Creating and configuring projects for QNX OS applications |
| *Debugging and Launching* | Running applications with or without the debugger; customizing configurations |
| *Using the System Profiler* | Analyzing system behavior; examining kernel event trace data |

## Worked Example
Run the end-to-end command-line VM bring-up, cross-compile, and execution workflow from the guide:

1. **Initialize the CLI environment** in your command-line window (Windows shown in guide; use `source base_directory/qnxsdp-env.sh` on Linux):
   ```bat
   base_directory\qnxsdp-env.bat
   ```
2. **Create and boot the VM target** (after installing VMware):
   ```sh
   mkdir qnx-vm
   cd qnx-vm
   mkqnximage --type=vmware
   mkqnximage --run
   ```
3. **Discover and verify the target IP**:
   ```sh
   mkqnximage --getip
   ping 192.168.91.128
   ```
4. **Create and compile `hello.c`**:
   ```sh
   mkdir hello-qnx
   cd hello-qnx
   qcc -o hello hello.c
   ```
5. **Deploy and execute on the target** (transfer with `scp`, then run from the VM terminal or remote SSH terminal):
   ```sh
   scp hello root@192.168.91.128:/tmp
   cd /tmp; ./hello
   ```
   Expected output:
   ```text
   Hello QNX!
   ```

## Key Takeaways
- Verify x86 Windows/Linux host eligibility and deploy your `QNX SDP 8` license in `myQNX License Manager` before installing via `QNX Software Center`.
- Default to `QNX Toolkit for VS Code` for integrated target, project, debugging, and `System Profiler` workflows; use `qnxsdp-env` + `mkqnximage` + `qcc` when working from the command line.
- Provision a local VM target with `mkqnximage --type=vmware`, `--run`, and `--getip` to validate toolchain setup before moving to physical BSP hardware.
- Always compile with `qcc`, copy binaries to the target (e.g., `/tmp` via `scp`), and verify execution on the target itself.

## Connects To
- **Ch 2 (System Architecture)**: Microkernel, resource managers, processes, threads, and message-passing services (recommended starting companion to Quickstart).
- **Ch 3 (OS Components & Operations)**: Using BSPs, `mkqnximage`, and configuring USB/serial or network links for physical targets (*Working with QNX BSPs* in *Building Embedded Systems*).
- **Ch 5 (Programming)**: Detailed command-line compilation and debugging workflows (*Compiling and Debugging*).
- **Ch 8 (Migrating to QNX OS 8.0)**: Adapting programs and buildfiles when moving from QNX OS 7.1 to QNX OS 8.0.
