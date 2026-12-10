// SPDX-License-Identifier: GPL-3.0-or-later
package dev.idroid.panel;

import android.content.Context;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.os.Build;

/** Values 0/1 select a panel manually. -1 follows the hinge. */
final class FoldController implements SensorEventListener {
    static int override = -1;
    private final SensorManager sensors;
    private final PanelLink link;
    private int lastAngle = -1;
    private boolean inner;

    FoldController(Context context, PanelLink link) {
        sensors = context.getSystemService(SensorManager.class);
        this.link = link;
    }

    void start() {
        if (override >= 0) link.fold(override, override == 0 ? 0 : 180);
        else if (Build.VERSION.SDK_INT >= 30 && sensors != null) {
            Sensor sensor = sensors.getDefaultSensor(Sensor.TYPE_HINGE_ANGLE);
            if (sensor != null) sensors.registerListener(this, sensor, SensorManager.SENSOR_DELAY_UI);
        }
    }
    void stop() { if (sensors != null) sensors.unregisterListener(this); }
    public void onAccuracyChanged(Sensor sensor, int accuracy) {}
    public void onSensorChanged(SensorEvent event) {
        float value = event.values[0];
        if (!Float.isFinite(value) || value < 0 || value > 180 || override >= 0) return;
        int angle = Math.round(value);
        if (angle == lastAngle) return;
        if (lastAngle < 0 || angle >= 30 || angle <= 15) inner = angle >= 30;
        lastAngle = angle;
        link.fold(inner ? 1 : 0, angle);
    }
}
