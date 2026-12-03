package dev.rosrobot;

import java.util.UUID;
import net.minecraft.block.*;
import net.minecraft.nbt.NbtCompound;
import net.minecraft.server.command.ServerCommandSource;
import net.minecraft.server.network.ServerPlayerEntity;
import net.minecraft.server.world.ServerWorld;
import net.minecraft.text.Text;
import net.minecraft.util.math.*;

/** One cell spans three blocks. A bridge rises one metre, crosses a deck and descends. */
final class Course {
    static final String[][] MAPS = {
        {
            "#############",
            "#A.......####",
            "########.####",
            "########...##",
            "########.#.##",
            "##.......#.##",
            "##.#####.####",
            "##....##B####",
            "#############",
            "#############",
            "#############"
        },
        {
            "#############",
            "#A.......####",
            "########.####",
            "####.###....#",
            "####.###.##.#",
            "##.......##.#",
            "##.###.####.#",
            "##...#...#..#",
            "##.#.###.####",
            "##B#...#.####",
            "#############"
        },
        {
            "#############",
            "#A.......####",
            "########.####",
            "##..........#",
            "##.##.#####.#",
            "##.##....#..#",
            "##.##########",
            "##.........B#",
            "#########.###",
            "##........###",
            "#############"
        }
    };
    private static final int WIDTH=39, DEPTH=33;
    private final BlockPos origin;
    private UUID owner;
    private int level, progress, attempt;
    private boolean done, legacy;

    Course(BlockPos origin,int level) {
        this.origin=origin;
        this.level=level;
    }

    boolean line(){return !legacy && level==0;}
    String type(){return line()?"line":"maze";}
    int level(){return legacy?0:level;}
    int attempt(){return attempt;}
    boolean finished(){return done;}

    void save(NbtCompound n){
        n.putLong("Course",origin.asLong());
        n.putInt("Progress",progress);
        if(legacy)return;
        n.putInt("CourseLevel",level);
        n.putInt("Attempt",attempt);
        n.putBoolean("CourseDone",done);
        if(owner!=null)n.putUuid("CourseOwner",owner);
    }

    static Course load(NbtCompound n){
        if(!n.contains("Course"))return null;
        Course c=new Course(BlockPos.fromLong(n.getLong("Course")),n.getInt("CourseLevel"));
        c.legacy=!n.contains("CourseLevel");
        if(!c.legacy && (c.level<0 || c.level>MAPS.length))return null;
        c.progress=n.getInt("Progress");
        c.attempt=n.getInt("Attempt");
        c.done=c.legacy?c.progress==3:n.getBoolean("CourseDone");
        if(n.containsUuid("CourseOwner"))c.owner=n.getUuid("CourseOwner");
        return c;
    }

    private BlockPos floor(){return line()?origin:origin.add(0,0,(level-1)*DEPTH);}

    private static BlockState deck(int distance){
        if(distance<4)return RosRobotMod.RAMP.section(Direction.EAST,distance);
        if(distance<7)return Blocks.SMOOTH_STONE.getDefaultState();
        return RosRobotMod.RAMP.section(Direction.WEST,10-distance);
    }

    private static void buildFloor(ServerWorld world,BlockPos start,int number){
        String[] map=MAPS[number-1];
        for(int z=0;z<DEPTH;z++)for(int x=0;x<WIDTH;x++){
            char cell=map[z/3].charAt(x/3);
            BlockPos p=start.add(x,0,z);
            Block floor=switch(cell){
                case 'A' -> Blocks.LIME_CONCRETE;
                case 'B' -> Blocks.GOLD_BLOCK;
                default -> Blocks.SMOOTH_STONE;
            };
            world.setBlockState(p,floor.getDefaultState(),2);
            if(cell=='#'){
                for(int y=1;y<=4;y++){
                    Block wall=y==4?Blocks.CYAN_CONCRETE:Blocks.STONE_BRICKS;
                    if(y==3 && (x+z)%5==0)wall=Blocks.SEA_LANTERN;
                    world.setBlockState(p.up(y),wall.getDefaultState(),2);
                }
            }else{
                int first=z/3==1?7:number==3 && z/3==7?10:-100;
                if(x>=first && x<first+11)world.setBlockState(p.up(),deck(x-first),2);
            }
        }
    }

    static int build(ServerCommandSource s,int first){
        ServerWorld world=s.getWorld();
        BlockPos origin=BlockPos.ofFloored(s.getPosition()).add(-4,5,-4);
        for(BlockPos p:BlockPos.iterate(origin,origin.add(WIDTH-1,5,DEPTH*MAPS.length-1))){
            if(world.isOutOfHeightLimit(p) || !world.getWorldBorder().contains(p) || !world.getBlockState(p).isAir()){
                s.sendError(Text.literal("Нужен свободный объём 39 × 99 блоков высотой 6. Помеха "+p.toShortString()));
                return 0;
            }
        }
        for(int i=0;i<MAPS.length;i++)buildFloor(world,origin.add(0,0,i*DEPTH),i+1);
        return spawn(s,new Course(origin,first));
    }

    static int spawn(ServerCommandSource s,Course course){
        ServerWorld world=s.getWorld();
        RobotEntity robot=new RobotEntity(RosRobotMod.ROBOT,world);
        robot.course=course;
        if(s.getEntity() instanceof ServerPlayerEntity player)course.owner=player.getUuid();
        course.place(robot);
        if(!world.spawnEntity(robot)){
            s.sendError(Text.literal("Не удалось создать робота"));
            return 0;
        }
        RosRobotMod.active=robot.getUuid();
        course.follow(robot);
        s.sendFeedback(()->Text.literal(course.line()?"Следуйте по левому краю чёрной полосы до золотого финиша.":"Уровень "+course.level+"/3. Пройдите подъём и спуск до золотой площадки."),false);
        return 1;
    }

    private void place(RobotEntity robot){
        progress=0;
        done=false;
        attempt++;
        BlockPos p=floor();
        robot.startAt(p.getX()+4.5,p.getY()+1,p.getZ()+(line()?8.05:4.5));
        robot.setCustomName(Text.literal(line()?"ROS Robot · Линия":"ROS Robot · "+level+"/3"));
    }

    private void follow(RobotEntity robot){
        if(owner==null)return;
        var player=robot.getServer().getPlayerManager().getPlayer(owner);
        if(player==null || player.getWorld()!=robot.getWorld() || player.squaredDistanceTo(robot)>10000)return;
        BlockPos p=floor();
        player.teleport((ServerWorld)robot.getWorld(),p.getX()+3.4,p.getY()+1,p.getZ()+(line()?5.5:3.4),-90,15);
    }

    boolean restart(RobotEntity robot){
        if(legacy)return false;
        place(robot);
        follow(robot);
        return true;
    }

    void update(RobotEntity robot){
        if(done || !robot.isOnGround())return;
        BlockPos p=legacy?origin:floor();
        double x=robot.getX()-p.getX(), y=robot.getY()-p.getY(), z=robot.getZ()-p.getZ();
        if(line()){
            if(Math.abs(y-1)>.15)return;
            // Require successive gates near the stripe and a finish inside the gold zone.
            int gate=7+4*progress;
            if(gate<LineTrack.FINISH && x>=gate && x<gate+2
                    && Math.abs(z-LineTrack.edge((int)x))<2.2)progress++;
            if(progress==10 && x>=LineTrack.FINISH && x<LineTrack.FINISH+3 && Math.abs(z-8)<2.2){
                done=true;
                robot.halt();
                robot.getServer().getPlayerManager().broadcast(Text.literal("Финиш! Трасса по линии пройдена."),false);
            }
            return;
        }
        if(x<0 || z<0 || x>=WIDTH || z>=DEPTH)return;
        if(legacy){
            if(progress==0 && x>=3 && x<6 && z>=3 && z<6)progress=1;
            if(z<27 || z>=30)return;
            if(progress==1 && x>=19 && x<21 && y>1)progress=2;
            if(progress!=2 || x<27 || x>=30 || Math.abs(y-2)>.1)return;
            progress=3;
        }else{
            int row=(int)z/3;
            // Each checkpoint is the flat top between the two slopes.
            if(progress==0 && row==1 && x>=11 && x<14 && Math.abs(y-2)<.1)progress=1;
            if(level==3 && progress==1 && row==7 && x>=14 && x<17 && Math.abs(y-2)<.1)progress=2;
            if(progress<(level==3?2:1) || MAPS[level-1][row].charAt((int)x/3)!='B' || Math.abs(y-1)>.1)return;
        }
        var players=robot.getServer().getPlayerManager();
        if(!legacy && level<MAPS.length){
            level++;
            place(robot);
            follow(robot);
            players.broadcast(Text.literal("Уровень "+(level-1)+" пройден! Старт уровня "+level+"/3."),false);
        }else{
            done=true;
            robot.halt();
            players.broadcast(Text.literal(legacy?"Лабиринт пройден!":"Финиш! Последний лабиринт пройден."),false);
        }
    }
}
