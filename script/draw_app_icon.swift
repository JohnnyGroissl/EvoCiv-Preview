import AppKit
import Foundation

guard CommandLine.arguments.count == 2 else { fatalError("Pass output PNG path") }
let image = NSImage(size: NSSize(width: 1024, height: 1024))
image.lockFocus()
NSColor.clear.setFill()
NSRect(x:0,y:0,width:1024,height:1024).fill()
let body = NSBezierPath(roundedRect:NSRect(x:78,y:78,width:868,height:868),xRadius:200,yRadius:200)
NSColor(calibratedRed:0.09,green:0.10,blue:0.13,alpha:1).setFill()
body.fill()
NSColor(calibratedRed:0.30,green:0.32,blue:0.40,alpha:1).setStroke()
body.lineWidth=3;body.stroke()
let accent=NSColor(calibratedRed:0.69,green:0.74,blue:1,alpha:1)
func point(_ x:CGFloat,_ y:CGFloat)->NSPoint { NSPoint(x:512+(x-0.5)*590,y:512+(0.5-y)*590) }
let nodes=[point(0.5,0.08),point(0.86,0.29),point(0.86,0.71),point(0.5,0.92),point(0.14,0.71),point(0.14,0.29)]
let path=NSBezierPath();path.move(to:nodes[0]);for p in nodes.dropFirst(){path.line(to:p)};path.close()
path.lineWidth=39;path.lineJoinStyle = .round
accent.setStroke();path.stroke()
let branches=NSBezierPath()
branches.move(to:nodes[0]);branches.line(to:point(0.5,0.5));branches.line(to:nodes[2])
branches.move(to:point(0.5,0.5));branches.line(to:nodes[4])
branches.lineWidth=39;branches.lineCapStyle = .round;branches.lineJoinStyle = .round
branches.stroke()
accent.setFill()
NSBezierPath(ovalIn:NSRect(x:465,y:465,width:94,height:94)).fill()
image.unlockFocus()
guard let tiff=image.tiffRepresentation,let rep=NSBitmapImageRep(data:tiff),let png=rep.representation(using:.png,properties:[:]) else { fatalError("Icon encoding failed") }
try png.write(to:URL(fileURLWithPath:CommandLine.arguments[1]))
