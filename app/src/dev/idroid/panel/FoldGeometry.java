// SPDX-License-Identifier: GPL-3.0-or-later
package dev.idroid.panel;

final class FoldGeometry {
    static int panelForMode(int width, int height) {
        int shortSide = Math.min(width, height), longSide = Math.max(width, height);
        if (shortSide == 1672 && longSide == 2364) return 1;
        if (shortSide == 1168 && longSide == 1712) return 0;
        return -1;
    }
}
