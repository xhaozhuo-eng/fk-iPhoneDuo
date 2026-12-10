// SPDX-License-Identifier: GPL-3.0-or-later
package dev.idroid.panel;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.util.ArrayList;
import java.util.List;

final class DebugArgs {
    static List<String> read(File files, File home) throws IOException {
        File input = new File(home, "ikernel.args");
        List<String> args = new ArrayList<>();
        if (!Files.exists(input.toPath(), LinkOption.NOFOLLOW_LINKS)) return args;
        if (!input.getCanonicalFile().toPath().startsWith(files.getCanonicalFile().toPath())
                || !Files.isRegularFile(input.toPath(), LinkOption.NOFOLLOW_LINKS))
            throw new IOException("invalid ikernel.args location");
        try (java.io.BufferedReader reader = new java.io.BufferedReader(new java.io.InputStreamReader(
                Files.newInputStream(input.toPath(), LinkOption.NOFOLLOW_LINKS), java.nio.charset.StandardCharsets.UTF_8))) {
            for (String line; (line = reader.readLine()) != null; ) {
                if (!line.trim().isEmpty()) args.add(line.trim());
            }
        }
        for (int i = 0; i < args.size(); i += 2) {
            String flag = args.get(i);
            if (i + 1 >= args.size()) throw new IOException("missing argument for " + flag);
            switch (flag) {
                case "--scratch": case "--gpu-record":
                    File path = new File(args.get(i + 1));
                    if (!path.isAbsolute()) path = new File(home, path.getPath());
                    path = path.getCanonicalFile();
                    if (!path.toPath().startsWith(home.getCanonicalFile().toPath())
                            || !(flag.equals("--scratch") ? path.isDirectory() : path.isFile()))
                        throw new IOException("invalid private path for " + flag);
                    args.set(i + 1, path.getPath());
                    break;
                case "--log": case "--only": case "--guest-env": case "-e": case "--refresh":
                case "--probe": case "--probe-after": case "--poke": case "--pid": case "--panel-port":
                case "--gpu-not": break;
                default: throw new IOException("unsupported debug option " + flag);
            }
        }
        return args;
    }
}
