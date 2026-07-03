import ctypes
import time
from typing import Dict

from bcc import BPF

from database.access import DatabaseClient
from utils.logger import get_logger


class Event(ctypes.Structure):
    _fields_ = [
        ("pid", ctypes.c_uint32),
        ("ts", ctypes.c_uint64),
        ("address", ctypes.c_uint64),
        ("size", ctypes.c_uint64),
        ("pages", ctypes.c_int32),
        ("comm", ctypes.c_char * 16),
    ]


BPF_PROGRAM = r"""
#include <uapi/linux/ptrace.h>
#include <linux/mm.h>
#include <linux/sched.h>

struct event_t {
    u32 pid;
    u64 ts;
    u64 address;
    u64 size;
    int pages;
    char comm[TASK_COMM_LEN];
};

BPF_PERF_OUTPUT(events);

int trace_mm_fault(struct pt_regs *ctx, struct mm_struct *mm, struct vm_area_struct *vma, unsigned long address, unsigned int flags) {
    struct event_t event = {};
    event.pid = bpf_get_current_pid_tgid() >> 32;
    event.ts = bpf_ktime_get_ns();
    event.address = address;
    event.size = 0;
    event.pages = 1;
    bpf_get_current_comm(&event.comm, sizeof(event.comm));
    events.perf_submit(ctx, &event, sizeof(event));
    return 0;
}
"""


class EBPFEventCollector:
    def __init__(self, config: Dict):
        self.log = get_logger(self.__class__.__name__)
        self.db = DatabaseClient(config["ebpf"]["sqlite_path"])
        self.bpf = BPF(text=BPF_PROGRAM)
        self.bpf.attach_kprobe(event="__handle_mm_fault", fn_name="trace_mm_fault")

    def _record_event(self, event_type: str, metadata: Dict) -> None:
        timestamp = int(time.time())
        self.db.insert_event(timestamp, event_type, f"eBPF {event_type}", metadata)
        self.log.info("Recorded eBPF event %s %s", event_type, metadata)

    def _process_event(self, cpu, data, size) -> None:
        event = ctypes.cast(data, ctypes.POINTER(Event)).contents
        metadata = {
            "pid": int(event.pid),
            "timestamp_ns": int(event.ts),
            "address": int(event.address),
            "size": int(event.size),
            "pages": int(event.pages),
            "comm": event.comm.decode("utf-8", errors="ignore").strip("\x00"),
        }
        self._record_event("page_fault", metadata)

    def start(self) -> None:
        self.log.info("Starting eBPF event collector")
        self.bpf["events"].open_perf_buffer(self._process_event)
        while True:
            try:
                self.bpf.perf_buffer_poll(timeout=1000)
            except KeyboardInterrupt:
                self.log.info("Shutting down eBPF collector")
                break
            except Exception as exc:
                self.log.exception("eBPF collector error: %s", exc)
