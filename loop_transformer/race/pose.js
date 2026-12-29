// THE POSE OF THE MECHANIC, as the engine (physics/grasp.hpp, engine/hands_work.cpp) gives it and every drawing takes it. Metres, radians, quaternions w x y z.
// World: x left, y up, z ahead of the car, floor at 0. The car stands at x=z=0 and is lifted by `lift`. A fitted part is drawn where the catalogue puts it, plus `lift`.
//
// frame = {body:[x,z,yaw,high,lean,step], lift, spin:[4], hands:[right,left], job:{on,tool,screw,torque,angle}, note, who, value, time, eye, gaze, dim, view}
//  body   x,z: between the feet. yaw: 0 looks along +z. high: height of the middle between the shoulders, 1.42 standing, .72 kneeling. lean: how far that point is ahead of
//         the feet. step: metres walked, for the legs. Shoulders: .19 m to each side of that point (`shoulder` below). A seventh number, where there is one, is his height, m; older films have none.
//  hands  {at:[x,y,z,w,x,y,z], bend:[17], kind, i}. at: the middle of the palm. In the frame of a hand y goes to the fingers and z out of the palm; the thumb is on +x of the
//         right hand and on -x of the left one, which is its mirror. The wrist is at (0,-WRIST,0). bend: thumb, index, middle, ring, little finger, three joints each, from
//         the knuckle to the tip; 0 is straight. Then `across`, how far the thumb goes over the palm, and `spread` of the fingers: see race/shop/hand.js, which has the bones. kind: what it holds: 0 nothing, 1 tool, 2 part, 3 screw, 4 a control; i: which one.
//  eye    where his eyes are; gaze: the point they are on; dim: how much of the work is hidden from them, 0 to 1.
//  view   [yaw, pitch, distance] of a place beside the hands, seen from `gaze`, from which an onlooker sees the work.
//  things rows of [kind,i,where,x,y,z,w,x,y,z,a,b,c] for tools, parts and screws that moved.
//         tool:  its origin touches the head of the screw, y points away from the screw, z along the handle. a: size of the socket, mm (0: none), b: length of the extension, m,
//                c: set torque. The socket and extension stand between the origin and the head of the tool, which moves out by b.
//         part:  the frame of its drawing. where: 0 on the car, 1 lying, 2 carried, 3 not here.
//         screw: origin under the head, y out of the head, shank along -y. where: 0 in, 1 in the tray, 2 in the hand, 3 in the socket, 4 on the floor, 5 in the bag at the belt.
//  The elbow: two bones of UPPER and FORE between shoulder and wrist, elbow down and a little outward, then swung about the line between them by `turn` of the hand
//  (radians, outward and up), as the engine found a way for the arm through the metal. Numbers 85 and 86 of the line, right and left.
//  lie    0 upright, 1 on his back on the roller board: the shoulders .255 m high, the feet to where `yaw` looks. board: [x,z,yaw] of the board (87 to 90 of the line).
export const PALM=.014,WRIST=.058,UPPER=.300,FORE=.270,SHOULDER=.19
// How large he is: the lengths above and below are those of a man of 1.75 m, body[6] is his height, and all of them go with it.
export const size=body=>(body[6]||1.75)/1.75
// Shoulder of hand h (0 right, 1 left), and the middle between the shoulders.
export function chest([x,z,yaw,high,lean]){return [x+Math.sin(yaw)*lean,high,z+Math.cos(yaw)*lean]}
// The hips: the back is .5 m long, so who bends over a table keeps the legs straight and who works low goes down in the knees (0 to 1). `back`: behind the chest.
export function hips(body){const k=size(body),high=body[3]/k,lean=body[4]/k,h0=Math.min(.44,1.22*lean+.06),knees=Math.min(1,Math.max(0,(Math.sqrt(.25-h0*h0)+.93-high)/.66)),back=Math.min(.44,h0+.4*knees*(1-knees));return {back:back*k,y:(high-Math.sqrt(.25-back*back))*k,knees}}
export function shoulder(body,h){const c=chest(body),s=(h?-SHOULDER:SHOULDER)*size(body);return [c[0]-Math.cos(body[2])*s,c[1],c[2]+Math.sin(body[2])*s]}
