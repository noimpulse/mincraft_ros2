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
    void lidar(JsonObject frame) {
        Vec3d start=base.add(vector(-.14,0,.84));
        Double[] scan=new Double[360];
        ByteBuffer points=ByteBuffer.allocate(9*360*12).order(ByteOrder.LITTLE_ENDIAN);
        for(int ring=-4;ring<=4;ring++) {
            double e=Math.toRadians(5*ring), z=Math.sin(e);
            for(int i=0;i<360;i++) {
                double a=Math.toRadians(i-180),x=Math.cos(e)*Math.cos(a),y=Math.cos(e)*Math.sin(a);
                Double d=range(start,vector(x,y,z),16);
                if(ring==0)scan[i]=d;
                if(d!=null)points.putFloat((float)(x*d)).putFloat((float)(y*d)).putFloat((float)(z*d));
            }
        }
        frame.add("scan",RosRobotMod.JSON.toJsonTree(scan));
        frame.addProperty("xyz",Base64.getEncoder().encodeToString(Arrays.copyOf(points.array(),points.position())));
    }

    /** Server-side pinhole RGB camera. Works without a player looking through the robot. */
    String image() {
        Vec3d eye=base.add(vector(.47,0,.64));
        byte[] rgb=new byte[WIDTH*HEIGHT*3];
        int i=0;
        for(int v=0;v<HEIGHT;v++)for(int u=0;u<WIDTH;u++) {
            Vec3d dir=vector(1,(63.5-u)/64,(35.5-v)/64).normalize();
            Vec3d end=eye.add(dir.multiply(20));
            var hit=cast(eye,end);
            boolean sky=hit.getType()==HitResult.Type.MISS;
            double distance=sky?20:eye.distanceTo(hit.getPos());
            int color=0x9bc7ed;
            double shade=1;
            var world=robot.getWorld();
            if(!sky) {
                var p=hit.getBlockPos();
                color=world.getBlockState(p).getMapColor(world,p).color;
                double light=world.getLightLevel(p.offset(hit.getSide()),world.getAmbientDarkness())/15.0;
                shade=(.15+.85*light)*switch(hit.getSide().getAxis()){case Y->1;case X->.83;case Z->.68;};
            }
            for(Box box:targets) {
                var point=box.raycast(eye,end);
                if(point.isPresent() && eye.distanceTo(point.get())<distance) {
                    distance=eye.distanceTo(point.get()); color=0xaf7351;shade=.9;
                }
            }
            double gain=shade*(1-.18*distance/20);
            for(int shift=16;shift>=0;shift-=8)
                rgb[i++]=(byte)Math.max(0,Math.min(255,Math.round(((color>>shift)&255)*gain+noise.nextGaussian()*1.5)));
        }
        return Base64.getEncoder().encodeToString(rgb);
    }
}
