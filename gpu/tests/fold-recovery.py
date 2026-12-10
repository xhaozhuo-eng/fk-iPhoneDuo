"""Mac/Linux unit harness for the platform-specific display switch boundaries."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


def section(source, start, end):
    return source[source.index(start):source.index(end, source.index(start))]


def execute(compiler, ext, source):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp, 'test.' + ext)
        binary = src.with_suffix('')
        src.write_text(source)
        subprocess.run([*compiler, str(src), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True, timeout=3)


class FoldRecovery(unittest.TestCase):
    def test_full_socket_and_reconnect(self):
        source = (ROOT / 'app/jni/display.c').read_text()
        send = section(source, 'static void send_fold(', 'JNIEXPORT')
        execute(['cc', '-I', str(ROOT / 'kernel')], 'c', '''
#include "display_link.h"
#include <assert.h>
#include <errno.h>
#include <signal.h>
#include <sys/socket.h>
#include <unistd.h>
#define LOGI(...) ((void)0)
static int g_client, g_fold_panel = 1, backpressure = 1;
static ssize_t send_packet(int fd, const void* data, size_t size, int flags) {
    assert(flags & MSG_DONTWAIT);
    if (backpressure) { errno = EAGAIN; return -1; }
    return send(fd, data, size, flags);
}
#define send send_packet
''' + send + '''
int main(void) {
    int pair[2]; struct DisplayPacket packet = {0};
    assert(socketpair(AF_UNIX, SOCK_STREAM, 0, pair) == 0);
    g_client = pair[0];
    #undef send
    alarm(1);
    send_fold();
    alarm(0);
    assert(send(g_client, &packet, sizeof packet, MSG_DONTWAIT | MSG_NOSIGNAL) < 0);
    assert(errno != EAGAIN && errno != EWOULDBLOCK);
    close(pair[0]); close(pair[1]);
    assert(socketpair(AF_UNIX, SOCK_STREAM, 0, pair) == 0);
    g_client = pair[0]; backpressure = 0; send_fold();
    assert(recv(pair[1], &packet, sizeof packet, 0) == sizeof packet);
    assert(packet.magic == kDisplayFold && packet.b == 1);
}
''')

    def test_reader_replay(self):
        source = (ROOT / 'gpu/host/display_out.hpp').read_text()
        body = section(source, '  // Three possible geometries', '  // The reader')
        execute(['c++', '-std=c++17'], 'cpp', '''
#include <cassert>
#include <cstdint>
#include <map>
#include <set>
struct FoldMetrics { unsigned width,height; };
FoldMetrics fold_metrics(unsigned panel) { return {10+panel,20}; }
struct Host {
    unsigned width_=10,height_=20, attempts=0, published=0;
    int *reader_=nullptr,*window_=nullptr;
    std::map<std::pair<unsigned,unsigned>,std::pair<int*,int*>> readers_;
    std::set<int> sent_;
    bool make_reader(unsigned,unsigned,int*& r,int*& w) {
        static int storage;
        if (++attempts == 1) return false;
        r=w=&storage; return true;
    }
    void rvg_android_set_native_window(int*) { ++published; }
''' + body + '''
};
int main() {
    Host h;
    assert(!h.select_panel(1) && h.width_==10 && h.published==0);
    assert(h.select_panel(1) && h.width_==11 && h.published==1);
    assert(h.select_panel(1) && h.attempts==2 && h.published==1);
}
''')

    def test_idle_render_wake(self):
        patch = (ROOT / 'gpu/patches/reims-vgpu.patch').read_text()
        source = '\n'.join(line[1:] for line in patch.splitlines() if line.startswith('+'))
        body = section(source, 'struct Given {', '/// What the render thread draws')
        execute(['rustc', '--edition=2021'], 'rs', '''
use std::{ffi::c_void, ptr::NonNull, sync::{Arc,Weak,mpsc}, time::Duration};
struct Mutex<T>(std::sync::Mutex<T>);
impl<T> Mutex<T> {
    const fn new(value:T)->Self { Self(std::sync::Mutex::new(value)) }
    fn lock(&self)->std::sync::MutexGuard<'_,T> { self.0.lock().unwrap() }
}
struct NativeWindow(usize);
impl NativeWindow {
    unsafe fn acquire(p:NonNull<c_void>)->Self { Self(p.as_ptr() as usize) }
    fn pixels(&self)->(u32,u32) { (1,1) }
}
struct Window(mpsc::Sender<()>);
impl Window {
    fn surface(&self)->&Self {self}
    fn request_draw(&self) { self.0.send(()).unwrap(); }
}
''' + body + '''
fn main() {
    let (tx,rx)=mpsc::channel();
    let window=Arc::new(Window(tx));
    GIVEN.lock().owner=Arc::downgrade(&window);
    unsafe { set_native_window(1 as *mut c_void); }
    rx.recv_timeout(Duration::from_millis(100)).unwrap();
    assert_eq!(GIVEN.lock().window.take().unwrap().0,1);
}
''')


if __name__ == '__main__':
    unittest.main()
