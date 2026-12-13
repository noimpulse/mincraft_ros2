package dev.rosrobot;

import java.util.HashSet;
import java.util.List;
import java.util.Set;
import net.minecraft.util.math.Box;
import net.minecraft.util.math.Vec3d;

/** Exercise the production ray directions and hit selection against a vertical wall. */
public final class LidarCoverageChecks {
    public static void main(String[] args) {
        int[] azimuthBins = new int[360];
        Set<Integer> wallHeightsCm = new HashSet<>();
        Box wall = new Box(4, -6, -.15, 4.1, 5, .15);
        int hits = 0;
        for (Vec3d ray : Lidar.VOLUME) {
            double elevation = Math.toDegrees(Math.asin(ray.z));
            if (Math.abs(ray.length() - 1) > 1e-10 || elevation < -45 || elevation > 35)
                throw new AssertionError("Invalid ray");
            int azimuth = Math.floorMod((int)Math.floor(Math.toDegrees(Math.atan2(ray.y,ray.x))),360);
            azimuthBins[azimuth]++;
            Vec3d worldRay = new Vec3d(ray.x, ray.z, -ray.y);
            Double d = Lidar.nearest(Vec3d.ZERO,worldRay.multiply(16),null,List.of(wall));
            if (d != null) {
                hits++;
                if (Math.abs(worldRay.x*d-4) > 1e-8) throw new AssertionError("Incorrect wall depth");
                wallHeightsCm.add((int)Math.round(worldRay.y*d*100));
            }
        }
        for (int beams : azimuthBins) if (beams < 16) throw new AssertionError("Uncovered azimuth");
        if (wallHeightsCm.size() < 60) throw new AssertionError("Sparse vertical sampling");
        if (Lidar.HORIZONTAL.length != 360 || Lidar.VOLUME.length != 8192) throw new AssertionError("Beam count");
        for (int i=0; i<360; i++) {
            double a = Math.toRadians(i-180);
            Vec3d expected = new Vec3d(Math.cos(a),Math.sin(a),0);
            if (expected.squaredDistanceTo(Lidar.HORIZONTAL[i]) > 1e-16)
                throw new AssertionError("Horizontal scan indexing");
        }
        System.out.printf("%d returns on a 30 cm wide wall at 4 m: %d distinct cm heights%n",
                          hits, wallHeightsCm.size());
    }
}
