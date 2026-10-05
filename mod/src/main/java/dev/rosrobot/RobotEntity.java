package dev.rosrobot;

import net.minecraft.entity.*;
import net.minecraft.entity.data.*;
import net.minecraft.nbt.NbtCompound;
import net.minecraft.world.World;

public final class RobotEntity extends Entity {
    private static final TrackedData<Float> FL = DataTracker.registerData(RobotEntity.class, TrackedDataHandlerRegistry.FLOAT);
    private static final TrackedData<Float> FR = DataTracker.registerData(RobotEntity.class, TrackedDataHandlerRegistry.FLOAT);
    private static final TrackedData<Float> RL = DataTracker.registerData(RobotEntity.class, TrackedDataHandlerRegistry.FLOAT);
    private static final TrackedData<Float> RR = DataTracker.registerData(RobotEntity.class, TrackedDataHandlerRegistry.FLOAT);
    private static final java.util.List<TrackedData<Float>> PHASE = java.util.List.of(FL, FR, RL, RR);
    public RobotEntity(EntityType<? extends RobotEntity> type, World world) { super(type, world); }
    @Override protected void initDataTracker() { for (var p : PHASE) dataTracker.startTracking(p, 0f); }
    public float phase(int wheel) { return dataTracker.get(PHASE.get(wheel)); }
    @Override protected void readCustomDataFromNbt(NbtCompound nbt) {}
    @Override protected void writeCustomDataToNbt(NbtCompound nbt) {}
}
