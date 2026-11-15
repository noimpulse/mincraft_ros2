package dev.rosrobot;

import net.minecraft.block.*;
import net.minecraft.item.ItemPlacementContext;
import net.minecraft.state.StateManager;
import net.minecraft.state.property.*;
import net.minecraft.util.math.*;
import net.minecraft.util.shape.*;
import net.minecraft.world.BlockView;

/** Four consecutive sections rise one metre. Facing always points uphill. */
public final class RampBlock extends Block {
    static final DirectionProperty FACE = Properties.HORIZONTAL_FACING;
    static final IntProperty PART = IntProperty.of("part",0,3);
    private final VoxelShape[][] shapes = new VoxelShape[4][4];

    public RampBlock() {
        super(Settings.copy(Blocks.SMOOTH_STONE).nonOpaque());
        for (Direction d : Direction.Type.HORIZONTAL) for (int p=0;p<4;p++) {
            VoxelShape shape=VoxelShapes.empty();
            for (int i=0;i<16;i++) {
                int k=d==Direction.NORTH || d==Direction.WEST ? 15-i : i;
                double h=(p+(i+1)/16.0)*4;
                shape=VoxelShapes.union(shape,d.getAxis()==Direction.Axis.X
                    ? createCuboidShape(k,0,0,k+1,h,16) : createCuboidShape(0,0,k,16,h,k+1));
            }
            shapes[d.getHorizontal()][p]=shape.simplify();
        }
    }
    @Override protected void appendProperties(StateManager.Builder<Block,BlockState> b) { b.add(FACE,PART); }
    @Override public BlockState getPlacementState(ItemPlacementContext ctx) {
        Direction d=ctx.getHorizontalPlayerFacing();
        BlockState prev=ctx.getWorld().getBlockState(ctx.getBlockPos().offset(d.getOpposite()));
        int part=prev.isOf(this) && prev.get(FACE)==d ? Math.min(3,prev.get(PART)+1) : 0;
        return section(d,part);
    }
    BlockState section(Direction d,int p) { return getDefaultState().with(FACE,d).with(PART,p); }
    @Override public VoxelShape getOutlineShape(BlockState s,BlockView w,BlockPos p,ShapeContext c) {
        return shapes[s.get(FACE).getHorizontal()][s.get(PART)];
    }
}
