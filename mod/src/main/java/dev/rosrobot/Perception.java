package dev.rosrobot;

import com.google.gson.JsonObject;
import java.nio.*;
import java.util.*;
import net.minecraft.util.hit.*;
import net.minecraft.util.math.*;
import net.minecraft.world.RaycastContext;

/** One exposure uses one pose. ROS axes are forward, left, up. Minecraft axes are east, up, south. */
final class Perception {
    static final int WIDTH=128, HEIGHT=72;
    private final RobotEntity robot;
    private final List<Box> targets;
    private final Vec3d forward,left,up,base;
    private final Random noise;

    Perception(RobotEntity robot,List<Box> targets,double pitch,double roll,double offset) {
        this.robot=robot;
        this.targets=targets;
        noise=new Random(robot.getUuid().getLeastSignificantBits() ^ RosRobotMod.ticks);
        double h=robot.heading(), c=Math.cos(h),s=Math.sin(h);
        forward=new Vec3d(c*Math.cos(pitch),Math.sin(pitch),-s*Math.cos(pitch));
        Vec3d flatLeft=new Vec3d(-s,0,-c);
        left=flatLeft.multiply(Math.cos(roll)).add(forward.crossProduct(flatLeft).multiply(Math.sin(roll)));
        up=forward.crossProduct(left);
        base=robot.getPos().add(0,offset,0);
    }
    private Vec3d vector(double x,double y,double z) {
        return forward.multiply(x).add(left.multiply(y)).add(up.multiply(z));
    }
    private BlockHitResult cast(Vec3d start,Vec3d end) {
        return robot.getWorld().raycast(new RaycastContext(start,end,RaycastContext.ShapeType.COLLIDER,
            RaycastContext.FluidHandling.NONE,robot));
    }
    Double range(Vec3d origin,Vec3d direction,double max) {
        Vec3d end=origin.add(direction.multiply(max));
        var hit=cast(origin,end);
        Double wall=hit.getType()==HitResult.Type.MISS?null:origin.distanceTo(hit.getPos());
        Double d=Lidar.nearest(origin,end,wall,targets);
        return d==null?null:Math.max(.05,Math.min(max,d+.01*noise.nextGaussian()));
    }
    Double front(){return range(base.add(vector(.66,0,.40)),forward,4);}
    Integer darkness() {
        Vec3d origin=base.add(vector(.30,0,.15));
        var hit=cast(origin,origin.subtract(up.multiply(.8)));
        if(hit.getType()==HitResult.Type.MISS)return null;
        var world=robot.getWorld();
        int raw=Reflectance.darkness(world.getBlockState(hit.getBlockPos()).getMapColor(world,hit.getBlockPos()).color);
        return Math.max(0,Math.min(4095,raw+(int)Math.round(4*noise.nextGaussian())));
    }
}
