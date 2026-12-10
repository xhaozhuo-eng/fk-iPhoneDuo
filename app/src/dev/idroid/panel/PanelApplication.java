// SPDX-License-Identifier: GPL-3.0-or-later
package dev.idroid.panel;

import android.app.Application;
import android.content.Context;

public final class PanelApplication extends Application {
    @Override protected void attachBaseContext(Context context) {
        super.attachBaseContext(context);
        FirmwareDownload.configure(context);
    }
}
