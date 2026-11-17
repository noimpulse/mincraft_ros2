package dev.rosrobot;

import net.minecraft.block.*;
import net.minecraft.server.command.ServerCommandSource;
import net.minecraft.server.world.ServerWorld;
import net.minecraft.text.Text;
import net.minecraft.util.math.*;
import net.minecraft.nbt.NbtCompound;

/** Each cell is 3 m square. The final eastbound corridor contains the only ascent. */
final class Course {
    static final String[] MAP={
        "#############",
        "#A..#...#...#",
        "###.#.#.#.#.#",
        "#...#.#...#.#",
        "#.###.#####.#",
        "#.....#.....#",
        "#.#####.###.#",
        "#...#...#...#",
        "#####.#######",
        "#.....R..B###",
        "#############"
    };
    private final BlockPos origin;
    private int stage;
    Course(BlockPos origin,int stage){this.origin=origin;this.stage=stage;}
    void save(NbtCompound n){n.putLong("Course",origin.asLong());n.putInt("Progress",stage);}
    static Course load(NbtCompound n){return n.contains("Course")?new Course(BlockPos.fromLong(n.getLong("Course")),n.getInt("Progress")):null;}

    static int build(ServerCommandSource s) {
        ServerWorld w=s.getWorld();
        BlockPos o=BlockPos.ofFloored(s.getPosition()).add(-4,5,-4);
        int width=MAP[0].length()*3, depth=MAP.length*3;
        // Preflight the entire volume before writing any blocks.
        for(BlockPos p:BlockPos.iterate(o,o.add(width-1,5,depth-1))) {
            if(w.isOutOfHeightLimit(p) || !w.getWorldBorder().contains(p) || !w.getBlockState(p).isAir()) {
                s.sendError(Text.literal("Нужен свободный объём 39×6×33. Занято или вне мира: "+p.toShortString()));
                return 0;
            }
        }
        for(int z=0;z<depth;z++) for(int x=0;x<width;x++) {
            char cell=MAP[z/3].charAt(x/3);
            BlockPos p=o.add(x,0,z);
            w.setBlockState(p,(cell=='A'?Blocks.LIME_CONCRETE:Blocks.SMOOTH_STONE).getDefaultState(),2);
            if(cell=='#') for(int y=1;y<=4;y++)
                w.setBlockState(p.up(y),(z/3==9 && x==30 && y==2?Blocks.GOLD_BLOCK:y==4?Blocks.CYAN_CONCRETE:Blocks.STONE_BRICKS).getDefaultState(),2);
            else if(z/3==9 && x>=18) {
                BlockState top=x<22?RosRobotMod.RAMP.section(Direction.EAST,x-18)
                    :(cell=='B'?Blocks.GOLD_BLOCK:Blocks.SMOOTH_STONE).getDefaultState();
                w.setBlockState(p.up(),top,2);
            }
        }
        RobotEntity r=new RobotEntity(RosRobotMod.ROBOT,w);
        r.refreshPositionAndAngles(o.getX()+4.5,o.getY()+1,o.getZ()+4.5,-90,0);
        r.setCustomName(Text.literal("A → B"));
        r.course=new Course(o,0);
        if(!w.spawnEntity(r)){s.sendError(Text.literal("Не удалось создать робота"));return 0;}
        RosRobotMod.active=r.getUuid();
        if(s.getEntity() instanceof net.minecraft.server.network.ServerPlayerEntity player)
            player.teleport(w,o.getX()+3.4,o.getY()+1,o.getZ()+3.4,-90,15);
        s.sendFeedback(()->Text.literal("Старт A. Проведите робота по пандусу на золотую площадку B."),false);
        return 1;
    }
    void update(RobotEntity r) {
        if(stage==3 || !r.isOnGround()) return;
        double x=r.getX()-origin.getX(), y=r.getY()-origin.getY(), z=r.getZ()-origin.getZ();
        if(stage==0 && x>=3 && x<6 && z>=3 && z<6 && Math.abs(y-1)<.1)stage=1;
        if(z<27 || z>=30)return;
        if(stage==1 && x>=19 && x<21 && y>1 && y<2.1)stage=2;
        if(stage==2 && x>=27 && x<30 && Math.abs(y-2)<.1) {
            stage=3;
            r.getServer().getPlayerManager().broadcast(Text.literal("✓ Лабиринт пройден! Робот добрался из A в B."),false);
        }
    }
    boolean finished(){return stage==3;}
}
