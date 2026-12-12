package dev.rosrobot;

import com.google.gson.*;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.fabric.api.event.lifecycle.v1.*;
import net.fabricmc.fabric.api.object.builder.v1.entity.FabricEntityTypeBuilder;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.entity.*;
import net.minecraft.registry.*;
import net.minecraft.server.MinecraftServer;
import net.minecraft.text.Text;
import net.minecraft.util.Identifier;
import org.slf4j.*;
import java.nio.file.*;
import java.util.*;
import static net.minecraft.server.command.CommandManager.literal;

public final class RosRobotMod implements ModInitializer {
    public static final net.minecraft.block.Block LIGHT = Registry.register(Registries.BLOCK,
        new Identifier("rosrobot","headlight_air"),new HeadlightBlock());
    static final RampBlock RAMP=new RampBlock();
    private static final Identifier RAMP_ID=new Identifier("rosrobot","ramp");
    public static final Logger LOG = LoggerFactory.getLogger("rosrobot");
    public static final Gson JSON = new GsonBuilder().serializeNulls().create();
    public static final EntityType<RobotEntity> ROBOT = Registry.register(Registries.ENTITY_TYPE,
        new Identifier("rosrobot", "robot"), FabricEntityTypeBuilder.<RobotEntity>create(SpawnGroup.MISC,
            RobotEntity::new).dimensions(EntityDimensions.fixed(1.32f, 0.91f)).trackRangeBlocks(96)
            .trackedUpdateRate(1).build());
    public static BridgeServer bridge;
    public static UUID active;
    static final String VERSION = net.fabricmc.loader.api.FabricLoader.getInstance()
        .getModContainer("rosrobot").orElseThrow().getMetadata().getVersion().getFriendlyString();
    public static long ticks;

    @Override public void onInitialize() {
        Registry.register(Registries.BLOCK,RAMP_ID,RAMP);
        Registry.register(Registries.ITEM,RAMP_ID,new net.minecraft.item.BlockItem(RAMP,new net.minecraft.item.Item.Settings()));
        CameraLink.register();
        ServerLifecycleEvents.SERVER_STARTED.register(server -> {
            CameraLink.reset(); ticks = 0; active = null; bridge = new BridgeServer();
            try {
                Path path = FabricLoader.getInstance().getConfigDir().resolve("rosrobot.json");
                if (!Files.exists(path)) Files.writeString(path, "{\"bind\":\"0.0.0.0\",\"port\":8765}\n");
                JsonObject cfg = JsonParser.parseString(Files.readString(path)).getAsJsonObject();
                bridge.start(cfg.get("bind").getAsString(), cfg.get("port").getAsInt());
                LOG.info("ROS robot TCP listening: {}", cfg);
            } catch (Exception ex) { LOG.error("Cannot start ROS bridge; check config/rosrobot.json", ex); }
        });
        ServerLifecycleEvents.SERVER_STOPPING.register(server -> { if (bridge != null) bridge.close(); });
        ServerTickEvents.START_SERVER_TICK.register(server -> ticks++);
        ServerTickEvents.END_SERVER_TICK.register(server -> {
            RobotEntity robot = find(server);
            if(bridge!=null) {
                if(robot==null || !bridge.connected())bridge.telemetry=null;
                else if(ticks%2==0)bridge.telemetry=JSON.toJson(robot.snapshot());
            }
        });
        CommandRegistrationCallback.EVENT.register((dispatcher, access, environment) -> {
            dispatcher.register(literal("rosrobot").requires(s -> s.hasPermissionLevel(2))
                .then(literal("line").executes(ctx -> LineTrack.build(ctx.getSource())))
                .then(literal("maze").executes(ctx -> Course.build(ctx.getSource(),1))
                    .then(net.minecraft.server.command.CommandManager.argument("level",com.mojang.brigadier.arguments.IntegerArgumentType.integer(1,3))
                        .executes(ctx -> Course.build(ctx.getSource(),ctx.getArgument("level",Integer.class)))))
                .then(literal("restart").executes(ctx -> {
                    var robot=find(ctx.getSource().getServer());
                    if(robot==null || robot.course==null || !robot.course.restart(robot)){
                        ctx.getSource().sendError(Text.literal("Выберите робота на учебной трассе"));
                        return 0;
                    }
                    ctx.getSource().sendFeedback(()->Text.literal("Повтор уровня "+robot.course.level()),false);
                    return 1;
                }))
                .then(literal("spawn").executes(ctx -> {
                    var s = ctx.getSource();
                    var robot = new RobotEntity(ROBOT, s.getWorld());
                    var pos = s.getPosition();
                    robot.refreshPositionAndAngles(pos.x, pos.y, pos.z, s.getRotation().y, 0);
                    robot.setCustomName(Text.literal("ROS Robot")); robot.setCustomNameVisible(true);
                    s.getWorld().spawnEntity(robot); active = robot.getUuid();
                    s.sendFeedback(() -> Text.literal("ROS robot: " + active), false); return 1;
                }))
                .then(literal("select").executes(ctx -> {
                    var s = ctx.getSource();
                    RobotEntity best = null; double distance = 256;
                    for (RobotEntity r : s.getWorld().getEntitiesByType(ROBOT, r -> true)) {
                        double d = r.getPos().squaredDistanceTo(s.getPosition());
                        if (d < distance) { distance = d; best = r; }
                    }
                    if (best == null) { s.sendError(Text.literal("No robot within 16 blocks")); return 0; }
                    active = best.getUuid();
                    s.sendFeedback(() -> Text.literal("Active: " + active), false); return 1;
                }))
                .then(literal("status").executes(ctx -> {
                    RobotEntity r = find(ctx.getSource().getServer());
                    ctx.getSource().sendFeedback(() -> Text.literal(r == null ? "No loaded robot" : "Active: " + r.getUuid()), false);
                    return r == null ? 0 : 1;
                })));
        });
    }
    private static RobotEntity find(MinecraftServer server) {
        for (var world : server.getWorlds()) {
            if (active != null && world.getEntity(active) instanceof RobotEntity r) return r;
        }
        // Only auto-select at startup. An unloaded selected robot must not transfer control.
        if (active == null) for (var world : server.getWorlds())
            for (RobotEntity r : world.getEntitiesByType(ROBOT, r -> true)) { active = r.getUuid(); return r; }
        return null;
    }
}
