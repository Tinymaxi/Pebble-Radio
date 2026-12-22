"""Drawing with SolidCraft: a few helpers that collect its commands in a list.

x is the width, d the depth and z the height, all in mm. An operation is "new" (with the name of the
new body), or "join" or "cut" (with the target body).
"""
import math

commands = []


def do(command, **parameters):
    commands.append({"command": command, "params": parameters})


def solid(command, name, operation, target=None, body=None, **parameters):
    """A solid that is a new body, or is joined to, cut from or intersected with a target."""
    if target:
        parameters["targets"] = [target]
    if body:
        parameters["body_name"] = body
    do(command, name=name, operation=operation, **parameters)


def box(name, x0, x1, d0, d1, z0, z1, operation, target=None, body=None):
    solid("solid.box", name, operation, target, body, corner=[round(x0, 4), round(d0, 4), round(z0, 4)],
          length=round(x1 - x0, 4), width=round(d1 - d0, 4), height=round(z1 - z0, 4))


def cylinder(name, diameter, end_diameter, start, length, axis, operation, target, body):
    """A cylinder, or a cone if it ends with another diameter."""
    if end_diameter is None:
        command, size = "solid.cylinder", {"diameter": round(diameter, 4)}
    else:
        command, size = "solid.cone", {"radius": round(diameter / 2, 4), "top_radius": round(end_diameter / 2, 4)}
    solid(command, name, operation, target, body, base=[round(q, 4) for q in start], height=round(length, 4), axis=axis,
          **size)


def cylinder_d(name, diameter, d0, d1, x, z, operation, target=None, body=None, end_diameter=None):
    """Points to the back."""
    cylinder(name, diameter, end_diameter, (x, d0, z), d1 - d0, [0, 1, 0], operation, target, body)


def cylinder_z(name, diameter, z0, z1, x, d, operation, target=None, body=None, end_diameter=None):
    """Points up."""
    cylinder(name, diameter, end_diameter, (x, d, z0), z1 - z0, [0, 0, 1], operation, target, body)


def cylinder_x(name, diameter, x0, x1, side, d, z, operation, target=None, body=None):
    """Points outwards, on the right (side = 1) or on the left (side = -1)."""
    cylinder(name, diameter, None, (side * x0, d, z), x1 - x0, [side, 0, 0], operation, target, body)


def rounded_rectangle(name, depth, half_width, bottom, top, radius, middle=0):
    """A sketch across the radio at this depth. A sketch there has the coordinates (x, -z)."""
    def point(x, z):
        return [round(x + middle, 5), round(-z, 5)]
    w, r = half_width, radius
    q = r * (1 - math.sqrt(.5))         # from the corner to the middle of its arc
    sides = [((-w + r, bottom), (w - r, bottom)), ((w, bottom + r), (w, top - r)),
             ((w - r, top), (-w + r, top)), ((-w, top - r), (-w, bottom + r))]
    corners = [(w - q, bottom + q), (w - q, top - q), (-w + q, top - q), (-w + q, bottom + q)]
    do("sketch.create", plane="XZ", offset=round(depth, 4), name=name)
    for i, (start, end) in enumerate(sides):
        do("sketch.line", points=[point(*start), point(*end)])
        do("sketch.arc.three_point", start=point(*end), end=point(*sides[(i + 1) % 4][0]), through=point(*corners[i]))
    do("sketch.finish")


def outline(name, plane, offset, points, arc_from=None, arc_through=None):
    """A closed sketch on a plane ("YZ": depth and height). One of its sides can be an arc."""
    def point(p):
        return [round(p[0], 4), round(p[1], 4)]
    do("sketch.create", plane=plane, offset=round(offset, 4), name=name)
    for i, start in enumerate(points):
        end = points[(i + 1) % len(points)]
        if i == arc_from:
            do("sketch.arc.three_point", start=point(start), end=point(end), through=point(arc_through))
        else:
            do("sketch.line", points=[point(start), point(end)])
    do("sketch.finish")


def extrude(sketch, distance, operation, name, target=None, body=None, **more):
    solid("solid.extrude", name, operation, target, body, sketch=sketch, distance=round(distance, 4), **more)


def round_edges(name, body, radius, *points):
    do("solid.fillet", edges=[list(p) for p in points], radius=radius, body=body, name=name)
