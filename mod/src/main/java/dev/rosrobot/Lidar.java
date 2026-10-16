package dev.rosrobot;

import java.util.List;
import net.minecraft.util.math.Box;
import net.minecraft.util.math.Vec3d;

/** Nearest return only: living hitboxes never appear through nearer world geometry. */
public final class Lidar {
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
