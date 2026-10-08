package dev.rosrobot;

import net.minecraft.block.BlockState;
import net.minecraft.block.Blocks;
import net.minecraft.registry.tag.BlockTags;

/** Internal physical material lookup. Material identity is never a sensor output. */
public final class Terrain {
    private Terrain() {}
    public static Surface surface(BlockState state) {
        if(state.isOf(Blocks.BLUE_ICE)) return Surface.BLUE_ICE;
        if(state.isOf(Blocks.ICE) || state.isOf(Blocks.PACKED_ICE) || state.isOf(Blocks.FROSTED_ICE)) return Surface.ICE;
        if(state.isOf(Blocks.MUD) || state.isOf(Blocks.MUDDY_MANGROVE_ROOTS)) return Surface.MUD;
        if(state.isOf(Blocks.SAND) || state.isOf(Blocks.RED_SAND) || state.isOf(Blocks.SOUL_SAND)) return Surface.SAND;
        if(state.isOf(Blocks.GRAVEL)) return Surface.GRAVEL;
        if(state.isOf(Blocks.SNOW) || state.isOf(Blocks.SNOW_BLOCK) || state.isOf(Blocks.POWDER_SNOW)) return Surface.SNOW;
        if(state.isOf(Blocks.GRASS_BLOCK) || state.isOf(Blocks.MOSS_BLOCK)) return Surface.GRASS;
        if(state.isOf(Blocks.DIRT) || state.isOf(Blocks.COARSE_DIRT) || state.isOf(Blocks.ROOTED_DIRT)
            || state.isOf(Blocks.FARMLAND) || state.isOf(Blocks.PODZOL) || state.isOf(Blocks.SOUL_SOIL)) return Surface.SOIL;
        if(state.isIn(BlockTags.PLANKS) || state.isIn(BlockTags.LOGS)) return Surface.WOOD;
        if(state.isOf(Blocks.HONEY_BLOCK)) return new Surface(.9,.18);
        if(state.isOf(Blocks.SLIME_BLOCK)) return new Surface(.38,.07);
        if(state.getBlock().getSlipperiness()>.85f) return new Surface(.14,.01);
        return Surface.FIRM;
    }
}
