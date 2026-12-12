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
    Course course;
    private long holdUntil;

    void halt(){
        drive.reset();
        vx=vy=vz=vertical=omega=ax=ay=az=pitch=roll=offset=pitchRate=rollRate=0;
        bumperUntil=0;
        bumper=false;
        setVelocity(Vec3d.ZERO);
        java.util.Arrays.fill(encoderVelocity,0);
        holdUntil=RosRobotMod.ticks+20;
        CameraLink.reset();
    }

    void startAt(double x,double y,double z){
        halt();
        refreshPositionAndAngles(x,y,z,-90,0);
        fallDistance=0;
    }
    private double pitch,roll,offset,pitchRate,rollRate;
    private static final TrackedData<Float> TILT=DataTracker.registerData(RobotEntity.class,TrackedDataHandlerRegistry.FLOAT);
    private static final TrackedData<Float> BANK=DataTracker.registerData(RobotEntity.class,TrackedDataHandlerRegistry.FLOAT);
    private static final TrackedData<Float> LIFT=DataTracker.registerData(RobotEntity.class,TrackedDataHandlerRegistry.FLOAT);
    float tilt(){return dataTracker.get(TILT);}
    float bank(){return dataTracker.get(BANK);}
    float lift(){return dataTracker.get(LIFT);}
    private boolean bumper;
    private long bumperUntil;
    private final long[] encoderTicks=new long[4];
    private final double[] encoderVelocity=new double[4];
    public static final int ENCODER_CPR=Drive.ENCODER_CPR;

    public RobotEntity(EntityType<? extends RobotEntity> type, World world) { super(type, world); }
    @Override protected void initDataTracker() { for (var p : PHASE) dataTracker.startTracking(p, 0f); dataTracker.startTracking(LIGHTS,false);
        dataTracker.startTracking(TILT,0f);dataTracker.startTracking(BANK,0f);dataTracker.startTracking(LIFT,0f); }
    public boolean headlights() { return dataTracker.get(LIGHTS); }
    @Override protected float getEyeHeight(EntityPose pose, EntityDimensions dimensions) { return .78f; }
    @Override public float getStepHeight() { return .12f; }
    public float phase(int wheel) { return dataTracker.get(PHASE.get(wheel)); }
    public double heading() { return Math.toRadians(-getYaw() - 90); }
    @Override public boolean isCollidable() { return true; }
    @Override protected void readCustomDataFromNbt(NbtCompound nbt) {
        for (int i=0; i<4; i++) position[i] = nbt.getDouble("wheel" + i);
        course=Course.load(nbt); drive.reset(); vertical = 0;
        for(int i=0;i<4;i++) encoderTicks[i]=Math.round(position[i]*ENCODER_CPR/(2*Math.PI));
    }
    @Override protected void writeCustomDataToNbt(NbtCompound nbt) {
        for (int i=0; i<4; i++) nbt.putDouble("wheel" + i, position[i]);
        if(course!=null)course.save(nbt);
    }
    @Override public void tick() {
        super.tick();
        if (getWorld().isClient) return;
        BridgeServer.Command c = RosRobotMod.bridge == null ? null : RosRobotMod.bridge.command;
        boolean valid = c != null && getUuid().equals(RosRobotMod.active) && c.robot().equals(getUuid())
            && System.nanoTime() - c.received() < 500_000_000L;
        dataTracker.set(LIGHTS,valid && c.headlights());
        boolean[] contacts=new boolean[4];
        Surface[] surfaces=new Surface[4];
        double[] heights={Double.NaN,Double.NaN,Double.NaN,Double.NaN};
        boolean ramp=false;
        for(BlockPos b:BlockPos.iterate(getBlockPos().add(-1,-1,-1),getBlockPos().add(1,0,1)))
            if(getWorld().getBlockState(b).isOf(RosRobotMod.RAMP)){ramp=true;break;}
        double sum=0;int supported=0;
        for(int i=0;i<4;i++) {
            double x=(i<2?1:-1)*DriveDynamics.WHEELBASE/2, left=(i%2==0?1:-1)*Drive.TRACK/2;
            Vec3d p=getPos().add(Math.cos(heading())*x-Math.sin(heading())*left,.12,
                -Math.sin(heading())*x-Math.cos(heading())*left);
            var h=getWorld().raycast(new RaycastContext(p,p.add(0,ramp?-.58:-.35,0),RaycastContext.ShapeType.COLLIDER,RaycastContext.FluidHandling.NONE,this));
            contacts[i]=h.getType()!=HitResult.Type.MISS;
            surfaces[i]=Surface.FIRM;
            if(contacts[i]) {
                var block=getWorld().getBlockState(h.getBlockPos());
                surfaces[i]=Terrain.surface(block);
                boolean wet=!block.getFluidState().isEmpty()
                    || (getWorld().isRaining() && getWorld().isSkyVisible(h.getBlockPos().up()));
                if(wet) surfaces[i]=surfaces[i].wet();
                heights[i]=h.getPos().y;sum+=heights[i];supported++;
            }
        }
        double oldPitch=pitch,oldRoll=roll;
        pitch=terrainSlope(heights[0],heights[1],heights[2],heights[3],DriveDynamics.WHEELBASE);
        roll=terrainSlope(heights[0],heights[2],heights[1],heights[3],Drive.TRACK);
        offset=ramp && supported>0?Math.max(-.32,Math.min(0,sum/supported-getY())):0;
        pitchRate=(pitch-oldPitch)/Drive.DT;rollRate=(roll-oldRoll)/Drive.DT;
        dataTracker.set(TILT,(float)pitch);dataTracker.set(BANK,(float)roll);dataTracker.set(LIFT,(float)offset);
        boolean enabled=valid && RosRobotMod.ticks>=holdUntil && (course==null || !course.finished());
        drive.step(enabled?c.wheels():new double[4],contacts,surfaces,pitch,roll);
        for(int i=0;i<4;i++) {
            long count=Math.round(position[i]*ENCODER_CPR/(2*Math.PI));
            encoderVelocity[i]=(count-encoderTicks[i])*(2*Math.PI/ENCODER_CPR)/Drive.DT;
            encoderTicks[i]=count;
        }
        for(int i=0;i<4;i++) dataTracker.set(PHASE.get(i),(float)(position[i]%(2*Math.PI)));
        boolean ground = isOnGround();
        double turn = drive.angular;
        double theta = heading() + turn * Drive.DT / 2;
        double forward = drive.forward*Math.cos(pitch);
        double oldX = getX(), oldY = getY(), oldZ = getZ();
        // Vertical is m/s; drag and gravity are integrated in seconds, not blocks/tick.
        vertical=ground?(ramp?-1.5:-.1):vertical+(-9.81-.147*vertical*Math.abs(vertical)/DriveDynamics.MASS)*Drive.DT;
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
            bumperUntil=RosRobotMod.ticks+5;
            drive.collide(nx*cs+ny*sn,-nx*sn+ny*cs);
        }
        if(course!=null)course.update(this);
        bumper=RosRobotMod.ticks<bumperUntil;
        if(headlights() && RosRobotMod.ticks%2==0 && getWorld() instanceof net.minecraft.server.world.ServerWorld sw) {
            for(BlockPos p:lightPositions()) {
                var state=sw.getBlockState(p);
                if(state.isAir() || state.isOf(RosRobotMod.LIGHT)) {
                    sw.setBlockState(p,RosRobotMod.LIGHT.getDefaultState()); sw.scheduleBlockTick(p,RosRobotMod.LIGHT,5);
                }
            }
        }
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
        return ray(angle,max,List.of());
    }
    private Double ray(double angle, double max, List<Box> targets) {
        Vec3d start=getPos().add(0,0.65,0);
        Vec3d end=start.add(Math.cos(angle)*max,0,-Math.sin(angle)*max);
        var hit=getWorld().raycast(new RaycastContext(start,end,RaycastContext.ShapeType.COLLIDER,
            RaycastContext.FluidHandling.NONE,this));
        Double nearest=hit.getType()==HitResult.Type.MISS?null:Math.min(max,start.distanceTo(hit.getPos()));
        return Lidar.nearest(start,end,nearest,targets);
    }
    public java.util.Set<BlockPos> lightPositions() {
        java.util.Set<BlockPos> out=new java.util.HashSet<>();
        Double obstacle=ray(heading(),6);
        double limit=obstacle==null?6:obstacle;
        for(double d=1;d<limit;d+=1.5) out.add(BlockPos.ofFloored(getX()+Math.cos(heading())*d,getY()+.6,getZ()-Math.sin(heading())*d));
        return out;
    }
    public JsonObject snapshot() {
        JsonObject j=new JsonObject();
        j.addProperty("v",1); j.addProperty("type","telemetry"); j.addProperty("robot",getUuidAsString());
        j.addProperty("tick",RosRobotMod.ticks); j.addProperty("time",RosRobotMod.ticks*Drive.DT);
        j.addProperty("dimension",getWorld().getRegistryKey().getValue().toString());
        double cp=Math.cos(pitch),sp=Math.sin(pitch),cr=Math.cos(roll),sr=Math.sin(roll);
        double normal=-sp*ax+cp*az;
        j.add("accel",RosRobotMod.JSON.toJsonTree(new double[]{cp*ax+sp*az,cr*ay+sr*normal,-sr*ay+cr*normal}));
        j.addProperty("course_type",course==null?"free":course.type());
        j.addProperty("course_level",course==null?0:course.level());
        j.addProperty("course_attempt",course==null?0:course.attempt());
        j.addProperty("course_complete",course!=null && course.finished());
        double[] encoded=new double[4];
        for(int i=0;i<4;i++) encoded[i]=encoderTicks[i]*(2*Math.PI/ENCODER_CPR);
        j.add("wheel_position",RosRobotMod.JSON.toJsonTree(encoded));
        j.add("wheel_velocity",RosRobotMod.JSON.toJsonTree(encoderVelocity));
        j.add("encoder_ticks",RosRobotMod.JSON.toJsonTree(encoderTicks));
        j.addProperty("encoder_cpr",ENCODER_CPR);
        // ROS positive pitch points down. Compose yaw, negative terrain pitch, then roll.
        double a=Math.cos(heading()/2),b=Math.sin(heading()/2),c=Math.cos(pitch/2),d=-Math.sin(pitch/2);
        double e=Math.cos(roll/2),f=Math.sin(roll/2);
        j.add("orientation",RosRobotMod.JSON.toJsonTree(new double[]{a*c*f-b*d*e,a*d*e+b*c*f,b*c*e-a*d*f,a*c*e+b*d*f}));
        j.add("angular_velocity",RosRobotMod.JSON.toJsonTree(new double[]{rollRate+omega*sp,-pitchRate*cr+omega*sr*cp,pitchRate*sr+omega*cr*cp}));
        List<Box> targets=getWorld().getOtherEntities(this,getBoundingBox().expand(21),
            target->(target instanceof LivingEntity || target instanceof RobotEntity) && target.isAlive() && !target.isSpectator())
            .stream().map(Entity::getBoundingBox).toList();
        Perception sensors=new Perception(this,targets,pitch,roll,offset);
        sensors.lidar(j);
        Double front=sensors.front();
        j.add("front_range",front==null ? JsonNull.INSTANCE : new JsonPrimitive(front));
        j.addProperty("bumper",bumper);
        j.addProperty("headlights",headlights());
        j.addProperty("mod_version",RosRobotMod.VERSION);
        j.addProperty("protocol_features","lights,motor_servo,bumper_latch,line_darkness,lidar_entities,encoder_ticks,force_dynamics,xyz,rgb,course");
        Integer darkness=sensors.darkness();
        j.add("line_darkness",darkness==null?JsonNull.INSTANCE:new JsonPrimitive(darkness));
        if(RosRobotMod.bridge.cameraRequested())CameraLink.expose(this,j,sensors);
        return j;
    }
}
