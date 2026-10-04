package dev.rosrobot;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.rendering.v1.EntityRendererRegistry;
import net.minecraft.client.render.*;
import net.minecraft.client.render.entity.*;
import net.minecraft.client.util.math.MatrixStack;
import net.minecraft.util.Identifier;
import net.minecraft.util.math.RotationAxis;

public final class RobotClient implements ClientModInitializer {
    @Override public void onInitializeClient() {
        EntityRendererRegistry.register(RosRobotMod.ROBOT,Renderer::new);
    }
    private static final class Renderer extends EntityRenderer<RobotEntity> {
        private static final Identifier TEX=new Identifier("rosrobot","textures/entity/white.png");
        Renderer(EntityRendererFactory.Context c) { super(c);shadowRadius=.6f; }
        private void vertex(MatrixStack m,VertexConsumer v,int l,float x,float y,float z,int color,float nx,float ny,float nz) {
            var e=m.peek();v.vertex(e.getPositionMatrix(),x,y,z).color((color>>16)&255,(color>>8)&255,color&255,255)
                .texture(0,0).overlay(OverlayTexture.DEFAULT_UV).light(l).normal(e.getNormalMatrix(),nx,ny,nz).next();
        }
        private void quad(MatrixStack m,VertexConsumer v,int l,int c,float nx,float ny,float nz,float... p) {
            for(int i=0;i<12;i+=3)vertex(m,v,l,p[i],p[i+1],p[i+2],c,nx,ny,nz);
        }
        private void box(MatrixStack m,VertexConsumer v,int l,int c,float x,float y,float z,float a,float b,float d) {
            float X=x+a/2,Y=y+b/2,Z=z+d/2;x-=a/2;y-=b/2;z-=d/2;
            quad(m,v,l,c,0,1,0,x,Y,z,X,Y,z,X,Y,Z,x,Y,Z);
            quad(m,v,l,c,0,-1,0,x,y,z,x,y,Z,X,y,Z,X,y,z);
            quad(m,v,l,c,1,0,0,X,y,z,X,y,Z,X,Y,Z,X,Y,z);
            quad(m,v,l,c,-1,0,0,x,y,z,x,Y,z,x,Y,Z,x,y,Z);
            quad(m,v,l,c,0,0,1,x,y,Z,x,Y,Z,X,Y,Z,X,y,Z);
            quad(m,v,l,c,0,0,-1,x,y,z,X,y,z,X,Y,z,x,Y,z);
        }
        @Override public void render(RobotEntity r,float yaw,float delta,MatrixStack m,VertexConsumerProvider provider,int light) {
            VertexConsumer v=provider.getBuffer(RenderLayer.getEntityCutoutNoCull(TEX));m.push();m.multiply(RotationAxis.POSITIVE_Y.rotationDegrees(-yaw-90));
            box(m,v,light,0x202b3a,0,.32f,0,.96f,.18f,.64f);
            box(m,v,light,0x287d88,-.03f,.45f,0,.82f,.18f,.60f);
            box(m,v,light,0x4ce1cf,0,.55f,0,.76f,.025f,.52f);
            box(m,v,light,0x151d2b,.12f,.60f,0,.38f,.10f,.40f);
            for(float s:new float[]{-.31f,.31f}) {
                box(m,v,light,0x182331,0,.43f,s,.98f,.05f,.055f);
                box(m,v,light,0x8298a8,.36f,.24f,s,.07f,.07f,.22f);box(m,v,light,0x8298a8,-.36f,.24f,s,.07f,.07f,.22f);
            }
            box(m,v,light,0x151d2b,.52f,.28f,0,.09f,.10f,.80f);box(m,v,light,0x151d2b,-.52f,.28f,0,.09f,.10f,.80f);
            m.pop();super.render(r,yaw,delta,m,provider,light);
        }
        @Override public Identifier getTexture(RobotEntity r) { return TEX; }
    }
}
