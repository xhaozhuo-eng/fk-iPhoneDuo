// SPDX-License-Identifier: GPL-3.0-or-later
package dev.idroid.panel;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.util.Locale;

/** A boot observes only its own host. A reset invalidates older observers. */
final class GpuWatch {
    enum Mode { FULL, MALI, CPU }
    private static Mode mode = Mode.FULL;
    private static long generation;

    static synchronized Mode mode() { return mode; }
    static synchronized long generation() { return generation; }

    // L1 has no workaround for these three runtime floor requirements.
    static synchronized void probeRefused(long probeGeneration, String line) {
        if (probeGeneration != generation || !line.contains("the device is below the runtime's floor: it lacks ")
                || !line.contains("refused (rt-refused-no-device)")) return;
        if (line.contains("VkPhysicalDeviceFeatures.shaderClipDistance")
                || line.contains("VkPhysicalDeviceFeatures.shaderTessellationAndGeometryPointSize")
                || line.contains("VkPhysicalDeviceFeatures.vertexPipelineStoresAndAtomics")) {
            generation++;
            mode = Mode.CPU;
        }
    }

    static synchronized long begin() { return ++generation; }
    static synchronized void reset() { generation++; mode = Mode.FULL; }
    static synchronized void failed(long boot) {
        if (generation != boot) return;
        generation++;
        if (mode == Mode.FULL) mode = Mode.MALI;
        else mode = Mode.CPU;
    }

    static void observe(Process host, File gpuLog, File kernelLog, long boot) {
        Thread thread = new Thread(() -> {
            Tail gpu = new Tail(gpuLog);
            Tail kernel = new Tail(kernelLog);
            try {
                while (true) {
                    synchronized (GpuWatch.class) { if (boot != generation) return; }
                    if (gpu.rejected() || kernel.rejected() || (!host.isAlive() && host.exitValue() != 0)) {
                        failed(boot);
                        return;
                    }
                    if (!host.isAlive()) return;
                    Thread.sleep(500);
                }
            } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        }, "gpu-watch");
        thread.setDaemon(true);
        thread.start();
    }

    private static final class Tail {
        final File file;
        long offset;
        String suffix = "";
        Tail(File file) { this.file = file; }
        boolean rejected() {
            try (RandomAccessFile r = new RandomAccessFile(file, "r")) {
                if (r.length() < offset) { offset = 0; suffix = ""; }
                r.seek(offset);
                byte[] data = new byte[8192];
                for (int n; (n = r.read(data)) > 0;) {
                    offset += n;
                    String chunk = suffix + new String(data, 0, n, java.nio.charset.StandardCharsets.ISO_8859_1)
                            .toLowerCase(Locale.ROOT);
                    if (chunk.contains("rt-refused") || chunk.contains("below floor") ||
                            chunk.contains("pipeline compilation failed") || chunk.contains("sigsegv")) return true;
                    suffix = chunk.substring(Math.max(0, chunk.length() - 32));
                }
            } catch (IOException ignored) { /* Log may not exist yet. */ }
            return false;
        }
    }
}
