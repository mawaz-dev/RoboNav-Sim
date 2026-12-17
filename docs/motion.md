# Heading-aware discrete motion

The orientation state is (row, column, heading), with N/E/S/W ordered
clockwise. Forward motion enters the adjacent cell in the current heading
and incurs its original terrain cost. Rotations left/right keep position
unchanged, change heading by 90° and cost --turn-cost (integer 1–100).
Reverse and diagonal translation are not supported. --avoid-rough forbids
entering rough terrain entirely. A requested --goal-heading must also
match; otherwise any goal orientation is accepted.

Dijkstra and A* optimize accumulated movement and turning cost over at
most four poses per passable cell. Manhattan distance is a consistent
lower bound because forward movement costs at least one and rotations are
positive. Replay independently applies the returned action sequence
through the motion contract and verifies final pose and total cost.
Unreachable goals emit an explicit empty trace with exit 1. Invalid
parameters exit 2; use a new output filename for each experiment.

Try the provided map with --turn-cost 1 and 4 (without --avoid-rough or
--goal-heading) to see a route tradeoff: cheap turns favor the longer
smooth path, expensive turns favor the shorter rough path. The committed
example uses an explicit final heading and restricted terrain.

This model approximates a point robot rotating in place. It does not
model turning radius, wheel speeds, collision envelope, continuous
kinematics, sensor integration or hardware operation.
