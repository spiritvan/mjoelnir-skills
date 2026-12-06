# Chapter 4: Graphics

## Core Idea

QNX Screen Graphics Subsystem implements a client/server composited windowing architecture (`screen` server plus `libscreen` clients) where applications always render into off-screen memory buffers and the server composes or bypasses them onto displays via pluggable hardware modules (OpenWF Display `wfd-server`/WFD drivers, GPU/EGL/Vulkan stacks, allocators, and blitters). Around `screen`, QNX SDP 8.0 provides dedicated libraries for display timing configuration (`libwfdcfg`), direct safety-critical display posting (`wfd-server`), video capture (`libcapture` and `vcap-mgr`), touch drivers (`libinputevents`), gesture state machines (`gestures`), and image codecs (`libimg`).

## Frameworks Introduced

- **Screen Client/Server & Plug-in Stack**: `screen` resource manager loads `wfd-dlls`, allocator (`screen-<alloc-config>.so` or `WFD_QNX_egl_images`), blitter (`screen-<blit-config>.so`), GPU (`gpu-dlls`), and composition modules configured in `graphics.conf`.
- **Screen Command Batching (Execution Types)**: Every `libscreen` API call is classified as **Immediate execution** (runs synchronously without flushing), **Delayed execution** (queued in the context's client-side command buffer), **Flushing execution** (flushes the command buffer and reads state back), or **Apply execution** (flushes queued commands and triggers display updates).
- **Display Integration & Direct Posting (`wfdcfg` + `wfd-server`)**: Use `libwfdcfg` (`wfdcfg_timing`, `wfdcfg_keyval` extensions) to supply panel timings and backlight/port callbacks to a WFD driver. Deploy `wfd-server` (`libWFDclient.so`) ahead of `screen` when safety-critical or independent clients must own dedicated hardware pipelines via `wfdDeviceCommit()` alongside standard Screen clients.
- **Screen DDK Buffer & Blit Model**: Platform drivers implement `screen/alloc.h` (`create_scrmem()` or `create_images()`/`destroy_images()`), `screen/blit.h`, and `screen/gpu.h` on top of `libmemobj` (`struct memobj`) and `libscrmem` (`struct scrmem`).
- **Input, Gestures, Image, and Video Capture Pipelines**: Use `mtouch_driver_attach()` (`libinputevents`) for touch controller drivers, `gestures_set_process_event()` with `gesture_add_mustfail()` for multi-touch gesture state machines, `img_lib_attach()` (`libimg`) for `img_codec_*.so` decoding, and `capture_create_context()` / `vcap-mgr` for camera and video input.

## Key Concepts

### Contexts, Privileges, and Security Transitions
Create a connection with `screen_create_context(&ctx, flags)` before allocating any Screen object except `screen_event_t`. Context flags are a bitmask of `SCREEN_APPLICATION_CONTEXT` (0), `SCREEN_WINDOW_MANAGER_CONTEXT`, `SCREEN_INPUT_PROVIDER_CONTEXT`, `SCREEN_POWER_MANAGER_CONTEXT`, `SCREEN_DISPLAY_MANAGER_CONTEXT` (requires effective UID `root` or `/dev/screen/.dpymgr` write access), `SCREEN_INPUT_MANAGER_CONTEXT`, and `SCREEN_BUFFER_PROVIDER_CONTEXT` (required to attach external `screen_create_buffer()` memory).

Screen enforces POSIX-style `rwx` permissions across owner, parent/manager, UID, GID, PID, process group, application group, and other classes via `SCREEN_PROPERTY_PERMISSIONS`. Set string permissions (e.g., `"user:1000:rw-"`) with `screen_set_window_property_cv()` when targeting a specific external PID, UID, or context ID, because integer bitmasks only express `SCREEN_PERMISSION_*` classes relative to the owner or `OTH`. When running under QNX security policies, start `screen` (and `drm-*` if separate) with initialization abilities, then write `drop_privileges` to `/dev/screen/command` (and `/dev/dri/qnxcommand`) to force deferred driver initialization and drop to runtime privileges.

### Render Targets, Buffers, and Resource Sharing
Screen exposes three render targets: **Windows** (on-screen, multi-buffered, require at least one configured display), **Streams** (off-screen, multi-buffered producer/consumer queues), and **Pixmaps** (off-screen, single-buffered).
- **Internal vs. external buffers**: Call `screen_create_window_buffers()`, `screen_create_stream_buffers()`, or `screen_create_pixmap_buffer()` for Screen-managed memory. Use `screen_create_buffer()` with `SCREEN_BUFFER_PROVIDER_CONTEXT` when a driver or capture engine allocates its own memory; when passing a shared-memory FD via `SCREEN_PROPERTY_FD`, seal it with `shm_ctl(fd, SHMCTL_SEAL, 0, 0)` and ensure `SHMCTL_REVOCABLE` is not set.
- **Usage flags before creation**: Set `SCREEN_PROPERTY_USAGE` before creating buffers. Include `SCREEN_USAGE_READ` and/or `SCREEN_USAGE_WRITE` for CPU access (`SCREEN_PROPERTY_POINTER` and `SCREEN_PROPERTY_STRIDE`), `SCREEN_USAGE_NATIVE` for `screen_blit()`/`screen_fill()`, `SCREEN_USAGE_OPENGL_ES2`/`SCREEN_USAGE_OPENGL_ES3`/`SCREEN_USAGE_VULKAN` for GPU rendering, and `SCREEN_USAGE_CAPTURE` for video capture destinations.
- **Cloning vs. Streams**: Use `screen_share_window_buffers()`, `screen_share_stream_buffers()`, or `screen_share_display_buffers()` to clone content without copying pixels. Use streams (`SCREEN_STREAM_MODE_FIFO` when consumer-paced, `SCREEN_STREAM_MODE_MAILBOX` when producer-paced such as video capture/playback) with `screen_consume_stream_buffers()`, `screen_acquire_buffer()`, and `screen_release_buffer()` when an application consumes frames instead of Screen.

### Window Hierarchy, Coordinate Systems, and Composition
Windows organize into hierarchies using `screen_create_window_type()` (`SCREEN_APPLICATION_WINDOW`, `SCREEN_CHILD_WINDOW`, `SCREEN_EMBEDDED_WINDOW`, OR'd with `SCREEN_ROOT_WINDOW`). Child and embedded windows remain invisible until they call `screen_join_window_group()` with a parent's unique `SCREEN_PROPERTY_ID` (do not confuse `SCREEN_PROPERTY_ID` with the user-assigned `SCREEN_PROPERTY_ID_STRING`). Mark an external compositor's top window as `SCREEN_ROOT_WINDOW` so Screen composites only the root window and lets the root window consume its children via streams or `SCREEN_EVENT_POST`.

Separate **display-related properties** (`SCREEN_PROPERTY_POSITION`, `SCREEN_PROPERTY_SIZE`, `SCREEN_PROPERTY_CLIP_POSITION`, `SCREEN_PROPERTY_CLIP_SIZE`, `SCREEN_PROPERTY_VISIBLE`, `SCREEN_PROPERTY_ZORDER`, `SCREEN_PROPERTY_GLOBAL_ALPHA`) from **content-related properties** (`SCREEN_PROPERTY_SOURCE_POSITION`, `SCREEN_PROPERTY_SOURCE_SIZE`, `SCREEN_PROPERTY_ROTATION`, `SCREEN_PROPERTY_TRANSPARENCY`, `SCREEN_PROPERTY_ALPHA_MODE`). When a window manager is active, only the manager or parent can modify layout properties unless `SCREEN_PROPERTY_SELF_LAYOUT` is enabled or applied via a `graphics.conf` `class` preset (`SCREEN_PROPERTY_CLASS`).

Screen dynamically selects between four composition paths per scene: **hardware layers (pipelines)** (zero-copy scanout, bypasses framebuffer), **2D bit-blitting**, **3D GPU shaders**, and **CPU**. Screen automatically enables **composition bypass** when a single fullscreen window covers a display unless `force-composition = true` or `allow-bypass = false` is set in `graphics.conf`.

### `graphics.conf`, OpenWF (`wfdcfg` / `wfd-server`), and Video Capture
`graphics.conf` (in `/usr/lib/graphics/<platform>/`) has two top-level blocks: `begin khronos ... end khronos` (`egl display` and `wfd device` subsections) and `begin winmgr ... end winmgr` (`globals`, `display`, `virtual display`, and `class` subsections). Keep `defer-framebuffer-creation = true` (default) for fast boot unless you configure display `rotation`, which requires `defer-framebuffer-creation = false`.

For custom panels, define `wfdcfg_timing` entries (`pixel_clock_kHz`, `hpixels`, `vlines`, `hsw`, `vsw`, `hfp`, `vfp`, `hbp`, `vbp`, `flags`) and optional `wfdcfg_keyval` extension arrays in `wfdcfg.c`. When running `wfd-server`, start `wfd-server -c <config>` before `screen -c <config>`, set `wfd-dlls = libWFDclient.so`, specify `wfd-server-wfd-dlls` and `wfd-server-config-device1` (for Screen) plus additional device IDs for direct OpenWFD clients, and omit `alloc-config` from `globals` in favor of `wfd-server-alloc-config`.

For camera/video input, use `libcapture` (`capture_create_context()`, `capture_is_property()`, `capture_set_property_i()`, `capture_set_property_p()`, `capture_update()`, `capture_get_frame()`, `capture_release_frame()`, `capture_destroy_context()`). When multiple consumers or hypervisor guests must share a single video input source, run `vcap-mgr` (with `/etc/vcap-mgr.conf` or `/dev/vcap-mgr/command`) after `screen` starts to multiplex capture frames into Screen streams and windows.

### Input, Gestures, Images, and Wayland
- **Input & Touch Drivers**: Screen routes `SCREEN_EVENT_KEYBOARD`, `SCREEN_EVENT_POINTER`, and `SCREEN_EVENT_MTOUCH_*` events to focused displays, windows, or input sessions (`screen_create_session_type()`). Touch drivers implement `mtouch_driver_init()`, `mtouch_driver_fini()`, `get_contact_id()`, `is_contact_down()`, and `get_coords()`, attach via `mtouch_driver_attach()`, and feed packets via `mtouch_driver_process_packet()`.
- **Gestures**: Add built-in recognizers (`tap`, `double_tap`, `triple_tap`, `long_press`, `press_and_tap`, `two_finger_tap`, `two_finger_double_tap`, `swipe`, `pinch`, `rotate`, `two_finger_pan`) to a `gestures_set` (`gestures_set_alloc()`, `gestures_set_add()`). Feed `mtouch_event_t` events to `gestures_set_process_event()` or `gestures_set_process_event_list()`. Timer-based recognizers (double tap, triple tap, long press, two-finger double tap) invoke callbacks asynchronously with `async = 1`.
- **Images & Wayland**: Initialize `libimg` with `img_lib_attach(&ilib)` (reads `/etc/system/config/img.conf`), decode with `img_load_file()` or `img_decode_begin()`/`img_decode_frame()`, and free `img.access.direct.data` and `img.palette` before `img_lib_detach()`. For Wayland clients, run Weston with the QNX Screen backend (`libepoll`, `libtimerfd`, `libsignalfd`, `libeventfd`, `libffi`), remembering that Wayland windows cannot be mixed with native Screen windows inside the same compositor tree.

## Mental Models

- **Read `SCREEN_PROPERTY_RENDER_BUFFERS` inside the loop**: Screen rotates buffer handles internally on every `screen_post_window()` or `screen_post_stream()`. Always treat `screen_buf[0]` from the current `SCREEN_PROPERTY_RENDER_BUFFERS` query as your write target rather than caching buffer pointers across frames.
- **Flush before expecting delayed errors or cross-process visibility**: `screen_set_*_property_*()` calls are delayed execution; they queue locally and only commit on a flushing/apply call (`screen_flush_context()`, `screen_get_*_property_*()`, `screen_post_window()`). When debugging, call `screen_flush_context(ctx, SCREEN_WAIT_IDLE)` right after property changes to isolate which call failed.
- **Keep callbacks fast; keep threads off shared window handles**: Gesture callbacks run under a gesture-set lock (including from the timer thread when `async == 1`), so never render inside `gesture_callback_f`. Likewise, guard or restrict each `screen_window_t` to one rendering thread so `SCREEN_PROPERTY_RENDER_BUFFERS` never goes stale.

## Anti-patterns

- **Forgetting `SCREEN_USAGE_READ`/`SCREEN_USAGE_WRITE` on software buffers**: Without these flags, `screen_get_buffer_property_pv(..., SCREEN_PROPERTY_POINTER, ...)` fails because the buffer is not mapped into the client's address space.
- **Re-passing a driver-allocated capture pointer into `capture_set_property_p()`**: Querying a buffer pointer with `capture_get_property_p()` and passing it back via `capture_set_property_p()` causes the capture driver to free driver-allocated buffers and assume application ownership, leading to corruption.
- **Setting layout properties directly under an active window manager**: Writing `SCREEN_PROPERTY_SIZE` or `SCREEN_PROPERTY_POSITION` from an application window is ignored when a window manager controls layout unless `SCREEN_PROPERTY_SELF_LAYOUT` or a `graphics.conf` `class` is used.
- **Leaving `capture_destroy_context()` uncalled or leaking event-acquired window handles**: Failing to call `capture_destroy_context()` before exit risks memory corruption; failing to call `screen_destroy_window()` when `SCREEN_EVENT_CLOSE` delivers a non-NULL handle retrieved via `screen_get_event_property_pv()` leaks local tracking state.
- **Setting `alloc-config` in `globals` when using `wfd-server`**: `wfd-server` manages buffer allocation via `wfd-server-alloc-config` in `wfd device 1`; leaving `alloc-config` in `globals` conflicts with `wfd-server`.

## Code Examples

### Example 1: `graphics.conf` with Khronos, WFD, Display, and Class Subsections
```text
begin khronos
  begin egl display 1
    egl-dlls = [IMG%s] libusc.so libsrv_um.so libpvr2d.so libIMGegl.so
    glesv2-dlls = libusc.so libsrv_um.so libusc.so libIMGegl.so libImgGLESv2.so
    gpu-dlls = libsrv_um.so libpvr2d.so pvrsrv.so
    gpu-string = SGX540rev120
    aperture = 200
  end egl display

  begin wfd device 1
    wfd-dlls = libomap4modes-panda.so libWFDomap4430.so
  end wfd device
end khronos

begin winmgr
  begin globals
    blit-config = pvr2d
    blits-logsize = 4096
    input-logsize = 8192
    requests-logsize = 65536
  end globals

  begin display 1
    formats = rgba8888 rgbx8888 nv12
    video-mode = 1280 x 720 @ 60
  end display

  begin class framebuffer
    pipeline = 3
    display = hdmi
    buffer-size = 1280x720
    format = rgba8888
    usage = pvr2d
  end class
end winmgr
```

### Example 2: EGL + OpenGL ES Hardware Rendering Setup on Screen
```c
int usage = SCREEN_USAGE_OPENGL_ES2 | SCREEN_USAGE_OPENGL_ES3;
int format = SCREEN_FORMAT_RGBA8888;
int interval = 1;
screen_set_window_property_iv(screen_win, SCREEN_PROPERTY_USAGE, &usage);
screen_set_window_property_iv(screen_win, SCREEN_PROPERTY_FORMAT, &format);
screen_set_window_property_iv(screen_win, SCREEN_PROPERTY_SWAP_INTERVAL, &interval);
screen_create_window_buffers(screen_win, 2);

EGLDisplay egl_disp = eglGetDisplay(EGL_DEFAULT_DISPLAY);
eglInitialize(egl_disp, NULL, NULL);
/* Select EGLConfig matching surface_type and RGBA sizes via eglGetConfigs() */
EGLContext egl_ctx = eglCreateContext(egl_disp, egl_conf, EGL_NO_CONTEXT, NULL);
EGLSurface egl_surf = eglCreateWindowSurface(egl_disp, egl_conf, screen_win, (EGLint *)&egl_surf_attr);
eglMakeCurrent(egl_disp, egl_surf, egl_surf, egl_ctx);
/* Render with GLES, then post: */
eglSwapBuffers(egl_disp, egl_surf);
```

### Example 3: Disambiguating Tap vs. Double Tap in Gestures
```c
gesture_tap_t *tap;
gesture_double_tap_t *double_tap;
/* Prevent tap from firing while double_tap is still viable */
gesture_add_mustfail(&tap->base, &double_tap->base);
```

## Reference Tables

### Screen Render Targets and Window Types
| Construct | Role / Destination | Buffers | Key Rules |
| :--- | :--- | :--- | :--- |
| `SCREEN_APPLICATION_WINDOW` | On-screen top-level window | Multiple | Coordinates relative to display (or parent if grouped) |
| `SCREEN_CHILD_WINDOW` | On-screen dialog / overlay | Multiple | Floating by default; must call `screen_join_window_group()` |
| `SCREEN_EMBEDDED_WINDOW` | On-screen embedded control | Multiple | Non-floating; clipped to parent destination/viewport |
| `SCREEN_ROOT_WINDOW` | External compositor consumer | Multiple | OR'd with window type; Screen ignores its children |
| Stream (`screen_stream_t`) | Off-screen producer/consumer | Multiple | `FIFO` (consumer-paced) or `MAILBOX` (producer-paced) |
| Pixmap (`screen_pixmap_t`) | Off-screen single surface | Single | Copy to window via `screen_blit()` or texture to display |

### Common `SCREEN_PROPERTY_USAGE` Flags
| Usage Flag | Purpose |
| :--- | :--- |
| `SCREEN_USAGE_READ` / `SCREEN_USAGE_WRITE` | Enables CPU mapping (`SCREEN_PROPERTY_POINTER`) and forbids tiled format substitution |
| `SCREEN_USAGE_NATIVE` | Required for `screen_blit()` and `screen_fill()` |
| `SCREEN_USAGE_OPENGL_ES2` / `ES3` / `VULKAN` | Targets GPU Khronos rendering APIs |
| `SCREEN_USAGE_OVERLAY` | Hints Screen to assign a non-composited hardware pipeline (implies `SCREEN_USAGE_DISPLAY`) |
| `SCREEN_USAGE_CAPTURE` | Allows video capture drivers to write frames into the buffer |
| `SCREEN_USAGE_ROTATION` / `PHYSICAL` | Supports zero-realloc orientation swap / requests physically contiguous memory |

### Graphics Diagnostic Tools
| Tool / Path | Usage |
| :--- | :--- |
| `slog2info -b screen` | Inspect `screen` startup, `graphics.conf`, and driver errors |
| `/dev/screen/0/dpy-*` & `win-*` | Check `bypass`, active `video mode`, `plane` pipelines, and `str-*` buffers (requires `screen-debug.so`) |
| `screeninfo` / `screencmd` | Decode `/dev/screen` binary state / change Screen object properties |
| `gltracelogger` / `gltraceprinter` | Capture and decode OpenGL ES API calls |
| `wfd-server -c <conf> -e` | Enumerate WFD ports, pipelines, and `wfd-server-config-device%d` ownership |

## Worked Example

**Double-buffered Screen application loop with `screen_fill()`, `screen_post_window()`, and event handling** (from *Screen Graphics Subsystem Developer's Guide — Getting started*):

1. **Create context, window, and double buffers**:
```c
#include <stdlib.h>
#include <sys/keycodes.h>
#include <screen/screen.h>

int main(void) {
    screen_context_t screen_ctx;
    screen_window_t screen_win;
    screen_event_t screen_ev;
    int usage = SCREEN_USAGE_NATIVE;
    int nbuffers = 2;
    int val;

    screen_create_context(&screen_ctx, SCREEN_APPLICATION_CONTEXT);
    screen_create_window(&screen_win, screen_ctx);
    screen_set_window_property_iv(screen_win, SCREEN_PROPERTY_USAGE, &usage);
    screen_create_window_buffers(screen_win, nbuffers);
    screen_create_event(&screen_ev);
```
2. **Drain queued events without blocking (`timeout = 0`), render to `screen_buf[0]`, and post**:
```c
    while (1) {
        while (!screen_get_event(screen_ctx, screen_ev, 0)) {
            screen_get_event_property_iv(screen_ev, SCREEN_PROPERTY_TYPE, &val);
            if (val == SCREEN_EVENT_NONE) {
                break;
            }
            if (val == SCREEN_EVENT_KEYBOARD) {
                screen_get_event_property_iv(screen_ev, SCREEN_PROPERTY_FLAGS, &val);
                if (val & KEY_DOWN) {
                    screen_get_event_property_iv(screen_ev, SCREEN_PROPERTY_SYM, &val);
                    if (val == KEYCODE_ESCAPE) {
                        screen_destroy_event(screen_ev);
                        screen_destroy_window(screen_win);
                        screen_destroy_context(screen_ctx);
                        return EXIT_SUCCESS;
                    }
                }
            }
        }

        screen_buffer_t screen_buf[2];
        screen_get_window_property_pv(screen_win,
                                      SCREEN_PROPERTY_RENDER_BUFFERS,
                                      (void **)screen_buf);

        int win_background[] = { SCREEN_BLIT_COLOR, 0xffffff00, SCREEN_BLIT_END };
        screen_fill(screen_ctx, screen_buf[0], win_background);

        screen_post_window(screen_win, screen_buf[0], 0, NULL, 0);
    }
}
```
Notice why every step matters: `SCREEN_USAGE_NATIVE` enables `screen_fill()`; `nbuffers = 2` lets `screen` scan out or composite one buffer while the app fills the other; querying `SCREEN_PROPERTY_RENDER_BUFFERS` inside the `while (1)` loop gets the newly rotated front-of-render-list handle `screen_buf[0]`; and `screen_post_window()` flushes the delayed `screen_fill()` command and triggers composition or pipeline flip.

## Key Takeaways

- Always query `SCREEN_PROPERTY_RENDER_BUFFERS` inside the render loop after `screen_post_window()` or `screen_post_stream()` because Screen rotates available buffer handles on every post.
- Match `SCREEN_PROPERTY_USAGE` flags to the actual producer/consumer (`READ|WRITE` for CPU pointers, `NATIVE` for blits, `OPENGL_ES2`/`ES3` for EGL, `CAPTURE` for `libcapture`) before creating buffers.
- Understand command batching: `Delayed execution` setters require a `Flushing` or `Apply` call (`screen_flush_context()`, `screen_post_window()`) before errors surface or cross-process state updates.
- Reserve `wfd-server` for mixed-criticality displays where direct WFD clients need guaranteed hardware pipelines, and never combine `alloc-config` in `globals` with `wfd-server`.
- Always call `capture_destroy_context()` before exit and free `SCREEN_EVENT_CLOSE` window handles with `screen_destroy_window()` when you previously retrieved them.

## Connects To

- **Ch 2 (System Architecture)**: Screen (`screen`), `wfd-server`, `drm-*`, and `vcap-mgr` run as QNX resource managers; external Screen buffers (`SCREEN_PROPERTY_FD`) rely on `shm_open()`, `shm_ctl(SHMCTL_SEAL)`, and physical/virtual memory mapping rules.
- **Ch 5 (Programming)**: Asynchronous notifications use Neutrino channels, pulses (`SIGEV_PULSE_INIT`), and `MsgReceivePulse()`.
- **Ch 6 (System Security Guide)**: Transitioning `screen` and `drm-*` out of root initialization abilities via `/dev/screen/command` (`drop_privileges`) and granting `channel_connect` abilities to clients depends on QNX security policies.
- **Ch 8 (Migrating to QNX OS 8.0)**: Integer display identifiers (`begin display 1`), `gles2blt`, `SCREEN_EVENT_CREATE`/`CLOSE`, and `libOpenGL.so`.
