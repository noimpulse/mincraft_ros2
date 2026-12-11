package dev.rosrobot;

import java.util.List;
import net.minecraft.util.math.Box;
import net.minecraft.util.math.Vec3d;

/** Nearest return only: living hitboxes never appear through nearer world geometry. */
public final class Lidar {
    static final int COLUMNS = 360, BEAMS = 8192;
    static final Vec3d[] HORIZONTAL = new Vec3d[COLUMNS];
    static final Vec3d[] VOLUME = new Vec3d[BEAMS];
    static {
        for (int i = 0; i < COLUMNS; i++) {
            double angle = 2 * Math.PI * i / COLUMNS - Math.PI;
            HORIZONTAL[i] = new Vec3d(Math.cos(angle), Math.sin(angle), 0);
        }
        // Spherical Fibonacci sampling: equal solid angle per ray in the vertical field of view.
        double low = Math.sin(Math.toRadians(-45)), high = Math.sin(Math.toRadians(35));
        double goldenAngle = Math.PI * (3 - Math.sqrt(5));
        for (int i = 0; i < BEAMS; i++) {
            double z = low + (high - low) * (i + .5) / BEAMS;
            double horizontal = Math.sqrt(1 - z*z), angle = goldenAngle * i;
            VOLUME[i] = new Vec3d(horizontal * Math.cos(angle), horizontal * Math.sin(angle), z);
        }
    }
    private Lidar() {}
    public static Double nearest(Vec3d start, Vec3d end, Double wall, List<Box> targets) {
        Double nearest=wall;
        for(Box box:targets) {
            var point=box.raycast(start,end);
            if(box.contains(start)) nearest=.05;
            else if(point.isPresent()) {
                double distance=Math.max(.05,start.distanceTo(point.get()));
                if(nearest==null || distance<nearest) nearest=distance;
            }
        }
        return nearest;
    }
}
