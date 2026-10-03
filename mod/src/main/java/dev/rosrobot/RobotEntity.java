package dev.rosrobot;

import net.minecraft.entity.*;
import net.minecraft.nbt.NbtCompound;
import net.minecraft.world.World;

public final class RobotEntity extends Entity {
    public RobotEntity(EntityType<? extends RobotEntity> type, World world) { super(type, world); }
    @Override protected void initDataTracker() {}
    @Override protected void readCustomDataFromNbt(NbtCompound nbt) {}
    @Override protected void writeCustomDataToNbt(NbtCompound nbt) {}
}
