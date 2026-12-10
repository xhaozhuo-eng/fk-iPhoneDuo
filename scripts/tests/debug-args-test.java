package dev.idroid.panel;
import java.io.*;
import java.nio.file.*;
import java.util.*;
final class DebugArgsTest {
    public static void main(String[] args) throws IOException {
        Path base = Files.createTempDirectory("debug-test"), home = Files.createDirectory(base.resolve("files"));
        Path config = home.resolve("ikernel.args");
        Files.write(config, Arrays.asList("--scratch",".","--log","frames"));
        if (!DebugArgs.read(home.toFile(),home.toFile()).get(1).equals(home.toFile().getCanonicalPath()))
            throw new AssertionError();
        for (List<String> invalid : Arrays.asList(Arrays.asList("--scratch",".."), Arrays.asList("--root",".."),
                Arrays.asList("--scratch"))) {
            Files.write(config,invalid);
            reject(home);
        }
        Files.delete(config);
        Files.write(base.resolve("external"), Arrays.asList("--log","frames"));
        Files.createSymbolicLink(config,base.resolve("external"));
        reject(home);
        Files.delete(config); Files.delete(home); Files.delete(base.resolve("external")); Files.delete(base);
    }
    static void reject(Path home) {
        try { DebugArgs.read(home.toFile(),home.toFile()); throw new AssertionError(); }
        catch (IOException expected) {}
    }
}
