package dev.rosrobot;

import net.minecraft.entity.*;
import net.minecraft.entity.data.*;
import net.minecraft.nbt.NbtCompound;
import net.minecraft.util.math.*;
import net.minecraft.world.World;

public final class RobotEntity extends Entity {
    private static final TrackedData<Float> FL = DataTracker.registerData(RobotEntity.class, TrackedDataHandlerRegistry.FLOAT);
    private static final TrackedData<Float> FR = DataTracker.registerData(RobotEntity.class, TrackedDataHandlerRegistry.FLOAT);
    private static final TrackedData<Float> RL = DataTracker.registerData(RobotEntity.class, TrackedDataHandlerRegistry.FLOAT);
    private static final TrackedData<Float> RR = DataTracker.registerData(RobotEntity.class, TrackedDataHandlerRegistry.FLOAT);
    private static final java.util.List<TrackedData<Float>> PHASE = java.util.List.of(FL, FR, RL, RR);
    private static final TrackedData<Boolean> LIGHTS = DataTracker.registerData(RobotEntity.class, TrackedDataHandlerRegistry.BOOLEAN);
    public RobotEntity(EntityType<? extends RobotEntity> type, World world) { super(type, world); }
    @Override protected void initDataTracker() { for (var p : PHASE) dataTracker.startTracking(p, 0f); dataTracker.startTracking(LIGHTS,false); }
    public boolean headlights() { return dataTracker.get(LIGHTS); }
    @Override protected float getEyeHeight(EntityPose pose, EntityDimensions dimensions) { return .74f; }
    public float phase(int wheel) { return dataTracker.get(PHASE.get(wheel)); }
    @Override protected void readCustomDataFromNbt(NbtCompound nbt) {}
    @Override protected void writeCustomDataToNbt(NbtCompound nbt) {}
    public double heading() { return Math.toRadians(-getYaw() - 90); }
    public java.util.Set<BlockPos> lightPositions() {
        java.util.Set<BlockPos> out=new java.util.HashSet<>();
        for(double d=1;d<6;d+=1.5) out.add(BlockPos.ofFloored(getX()+Math.cos(heading())*d,getY()+.6,getZ()-Math.sin(heading())*d));
        return out;
    }
}
