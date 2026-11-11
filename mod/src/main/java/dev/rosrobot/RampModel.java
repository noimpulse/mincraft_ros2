package dev.rosrobot;

import java.util.*;
import net.minecraft.block.BlockState;
import net.minecraft.client.render.model.*;
import net.minecraft.client.render.model.json.*;
import net.minecraft.client.texture.Sprite;
import net.minecraft.util.math.Direction;
import net.minecraft.util.math.random.Random;

/** Deform the six uncullable faces of the template once, in block-local coordinates. */
record RampModel(BakedModel source,List<BakedQuad> faces) implements BakedModel {
    static BakedModel bake(BakedModel src,Direction d,int part) {
        List<BakedQuad> result=new ArrayList<>();
        for (BakedQuad q:src.getQuads(null,null,Random.create(0))) {
            int[] data=q.getVertexData().clone();
            for(int i=0;i<data.length;i+=data.length/4) {
                if(Float.intBitsToFloat(data[i+1])<.5f) continue;
                float x=Float.intBitsToFloat(data[i]), z=Float.intBitsToFloat(data[i+2]);
                float t=.5f+(x-.5f)*d.getOffsetX()+(z-.5f)*d.getOffsetZ();
                data[i+1]=Float.floatToIntBits((part+t)/4);
            }
            result.add(new BakedQuad(data,q.getColorIndex(),q.getFace(),q.getSprite(),true));
        }
        return new RampModel(src,List.copyOf(result));
    }
    public List<BakedQuad> getQuads(BlockState s,Direction face,Random random) { return face==null?faces:List.of(); }
    public boolean useAmbientOcclusion(){return false;}
    public boolean hasDepth(){return true;}
    public boolean isSideLit(){return true;}
    public boolean isBuiltin(){return false;}
    public Sprite getParticleSprite(){return source.getParticleSprite();}
    public ModelTransformation getTransformation(){return source.getTransformation();}
    public ModelOverrideList getOverrides(){return source.getOverrides();}
}
