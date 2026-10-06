package dev.rosrobot;

import net.minecraft.block.*;
import net.minecraft.server.world.ServerWorld;
import net.minecraft.util.math.*;
import net.minecraft.util.math.random.Random;
import net.minecraft.util.shape.*;
import net.minecraft.world.BlockView;

/** Invisible, non-colliding light. Scheduled expiry prevents persistent orphan lights. */
public final class HeadlightBlock extends Block {
    public HeadlightBlock() { super(AbstractBlock.Settings.create().noCollision().nonOpaque().replaceable().dropsNothing().luminance(s->15)); }
    @Override public BlockRenderType getRenderType(BlockState state) { return BlockRenderType.INVISIBLE; }
    @Override public VoxelShape getOutlineShape(BlockState s, BlockView w, BlockPos p, ShapeContext c) { return VoxelShapes.empty(); }
    @Override public void scheduledTick(BlockState state,ServerWorld world,BlockPos pos,Random random) {
        for (RobotEntity r:world.getEntitiesByClass(RobotEntity.class,new Box(pos).expand(9),r->r.headlights())) {
            if (r.lightPositions().contains(pos)) { world.scheduleBlockTick(pos,this,5); return; }
        }
        if (world.getBlockState(pos).isOf(this)) world.setBlockState(pos,Blocks.AIR.getDefaultState());
    }
}
