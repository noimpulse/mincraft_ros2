package dev.rosrobot;

import net.minecraft.block.Blocks;
import net.minecraft.server.command.ServerCommandSource;
import net.minecraft.util.math.BlockPos;
import net.minecraft.text.Text;

/** The left edge moves by one block at a time. Both colours have the same traction. */
final class LineTrack {
    static final int LENGTH = 53, WIDTH = 19, FINISH = 47;

    static int edge(int x) {
        double phase = Math.max(0, Math.min(40, x-5)) * Math.PI / 20;
        return 8 + (int)Math.round(2*Math.sin(phase));
    }

    static int build(ServerCommandSource source) {
        var world = source.getWorld();
        BlockPos origin = BlockPos.ofFloored(source.getPosition()).add(-4,5,-8);
        for (BlockPos p : BlockPos.iterate(origin, origin.add(LENGTH-1,4,WIDTH-1))) {
            if (world.isOutOfHeightLimit(p) || !world.getWorldBorder().contains(p)
                    || !world.getBlockState(p).isAir()) {
                source.sendError(Text.literal("Для трассы нужно свободное место 53 × 19 × 5. Помеха "+p.toShortString()));
                return 0;
            }
        }
        for (int x=0; x<LENGTH; x++) {
            for (int z=0; z<WIDTH; z++) {
                boolean stripe = z>=edge(x) && z<edge(x)+3;
                var floor = stripe ? Blocks.BLACK_CONCRETE : Blocks.WHITE_CONCRETE;
                if (x==2) floor=Blocks.LIME_CONCRETE;
                if (x>=FINISH && x<FINISH+3) floor=Blocks.GOLD_BLOCK;
                BlockPos p=origin.add(x,0,z);
                world.setBlockState(p,floor.getDefaultState(),2);
                if (z==0 || z==WIDTH-1 || x==0 || x==LENGTH-1)
                    world.setBlockState(p.up(),Blocks.GRAY_CONCRETE.getDefaultState(),2);
            }
        }
        return Course.spawn(source,new Course(origin,0));
    }
}
