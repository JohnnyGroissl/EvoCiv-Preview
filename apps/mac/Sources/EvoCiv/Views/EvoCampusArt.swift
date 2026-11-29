import SwiftUI

// Original vector artwork. All geometry is drawn natively and scales with the window.
// It represents the research districts, not physical compute or fictional activity.
struct EvoCampusTerrain: View {
    let accent: Color
    var body: some View {
        Canvas { context,size in
            let w=size.width,h=size.height
            let cx=w/2,cy=h*0.51
            func p(_ x:CGFloat,_ y:CGFloat)->CGPoint { CGPoint(x:cx+x*w,y:cy+y*h) }
            func poly(_ pts:[CGPoint])->Path { var path=Path();path.addLines(pts);path.closeSubpath();return path }
            let outline=poly([p(0,-0.43),p(0.47,-0.025),p(0,0.44),p(-0.47,-0.025)])
            context.fill(outline,with:.color(Color(red:0.095,green:0.108,blue:0.125)))
            context.stroke(outline,with:.color(.white.opacity(0.10)),lineWidth:1)
            var clipped=context;clipped.clip(to:outline)
            for n in -18...18 {
                let t=CGFloat(n)/18
                var a=Path();a.move(to:p(t-0.9,-0.8));a.addLine(to:p(t+0.9,0.8))
                var b=Path();b.move(to:p(t+0.9,-0.8));b.addLine(to:p(t-0.9,0.8))
                clipped.stroke(a,with:.color(.white.opacity(0.038)),lineWidth:1)
                clipped.stroke(b,with:.color(.white.opacity(0.038)),lineWidth:1)
            }
            let routes:[[CGPoint]]=[
                [p(-0.26,-0.19),p(-0.12,-0.06),p(0,0.02),p(0.13,-0.08),p(0.27,-0.20)],
                [p(-0.28,0.20),p(-0.14,0.08),p(0,0.02),p(0.14,0.08),p(0.28,0.20)],
                [p(0,0.02),p(0,0.29)]
            ]
            for points in routes {
                var route=Path();route.addLines(points)
                clipped.stroke(route,with:.color(Color.black.opacity(0.38)),style:StrokeStyle(lineWidth:12,lineCap:.round,lineJoin:.round))
                clipped.stroke(route,with:.color(.white.opacity(0.12)),style:StrokeStyle(lineWidth:1,lineCap:.round,lineJoin:.round))
                clipped.stroke(route,with:.color(accent.opacity(0.28)),style:StrokeStyle(lineWidth:1,dash:[2,9]))
            }
            // Quiet topographic contour lines around the central plaza.
            for k in 1...3 {
                let d=CGFloat(k)*0.027
                let loop=poly([p(0,-d),p(d*1.8,0.02),p(0,d+0.02),p(-d*1.8,0.02)])
                context.stroke(loop,with:.color(accent.opacity(0.16)),lineWidth:1)
            }
            // Small surveyed landscape plots, not activity indicators.
            for q in [(-0.34,-0.02),(-0.20,0.32),(0.33,-0.02),(0.20,0.32)] {
                let x=CGFloat(q.0),y=CGFloat(q.1)
                let plot=poly([p(x,y-0.021),p(x+0.038,y),p(x,y+0.021),p(x-0.038,y)])
                clipped.fill(plot,with:.color(Color(red:0.13,green:0.18,blue:0.17)))
                clipped.stroke(plot,with:.color(.white.opacity(0.075)),lineWidth:1)
            }
        }.accessibilityHidden(true)
    }
}

struct EvoBuilding: View {
    let district:String
    let color:Color
    let selected:Bool
    var body:some View {
        Canvas { ctx,size in
            let s=min(size.width/164,size.height/112)
            let ox=(size.width-164*s)/2,oy=(size.height-112*s)/2
            func p(_ x:CGFloat,_ y:CGFloat)->CGPoint { CGPoint(x:ox+x*s,y:oy+y*s) }
            func polygon(_ points:[CGPoint])->Path {
                var path=Path();path.addLines(points);path.closeSubpath();return path
            }
            func fill(_ points:[CGPoint],_ c:Color,_ outline:Color = .clear) {
                let path=polygon(points)
                ctx.fill(path,with:.color(c))
                if outline != .clear { ctx.stroke(path,with:.color(outline),lineWidth:max(0.6,s*0.7)) }
            }
            func line(_ points:[CGPoint],_ c:Color,_ width:CGFloat=1) {
                var path=Path();path.addLines(points);ctx.stroke(path,with:.color(c),style:StrokeStyle(lineWidth:width*s,lineCap:.round,lineJoin:.round))
            }
            let left=Color(red:0.18,green:0.20,blue:0.24)
            let right=Color(red:0.11,green:0.13,blue:0.17)
            let roof=Color(red:0.27,green:0.30,blue:0.35)
            let edge=Color.white.opacity(0.16)
            // Isometric block: roof and two shaded façades.
            func block(_ x:CGFloat,_ y:CGFloat,_ a:CGFloat,_ b:CGFloat,_ h:CGFloat,_ windows:Bool=true) {
                let top=[p(x,y-h-b*0.48),p(x+a,y-h),p(x,y-h+b*0.48),p(x-a,y-h)]
                let bottom=[p(x,y-b*0.48),p(x+a,y),p(x,y+b*0.48),p(x-a,y)]
                fill([top[3],top[2],bottom[2],bottom[3]],left,edge)
                fill([top[2],top[1],bottom[1],bottom[2]],right,edge)
                fill(top,roof,edge)
                if windows {
                    for row in 1...max(1,Int(h/12)) {
                        let yy=CGFloat(row)*9
                        guard yy<h-1 else {continue}
                        for k in 1...3 {
                            let t=CGFloat(k)/4
                            let xx=x-a+a*t
                            let wy=y-h+b*0.48*t+yy
                            line([p(xx-2,wy-1),p(xx+2,wy+1)],color.opacity(0.6),1.8)
                            let rx=x+a*t
                            let ry=y-h+b*0.48*(1-t)+yy
                            line([p(rx-2,ry+1),p(rx+2,ry-1)],color.opacity(0.40),1.8)
                        }
                    }
                }
            }
            // Ground slab and border.
            fill([p(82,44),p(151,76),p(82,109),p(13,76)],Color.black.opacity(0.32))
            fill([p(82,37),p(151,69),p(82,101),p(13,69)],Color(red:0.12,green:0.14,blue:0.17),selected ? color.opacity(0.85):edge)
            line([p(13,69),p(82,101),p(151,69)],selected ? color.opacity(0.65):Color.white.opacity(0.10),1.4)
            switch district {
            case "laboratory":
                block(53,63,25,32,30)
                block(107,64,26,32,39)
                block(82,78,35,40,21)
                fill([p(82,50),p(103,60),p(82,70),p(61,60)],color.opacity(0.50),color.opacity(0.7))
                line([p(82,50),p(82,70)],.white.opacity(0.3))
            case "academy":
                block(82,51,34,35,29)
                block(51,72,24,27,18)
                block(113,72,24,27,18)
                block(82,80,22,24,13,false)
                line([p(68,67),p(82,74),p(96,67)],color.opacity(0.8),2)
            case "workshop":
                block(82,68,48,43,22)
                block(63,53,13,18,36,false)
                block(92,56,15,20,30,false)
                for k in 0..<4 { let x=CGFloat(k)*9;line([p(52+x,70+x*0.45),p(52+x,80+x*0.45)],color.opacity(0.55),2.5) }
            case "observatory":
                block(82,74,38,39,18)
                block(82,60,19,23,27,false)
                let dome=CGRect(x:ox+60*s,y:oy+12*s,width:44*s,height:28*s)
                ctx.fill(Path(ellipseIn:dome),with:.color(Color(red:0.32,green:0.35,blue:0.39)))
                ctx.stroke(Path(ellipseIn:dome),with:.color(color.opacity(0.8)),lineWidth:s)
                line([p(82,14),p(82,40)],color.opacity(0.55))
                line([p(67,28),p(98,28)],.white.opacity(0.25))
            case "press":
                block(54,65,24,28,24)
                block(108,65,24,28,24)
                block(82,74,31,34,45)
                line([p(82,10),p(82,24)],color.opacity(0.9),1.6)
                line([p(73,16),p(91,16)],color.opacity(0.65))
            default:
                block(82,73,29,31,25,false)
                block(82,49,16,21,30,false)
                fill([p(82,12),p(98,19),p(82,27),p(66,19)],color.opacity(0.75),color)
                line([p(82,27),p(82,49)],color.opacity(0.9),2)
            }
        }.accessibilityHidden(true)
    }
}
