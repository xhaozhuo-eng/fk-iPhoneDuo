// SPDX-License-Identifier: GPL-3.0-or-later
package dev.idroid.panel;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

final class GuestRoot {
    static final String LEGACY = "d27ap-14,7";

    static File home(File files, String id) {
        return LEGACY.equals(id) ? files : new File(new File(files, "guests"), id);
    }

    static boolean installed(File files, String id, String build) {
        File root = new File(home(files, id), "root");
        if (!new File(root, "sbin/launchd").isFile()) return false;
        File marker = new File(root, ".idroid-profile");
        if (marker.exists()) {
            try {
                return (id + "\n" + build + "\n").equals(
                        new String(Files.readAllBytes(marker.toPath()), StandardCharsets.UTF_8));
            } catch (IOException e) {
                return false;
            }
        }
        // Older D27 installations have no identity marker. Match their actual cache family.
        String cache = "System/Library/Caches/com.apple.dyld/dyld_shared_cache_arm64e";
        return LEGACY.equals(id) && "24B156".equals(build)
                && (new File(root, "private/preboot/Cryptexes/OS/" + cache).isFile()
                || new File(root, "System/Cryptexes/OS/" + cache).isFile());
    }
}
