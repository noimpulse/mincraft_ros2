package dev.rosrobot;

import com.google.gson.*;
import net.minecraft.entity.*;
import net.minecraft.entity.data.*;
import net.minecraft.nbt.NbtCompound;
import net.minecraft.util.hit.HitResult;
import net.minecraft.util.math.*;
import net.minecraft.world.*;
import java.util.List;

public final class RobotEntity extends Entity {
    private static final TrackedData<Float> FL = DataTracker.registerData(RobotEntity.class, TrackedDataHandlerRegistry.FLOAT);
    private static final TrackedData<Float> FR = DataTracker.registerData(RobotEntity.class, TrackedDataHandlerRegistry.FLOAT);
    private static final TrackedData<Float> RL = DataTracker.registerData(RobotEntity.class, TrackedDataHandlerRegistry.FLOAT);
    private static final TrackedData<Float> RR = DataTracker.registerData(RobotEntity.class, TrackedDataHandlerRegistry.FLOAT);
    private static final java.util.List<TrackedData<Float>> PHASE = java.util.List.of(FL, FR, RL, RR);
    private static final TrackedData<Boolean> LIGHTS = DataTracker.registerData(RobotEntity.class, TrackedDataHandlerRegistry.BOOLEAN);
    private final DriveDynamics drive = new DriveDynamics();
    private final double[] position = drive.position;
    private double vx, vy, vz, omega, ax, ay, az, vertical;
    private boolean bumper;
    private long bumperUntil;
    private final long[] encoderTicks=new long[4];
    private final double[] encoderVelocity=new double[4];
    public static final int ENCODER_CPR=Drive.ENCODER_CPR;

    public RobotEntity(EntityType<? extends RobotEntity> type, World world) { super(type, world); }
    @Override protected void initDataTracker() { for (var p : PHASE) dataTracker.startTracking(p, 0f); dataTracker.startTracking(LIGHTS,false); }
    public boolean headlights() { return dataTracker.get(LIGHTS); }
    @Override protected float getEyeHeight(EntityPose pose, EntityDimensions dimensions) { return .74f; }
    @Override public float getStepHeight() { return .12f; }
    public float phase(int wheel) { return dataTracker.get(PHASE.get(wheel)); }
    public double heading() { return Math.toRadians(-getYaw() - 90); }
    @Override public boolean isCollidable() { return true; }
    @Override protected void readCustomDataFromNbt(NbtCompound nbt) {
        for (int i=0; i<4; i++) position[i] = nbt.getDouble("wheel" + i);
        drive.reset(); vertical = 0;
        for(int i=0;i<4;i++) encoderTicks[i]=Math.round(position[i]*ENCODER_CPR/(2*Math.PI));
    }
    @Override protected void writeCustomDataToNbt(NbtCompound nbt) {
        for (int i=0; i<4; i++) nbt.putDouble("wheel" + i, position[i]);
    }
    @Override public void tick() {
        super.tick();
        if (getWorld().isClient) return;
        boolean[] contacts=new boolean[4];
        Surface[] surfaces=new Surface[4];
        double[] heights={Double.NaN,Double.NaN,Double.NaN,Double.NaN};
        for(int i=0;i<4;i++) {
            double x=i<2?.36:-.36, left=i%2==0?.42:-.42;
            Vec3d p=getPos().add(Math.cos(heading())*x-Math.sin(heading())*left,.12,
                -Math.sin(heading())*x-Math.cos(heading())*left);
            var h=getWorld().raycast(new RaycastContext(p,p.add(0,-.35,0),RaycastContext.ShapeType.COLLIDER,RaycastContext.FluidHandling.NONE,this));
            contacts[i]=h.getType()!=HitResult.Type.MISS;
            surfaces[i]=Surface.FIRM;
            if(contacts[i]) {
                var block=getWorld().getBlockState(h.getBlockPos());
                surfaces[i]=Terrain.surface(block);
                boolean wet=!block.getFluidState().isEmpty()
                    || (getWorld().isRaining() && getWorld().isSkyVisible(h.getBlockPos().up()));
                if(wet) surfaces[i]=surfaces[i].wet();
                heights[i]=h.getPos().y;
            }
        }
        double pitch=terrainSlope(heights[0],heights[1],heights[2],heights[3],DriveDynamics.WHEELBASE);
        double roll=terrainSlope(heights[0],heights[2],heights[1],heights[3],Drive.TRACK);
        drive.step(new double[4],contacts,surfaces,pitch,roll);
        for(int i=0;i<4;i++) {
            long count=Math.round(position[i]*ENCODER_CPR/(2*Math.PI));
            encoderVelocity[i]=(count-encoderTicks[i])*(2*Math.PI/ENCODER_CPR)/Drive.DT;
            encoderTicks[i]=count;
        }
        for(int i=0;i<4;i++) dataTracker.set(PHASE.get(i),(float)(position[i]%(2*Math.PI)));
        boolean ground = isOnGround();
        double turn = drive.angular;
        double theta = heading() + turn * Drive.DT / 2;
        double forward = drive.forward;
        double oldX = getX(), oldY = getY(), oldZ = getZ();
        // Vertical is m/s; drag and gravity are integrated in seconds, not blocks/tick.
        vertical=ground?-.1:vertical+(-9.81-.147*vertical*Math.abs(vertical)/DriveDynamics.MASS)*Drive.DT;
        move(MovementType.SELF,new Vec3d((Math.cos(theta)*forward-Math.sin(theta)*drive.lateral)*Drive.DT,
            vertical*Drive.DT,(-Math.sin(theta)*forward-Math.cos(theta)*drive.lateral)*Drive.DT));
        if (isOnGround() || verticalCollision) vertical = 0;
        setYaw(getYaw() - (float)Math.toDegrees(turn * Drive.DT));
        double nx=(getX()-oldX)/Drive.DT, ny=-(getZ()-oldZ)/Drive.DT, nz=(getY()-oldY)/Drive.DT;
        double cs=Math.cos(heading()), sn=Math.sin(heading());
        ax=((nx-vx)*cs+(ny-vy)*sn)/Drive.DT;
        ay=(-(nx-vx)*sn+(ny-vy)*cs)/Drive.DT;
        az=(nz-vz)/Drive.DT + 9.81;
        vx=nx; vy=ny; vz=nz; omega=turn;
        if(horizontalCollision) {
            bumperUntil=age+5;
            drive.collide(nx*cs+ny*sn,-nx*sn+ny*cs);
        }
        bumper=age<bumperUntil;
    }
    private static double terrainSlope(double a,double b,double c,double d,double span) {
        double first=meanHeight(a,b),second=meanHeight(c,d);
        if(!Double.isFinite(first) || !Double.isFinite(second)) return 0;
        return Math.max(-.45,Math.min(.45,Math.atan2(first-second,span)));
    }
    private static double meanHeight(double a,double b) {
        return Double.isNaN(a)?b:Double.isNaN(b)?a:(a+b)/2;
    }
    private Double ray(double angle, double max) {
        Vec3d start=getPos().add(0,0.65,0);
        Vec3d end=start.add(Math.cos(angle)*max,0,-Math.sin(angle)*max);
        var hit=getWorld().raycast(new RaycastContext(start,end,RaycastContext.ShapeType.COLLIDER,
            RaycastContext.FluidHandling.NONE,this));
        Double nearest=hit.getType()==HitResult.Type.MISS?null:Math.min(max,start.distanceTo(hit.getPos()));
        return nearest;
    }
    public java.util.Set<BlockPos> lightPositions() {
        java.util.Set<BlockPos> out=new java.util.HashSet<>();
        Double obstacle=ray(heading(),6);
        double limit=obstacle==null?6:obstacle;
        for(double d=1;d<limit;d+=1.5) out.add(BlockPos.ofFloored(getX()+Math.cos(heading())*d,getY()+.6,getZ()-Math.sin(heading())*d));
        return out;
    }
}
