// SPDX-License-Identifier: GPL-3.0-or-later
package dev.idroid.panel;

import android.content.Context;

import java.io.ByteArrayOutputStream;
import java.io.FileNotFoundException;
import org.json.JSONObject;
import java.io.InputStream;

final class DeviceProfile {
    final String id, product, deviceName, version, build, ipswUrl;
    final String[] members;
    final long[] sizes;
    final long archiveSize;
    final int width, height;

    private DeviceProfile(JSONObject root) throws Exception {
        JSONObject identity = root.getJSONObject("identity");
        JSONObject fw = root.getJSONObject("firmware");
        JSONObject m = fw.getJSONObject("members");
        JSONObject display = root.getJSONObject("display");
        JSONObject mode = display.optJSONObject("initialMode");
        id = root.getString("id"); product = identity.getString("product");
        deviceName = identity.optString("deviceName", product);
        version = fw.optString("productVersion", ""); build = fw.getString("build");
        ipswUrl = fw.optString("ipswUrl", ""); archiveSize = fw.optLong("archiveSizeBytes", 0);
        String[] keys = {"deviceTree", "cryptex", "system"};
        members = new String[keys.length]; sizes = new long[keys.length];

        for (int i = 0; i < keys.length; i++) {
            JSONObject item = m.getJSONObject(keys[i]);
            members[i] = item.getString("path"); sizes[i] = item.getLong("sizeBytes");
        }
        width = mode == null ? 0 : mode.optInt("widthPx");
        height = mode == null ? 0 : mode.optInt("heightPx");
    }

    private static String asset(Context c, String name) throws java.io.IOException {
        try (InputStream in = c.getAssets().open(name);
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buf = new byte[4096];
            for (int n; (n = in.read(buf)) != -1;) out.write(buf, 0, n);
            return out.toString("UTF-8");
        }
    }

    static DeviceProfile load(Context c) {
        try {
            String id;
            try { id = asset(c, "profiles/active.txt").trim(); }
            catch (FileNotFoundException e) { id = "d27ap-14,7"; }
            if (!id.matches("[a-z0-9,-]+")) throw new IllegalArgumentException("Invalid profile ID");
            DeviceProfile p = new DeviceProfile(new JSONObject(asset(c, "profiles/" + id + ".json")));
            if (!id.equals(p.id) || p.width <= 0 || p.height <= 0)
                throw new IllegalStateException("Incomplete display profile: " + id);
            return p;
        } catch (Exception e) { throw new IllegalStateException("Cannot load device profile", e); }
    }
}
