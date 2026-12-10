package dev.idroid.panel;

import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;

final class GuestRootTest {
    public static void main(String[] args) throws Exception {
        File files = new File(args[0]);
        String d27 = GuestRoot.LEGACY, v68 = "v68ap-19,4";
        for (String id : new String[]{d27, v68}) {
            Path root = GuestRoot.home(files, id).toPath().resolve("root");
            Files.createDirectories(root.resolve("sbin"));
            Files.createFile(root.resolve("sbin/launchd"));
            if (GuestRoot.installed(files, id, "24B156")) throw new AssertionError("launchd alone");
        }
        Path cache = files.toPath().resolve("root/private/preboot/Cryptexes/OS/System/Library/Caches/com.apple.dyld/dyld_shared_cache_arm64e");
        Files.createDirectories(cache.getParent());
        Files.createFile(cache);
        if (!GuestRoot.installed(files, d27, "24B156")) throw new AssertionError("legacy");
        Path marker = GuestRoot.home(files, v68).toPath().resolve("root/.idroid-profile");
        Files.writeString(marker, d27 + "\n24B156\n");
        if (GuestRoot.installed(files, v68, "24B91034")) throw new AssertionError("mixed root");
        Files.writeString(marker, v68 + "\n24B91034\n");
        if (!GuestRoot.installed(files, v68, "24B91034") || GuestRoot.installed(files, v68, "24B156"))
            throw new AssertionError("build identity");
    }
}
