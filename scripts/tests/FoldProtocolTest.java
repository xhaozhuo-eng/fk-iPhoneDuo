// SPDX-License-Identifier: GPL-3.0-or-later
package dev.idroid.panel;

import java.io.DataInputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;

/** Exercise the real writer and reconnect path against a local panel simulator. */
final class FoldProtocolTest {
    public static void main(String[] args) throws Exception {
        if (FoldGeometry.panelForMode(2364, 1672) != 1 || FoldGeometry.panelForMode(1672, 2364) != 1
                || FoldGeometry.panelForMode(1168, 1712) != 0 || FoldGeometry.panelForMode(1170, 2532) != -1)
            throw new AssertionError("display mode selection");
        try (ServerSocket server = new ServerSocket(0, 1, InetAddress.getLoopbackAddress())) {
            server.setSoTimeout(5000);
            PanelLink link = new PanelLink(new PanelLink.Listener() {
                public void onFold(int panel) {}
                public void onFrame(int w, int h, ByteBuffer data) {}
                public void onPower(boolean on) {}
                public void onRefreshRate(int hz) {}
                public void onConnection(boolean connected) {}
            }, server.getLocalPort());
            link.fold(0, 0);
            link.start();
            try {
                try (Socket first = server.accept()) {
                    packet(first, 0, 0);
                    link.fold(1, 179);
                    packet(first, 1, 179);
                }
                try (Socket second = server.accept()) {
                    packet(second, 1, 179);
                    link.fold(0, 15);
                    packet(second, 0, 15);
                }
            } finally { link.stop(); }
        }
        GpuWatch.Progress p = new GpuWatch.Progress(10);
        if (p.timedOut(0,10,true,0) || !p.timedOut(240000,10,true,0)) throw new AssertionError("first frame");
        if (p.timedOut(240001,11,true,0) || p.timedOut(900000,11,true,0)) throw new AssertionError("idle");
        if (p.timedOut(900001,11,true,1) || !p.timedOut(930001,11,true,1)) throw new AssertionError("stalled response");
        if (p.timedOut(930002,11,false,1) || p.timedOut(990003,11,true,1)) throw new AssertionError("hidden");
        java.nio.file.Path log = java.nio.file.Files.createTempFile("gpu-watch", ".log");
        try {
            GpuWatch.Tail tail = new GpuWatch.Tail(log.toFile());
            String refused = "a pipeline create (seqno 1, object 0x1a) was refused: reason\n";
            java.nio.file.Files.write(log, (refused + refused + "a pipeline create (").getBytes("UTF-8"));
            if (tail.rejected() || tail.rejected()) throw new AssertionError("duplicate/split refusal");
            java.nio.file.Files.write(log, "seqno 3, object 0x1b) was refused: reason\n".getBytes("UTF-8"),
                    java.nio.file.StandardOpenOption.APPEND);
            if (!tail.rejected()) throw new AssertionError("third refusal");
        } finally { java.nio.file.Files.delete(log); }
        long boot = GpuWatch.begin();
        GpuWatch.failed(boot);
        GpuWatch.failed(boot);
        if (GpuWatch.mode() != GpuWatch.Mode.MALI) throw new AssertionError("duplicate fault");
        GpuWatch.failed(GpuWatch.begin());
        if (GpuWatch.mode() != GpuWatch.Mode.CPU) throw new AssertionError("second-tier fault");
        GpuWatch.reset();
        if (GpuWatch.mode() != GpuWatch.Mode.FULL) throw new AssertionError("reset");
        long probe = GpuWatch.generation();
        String refusal = "the device is below the runtime's floor: it lacks ";
        String missing = "VkPhysicalDeviceFeatures.vertexPipelineStoresAndAtomics";
        GpuWatch.probeRefused(probe, refusal + "nullDescriptor); refused (rt-refused-no-device)");
        if (GpuWatch.mode() != GpuWatch.Mode.FULL) throw new AssertionError("recoverable L1");
        GpuWatch.probeRefused(probe, missing);
        if (GpuWatch.mode() != GpuWatch.Mode.FULL) throw new AssertionError("unrelated log");
        GpuWatch.reset();
        GpuWatch.probeRefused(probe, refusal + missing + "); refused (rt-refused-no-device)");
        if (GpuWatch.mode() != GpuWatch.Mode.FULL) throw new AssertionError("stale probe");
        for (String feature : new String[] {"shaderClipDistance", "shaderTessellationAndGeometryPointSize",
                "vertexPipelineStoresAndAtomics"}) {
            GpuWatch.probeRefused(GpuWatch.generation(), refusal + "VkPhysicalDeviceFeatures." + feature
                    + "); refused (rt-refused-no-device)");
            if (GpuWatch.mode() != GpuWatch.Mode.CPU) throw new AssertionError(feature);
            GpuWatch.reset();
        }
        System.out.println("Fold TCP transitions, reconnect replay and GPU fallback passed");
    }
    static void packet(Socket s, int panel, int angle) throws Exception {
        s.setSoTimeout(5000);
        byte[] wire = new byte[20];
        new DataInputStream(s.getInputStream()).readFully(wire);
        ByteBuffer expected = ByteBuffer.allocate(20).order(ByteOrder.LITTLE_ENDIAN);
        expected.putInt(0x4c464449).putInt(1).putInt(panel).putInt(angle).putInt(0);
        if (!Arrays.equals(wire, expected.array())) throw new AssertionError("wire packet");
    }
}
// No SurfaceFlinger on the development machine.
final class DisplayLink { static final boolean LOADED = false; static void fold(int panel) {} static long frames() { return 0; } }
