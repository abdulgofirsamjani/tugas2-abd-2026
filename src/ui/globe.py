"""Kanvas dekoratif Beranda. Animasi ini tidak merepresentasikan data artikel."""

import streamlit as st


GLOBE = """<!doctype html>
<html lang="id"><head><meta charset="utf-8"><title>Orbit partikel</title>
<style>
html,body,canvas { width:100%; height:100%; margin:0; overflow:hidden; background:transparent }
canvas { display:block; touch-action:pan-y }
</style></head><body>
<canvas width="900" height="900" aria-hidden="true"></canvas>
<script>
const canvas = document.querySelector("canvas"), g = canvas.getContext("2d");
const motion = matchMedia("(prefers-reduced-motion: reduce)");
const points = Array.from({length:900}, (_,i) => {
  const y=1-i/449.5, r=Math.sqrt(1-y*y), a=i*2.39996;
  return [Math.cos(a)*r, y, Math.sin(a)*r];
});
const stars = Array.from({length:70}, () => [Math.random()*900,Math.random()*900]);
let pointer=null, frame=0, visible=false;
g.fillStyle=g.strokeStyle="#2BE4FF";
function draw(t=0) {
  g.clearRect(0,0,900,900);
  const a=t/9000, cos=Math.cos(a), sin=Math.sin(a);
  g.globalAlpha=.35;
  for (const [x,y] of stars) g.fillRect(x,(y-t/120%900+900)%900,2,2);
  for (const [x,y,z] of points) {
    const X=x*cos+z*sin, Z=z*cos-x*sin;
    const u=450+X*350, v=450+y*350;
    const near=pointer ? Math.max(0,1-Math.hypot(pointer.x-u,pointer.y-v)/100) : 0;
    const size=2.5+Z+near*3;
    g.globalAlpha=Math.min(1,.12+(Z+1)*.38+near*.65);
    g.fillRect(u,v,size,size);
  }
  g.globalAlpha=.3;
  for (let i=0;i<3;i++) {
    g.beginPath();
    g.ellipse(450,450,420,90+i*45,i*1.1+a/3,0,Math.PI*2);
    g.stroke();
  }
  if (visible && !motion.matches && !document.hidden) frame=requestAnimationFrame(draw);
}
function restart() {
  cancelAnimationFrame(frame);
  draw(motion.matches ? 0 : performance.now());
}
canvas.addEventListener("pointermove", e => {
  pointer={x:e.offsetX*900/canvas.clientWidth,y:e.offsetY*900/canvas.clientHeight};
  if (motion.matches) draw();
});
canvas.addEventListener("pointerleave", () => {pointer=null; if (motion.matches) draw()});
new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;restart()}).observe(canvas);
motion.addEventListener("change",restart);
document.addEventListener("visibilitychange",restart);
</script></body></html>"""


def render() -> None:
    with st.container(key="orbit_globe"):
        st.iframe(GLOBE, height=760, tab_index=-1)
