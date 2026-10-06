package dev.rosrobot;

import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.fabric.api.object.builder.v1.entity.FabricEntityTypeBuilder;
import net.minecraft.entity.*;
import net.minecraft.registry.*;
import net.minecraft.text.Text;
import net.minecraft.util.Identifier;
import java.util.UUID;
import static net.minecraft.server.command.CommandManager.literal;

public final class RosRobotMod implements ModInitializer {
    public static final net.minecraft.block.Block LIGHT = Registry.register(Registries.BLOCK,
        new Identifier("rosrobot","headlight_air"),new HeadlightBlock());
    public static final EntityType<RobotEntity> ROBOT = Registry.register(Registries.ENTITY_TYPE,
        new Identifier("rosrobot", "robot"), FabricEntityTypeBuilder.<RobotEntity>create(SpawnGroup.MISC,
            RobotEntity::new).dimensions(EntityDimensions.fixed(1.1f, 0.8f)).trackRangeBlocks(96)
            .trackedUpdateRate(1).build());
    public static UUID active;

    @Override public void onInitialize() {
        CommandRegistrationCallback.EVENT.register((dispatcher, access, environment) -> {
            dispatcher.register(literal("rosrobot").requires(s -> s.hasPermissionLevel(2))
                .then(literal("spawn").executes(ctx -> {
                    var s = ctx.getSource();
                    var robot = new RobotEntity(ROBOT, s.getWorld());
                    var pos = s.getPosition();
                    robot.refreshPositionAndAngles(pos.x, pos.y, pos.z, s.getRotation().y, 0);
                    robot.setCustomName(Text.literal("ROS Robot")); robot.setCustomNameVisible(true);
                    s.getWorld().spawnEntity(robot); active = robot.getUuid();
                    s.sendFeedback(() -> Text.literal("ROS robot: " + active), false); return 1;
                }))
            );
        });
    }
}
